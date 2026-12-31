import pymupdf
from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples
from backend.documents import render


class Documents(SignedIn):
    def setUp(self):
        super().setUp()
        self.base='/cases/'+self.client.post('/cases',json=sample).json()['case_id']
        self.upload('invoice.pdf')
        self.upload('other-order.pdf')
        self.start()

    def upload(self,name):
        self.client.post(self.base+'/evidence',files={'file':(name,(samples/name).read_bytes())})

    def start(self):
        data=self.client.post(self.base+'/workflows',json={'order':'1024'}).json()
        self.url=self.base+'/workflows/'+data['id']+'/documents'

    def approve(self):
        self.assertEqual(self.client.post(self.url.replace('/documents','/decision'),json={'decision':'approve'}).status_code,200)
        self.preview=self.client.get(self.url).json()
        self.body=dict(kind='report',fingerprint=self.preview['fingerprint'],approved=True,remedy='review')

    def test_scope(self):
        self.assertEqual(self.client.get(self.url).status_code,409)
        self.approve()
        other,_=self.account()
        self.assertEqual(other.get(self.url).status_code,404)
        self.assertNotIn('8091',str(self.preview))
        self.assertIn('invoice.pdf',self.preview['letter'])

    def test_gate(self):
        self.approve()
        for changes,code in [({'approved':False},422),({'remedy':'refund'},409),({'fingerprint':'x'},409)]:
            self.assertEqual(self.client.post(self.url,json=self.body|changes).status_code,code)
        self.upload('payment.pdf')
        self.assertEqual(self.client.post(self.url,json=self.body).status_code,409)

    def test_files(self):
        self.approve()
        for kind in ['letter','email']:
            res=self.client.post(self.url,json=self.body|dict(kind=kind))
            self.assertEqual(res.text,self.preview[kind])
        res=self.client.post(self.url,json=self.body)
        with pymupdf.open(stream=res.content,filetype='pdf') as doc:
            self.assertIn('1024',doc[0].get_text())
            self.assertIn('invoice.pdf',doc[0].get_text())

    def test_conflict(self):
        self.upload('payment.pdf')
        self.start()
        self.approve()
        self.assertIn('reconcile',self.preview['email'])
        self.assertIn('2699',self.preview['email'])

    def test_pages(self):
        data=render([['Record',['Document '+str(i) for i in range(100)]]])
        with pymupdf.open(stream=data,filetype='pdf') as doc:
            self.assertGreater(len(doc),1)
            self.assertIn('Document 99',doc[-1].get_text())
