from unittest.mock import patch
from fastapi.testclient import TestClient
from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples
from backend.guard import Windows,limits
from app import app


class Protections(SignedIn):
    def test_window(self):
        w=Windows()
        with patch('backend.guard.monotonic',side_effect=[1,2,3,61]):
            self.assertEqual([w.take('demo',2) for _ in range(4)],[0,0,58,0])

    def test_login_limit(self):
        for _ in range(4):
            limits.take(('login',self.credentials['username']),5)
        r=self.client.post('/auth/login',json=self.credentials)
        self.assertEqual(r.status_code,429)
        self.assertGreater(int(r.headers['retry-after']),0)

    def test_budget(self):
        with patch.object(limits,'take',return_value=12):
            self.assertEqual(self.client.get('/cases').status_code,429)
            self.assertEqual(self.client.get('/live').status_code,200)

    def test_stream(self):
        r=self.client.post('/review',content=iter([b'x'*35000,b'y'*35000]))
        self.assertEqual(r.status_code,413)

    def test_size(self):
        self.assertEqual(self.client.post('/review',content=b'x'*65537).status_code,413)

    def test_sessions(self):
        other=TestClient(app)
        token=other.post('/auth/login',json=self.credentials).json()['access_token']
        other.headers['Authorization']='Bearer '+token
        rows=self.client.get('/auth/sessions').json()
        self.assertEqual(len(rows),2)
        self.assertEqual(sum(r["current"] for r in rows),1)
        self.assertEqual(self.client.post('/auth/logout-others').json()['revoked'],1)
        self.assertEqual(other.get('/auth/me').status_code,401)
        self.assertEqual(self.client.get('/auth/me').status_code,200)

    def test_mime(self):
        base='/cases/'+self.client.post('/cases',json=sample).json()['case_id']+'/evidence'
        raw=(samples/'invoice.pdf').read_bytes()
        with self.assertLogs('resolve.requests') as logs:
            self.assertEqual(self.client.post(base,files={'file':('private.pdf',raw,'image/png')}).status_code,415)
        self.assertIn('upload_rejected',str(logs.output))
        self.assertNotIn('private.pdf',str(logs.output))
        self.assertEqual(self.client.post(base,files={'file':('wrong.png',raw,'image/png')}).status_code,422)

    def test_headers(self):
        r=self.client.get('/')
        self.assertEqual(r.headers['x-frame-options'],'DENY')
        self.assertEqual(r.headers['x-content-type-options'],'nosniff')
