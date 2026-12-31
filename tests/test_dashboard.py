from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples


class Dashboard(SignedIn):
    def test_summary(self):
        key=self.client.post('/cases',json=sample).json()['case_id']
        base='/cases/'+key
        self.assertEqual(self.client.get('/cases').json()[0]['documents'],0)
        self.client.post(base+'/reviews',json=sample)
        self.client.post(base+'/evidence',files={'file':('invoice.pdf',(samples/'invoice.pdf').read_bytes())})
        self.client.post(base+'/workflows',json={'order':'1024','question':'How much did I pay?'})
        row,=self.client.get('/cases').json()
        self.assertEqual([row[k] for k in ('revision','documents','pages','runs')],[2,1,1,1])
        other,_=self.account()
        self.assertEqual(other.get('/cases').json(),[])
