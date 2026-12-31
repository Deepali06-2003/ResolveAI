import pymupdf
from fastapi.testclient import TestClient
from app import app
from tests.base import SignedIn
from tests.test_review import sample


class SampleCase(SignedIn):
    def test_sample_access(self):
        self.assertEqual(TestClient(app).get('/examples/invoice.pdf').status_code, 401)
        self.assertEqual(self.client.get('/examples/decision.pdf').status_code, 404)

    def test_sample_to_report(self):
        c = self.client
        case = c.post('/cases', json=sample).json()
        base = '/cases/' + case['case_id']
        for name, method, expected in [('invoice.pdf', 'PDF text', '2499'),
                                       ('support.png', 'OCR', 'damaged')]:
            file = c.get('/examples/' + name)
            self.assertEqual(file.status_code, 200)
            res = c.post(base + '/evidence', files={'file': (name, file.content)})
            self.assertEqual(res.status_code, 201)
            page = res.json()['pages'][0]
            self.assertEqual(page['method'], method)
            self.assertIn(expected, page['text'])
        result = c.post(base + '/workflows', json={'order': '1024', 'question': 'How much did I pay?'})
        self.assertEqual(result.status_code, 201)
        run = result.json()
        self.assertEqual(run['status'], 'awaiting_review')
        self.assertIn('2499', run['retrieval']['answer'])
        path = base + '/workflows/' + run['id']
        docs = path + '/documents'
        self.assertEqual(c.get(docs).status_code, 409)
        self.assertEqual(c.post(path + '/decision', json={'decision': 'approve'}).json()['status'], 'approved')
        other, _ = self.account()
        self.assertEqual(other.get(docs).status_code, 404)
        preview = c.get(docs).json()
        response = c.post(docs, json=dict(kind='report', remedy='review', approved=True,
                                         fingerprint=preview['fingerprint']))
        self.assertEqual(response.status_code, 200)
        with pymupdf.open(stream=response.content, filetype='pdf') as doc:
            text = ''.join(p.get_text() for p in doc)
            for expected in ('1024', 'invoice.pdf', 'support.png'):
                self.assertIn(expected, text)
