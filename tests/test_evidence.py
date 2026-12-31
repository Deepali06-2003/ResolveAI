from pathlib import Path
from io import BytesIO
from PIL import Image
from tests.base import SignedIn
from tests.test_review import sample, client

samples=Path(__file__).resolve().parents[1]/"samples"


class EvidenceTests(SignedIn):
    def setUp(self):
        super().setUp()
        self.url=self.create()

    def create(self):
        key=self.client.post('/cases',json=sample).json()['case_id']
        return f'/cases/{key}/evidence'

    def upload(self,name,raw=None):
        return self.client.post(self.url,files={'file':(name,(samples/name).read_bytes() if raw is None else raw)})

    def test_mixed(self):
        result=self.upload('mixed.pdf')
        self.assertEqual(result.status_code,201,result.text[:200])
        a,b=result.json()['pages']
        self.assertEqual(a['method'],'PDF text')
        self.assertIn('2499',a['text'])
        self.assertEqual(b['method'],'OCR')
        self.assertIn('1024',b['text'])

    def test_screenshot(self):
        self.assertIn('damaged',self.upload('support.png').json()['pages'][0]['text'])

    def test_jpeg(self):
        data=BytesIO()
        with Image.open(samples/'support.png') as image:
            image.save(data,'JPEG')
        self.assertIn('1024',self.upload('photo.jpg',data.getvalue()).json()['pages'][0]['text'])

    def test_private(self):
        other,_=self.account()
        key=self.upload('invoice.pdf').json()['id']
        path='/'+key+'/original'
        self.assertEqual(client.get(self.url).status_code,401)
        self.assertEqual(other.get(self.url).status_code,404)
        self.assertEqual(other.get(self.url+path).status_code,404)
        self.assertEqual(other.post(self.url,files={'file':('invoice.pdf',b'fake')}).status_code,404)
        self.assertEqual(self.client.get(self.create()+path).status_code,404)
        self.assertEqual(self.client.get(self.url+path).content,(samples/'invoice.pdf').read_bytes())

    def test_invalid(self):
        for name,raw,status in [('bad.pdf',b'invalid',422),('bad.png',b'fake',422),
                                ('bad.txt',b'abc',415),('big.jpg',b'X'*(5*1024**2+1),413)]:
            self.assertEqual(self.upload(name,raw).status_code,status)
        self.assertEqual(self.client.get(self.url).json(),[])

    def test_duplicate(self):
        self.assertEqual(self.upload('invoice.pdf').status_code,201)
        self.assertEqual(self.upload('invoice.pdf').status_code,409)
        self.url=self.create()
        self.assertEqual(self.upload('invoice.pdf').status_code,201)
