import unittest
from backend.coverage import score, WEIGHTS
from tests.test_audit import doc,invoice
from tests.test_review import client,sample
from tests.base import SignedIn
from tests.test_evidence import samples

damage=doc("12 December 2026\nCustomer: My headphones arrived damaged.\nSupport: Replacement refused. Report filed late.")
receipt=doc("Payment receipt\nAmount paid: INR 2699")


class CoverageRules(unittest.TestCase):
    def test_weights(self):
        for weights in WEIGHTS.values():
            self.assertEqual(sum(weights.values()),100)

    def test_missing(self):
        r=score([invoice,damage])["orders"][0]
        self.assertEqual(r["category"],"damage")
        self.assertEqual(r["score"],80)
        self.assertEqual(r["items"][-1]["status"],"missing")

    def test_conflicts_independent(self):
        r=score([invoice,damage,receipt])["orders"][0]
        self.assertEqual(r["score"],100)
        self.assertEqual({x['code'] for x in r['conflicts']},{"payment","timing"})

    def test_partial(self):
        r=score([invoice,damage,doc("Payment receipt")])["orders"][0]
        self.assertEqual(r["score"],90)

    def test_quality(self):
        weak=doc("Payment receipt\nAmount paid: INR 2499")
        weak['pages'][0]['truncated']=True
        self.assertEqual(score([invoice,damage,weak])['orders'][0]['score'],90)

    def test_duplicate(self):
        r=score([invoice,damage,invoice,damage])["orders"][0]
        self.assertEqual(r["score"],80)

    def test_exclusions(self):
        r=score([doc("Order 8091"),doc("Customer: damaged",None)])
        self.assertEqual(len(r['excluded']),2)
        self.assertFalse(r['orders'])

    def test_separate_orders(self):
        r=score([invoice,damage,doc("Payment receipt\nAmount paid: INR 2499","8091")])
        self.assertEqual(r['orders'][0]['score'],80)
        self.assertEqual(r['orders'][1]['category'],'general')

    def test_categories(self):
        for text,kind in [('Customer: charged twice','billing'),('Customer: refund requested','refund'),
                          ('Customer: never arrived','delivery'),('Customer: not damaged','general')]:
            self.assertEqual(score([doc(text)])['orders'][0]['category'],kind)

    def test_manual(self):
        r=score([damage],'refund')['orders'][0]
        self.assertEqual(r['suggested'],'damage')
        self.assertEqual(r['category'],'refund')

    def test_empty(self):
        self.assertEqual(score([])['orders'],[])


class CoverageEndpoint(SignedIn):
    def test_api(self):
        url='/cases/'+self.client.post('/cases',json=sample).json()['case_id']
        endpoint=url+'/coverage'
        other,_=self.account()
        self.assertEqual(client.get(endpoint).status_code,401)
        self.assertEqual(other.get(endpoint).status_code,404)
        self.assertEqual(self.client.get(endpoint+'?category=invalid').status_code,422)
        for name in ['mixed.pdf','incomplete-payment.pdf','payment.pdf']:
            result=self.client.post(url+'/evidence',files={'file':(name,(samples/name).read_bytes())})
            self.assertEqual(result.status_code,201)
            report=self.client.get(endpoint+'?order=1024').json()
            self.assertEqual(report['orders'][0]['score'],{'mixed.pdf':80,'incomplete-payment.pdf':90,'payment.pdf':100}[name])
        self.assertEqual(self.client.get(endpoint+'?order=unknown').status_code,404)
