import unittest
from backend.entities import extract
from tests.base import SignedIn
from tests.test_review import sample,client
from tests.test_evidence import samples


def parse(text):
    return extract([dict(filename="demo",id="a",pages=[dict(number=2,method="OCR",text=text)])])


class Rules(unittest.TestCase):
    def test_dates(self):
        r=parse("Delivered: 31 February 2026\nComplaint date: 01/02/2026")
        self.assertFalse(r["delivery_date"] or r["complaint_date"])

    def test_money(self):
        r=parse("Total: ₹1,23,456.75")
        self.assertEqual(r["amount"][0]["value"],"123456.75")
        self.assertEqual(r["currency"][0]["value"],"INR")

    def test_conflict(self):
        r=parse("Order 101\nOrder 102\nOrder 101")
        self.assertEqual(len(r["order_id"]),2)
        self.assertEqual(len(r["order_id"][0]["sources"]),2)

    def test_negation(self):
        self.assertFalse(parse("Not reported too late")["rejection_reason"])


class Fields(SignedIn):
    def setUp(self):
        super().setUp()
        key=self.client.post("/cases",json=sample).json()["case_id"]
        self.base="/cases/"+key
        self.url=self.base+"/fields"
        self.upload("mixed.pdf")
        self.r=self.client.get(self.url).json()
        self.body=dict(previous=None,document_ids=self.r["document_ids"],values={"order_id":"1024","product":"Corrected"})

    def upload(self,name):
        res=self.client.post(self.base+"/evidence",files={"file":(name,(samples/name).read_bytes())})
        self.assertEqual(res.status_code,201)

    def test_sample(self):
        expected=dict(invoice_id="INV-2401",order_id="1024",amount="2499",currency="INR",
                      product="Wireless headphones",delivery_date="2026-12-10",complaint_date="2026-12-12",
                      replacement_window_days="7",rejection_reason="late")
        self.assertEqual({k:[x["value"] for x in v] for k,v in self.r["candidates"].items()},
                         {k:[v] for k,v in expected.items()})
        self.assertEqual(self.r["candidates"]["complaint_date"][0]["sources"][0]["page"],2)

    def test_ownership(self):
        other,_=self.account()
        self.assertEqual(client.get(self.url).status_code,401)
        self.assertEqual(other.get(self.url).status_code,404)
        self.assertEqual(other.post(self.url,json=self.body).status_code,404)

    def test_confirm(self):
        saved=self.client.post(self.url,json=self.body)
        self.assertEqual(saved.status_code,201)
        sources=saved.json()["data"]["sources"]
        self.assertFalse(sources["product"])
        self.assertTrue(sources["order_id"])
        self.assertEqual(self.client.post(self.url,json=self.body).status_code,409)
        self.assertEqual(len(self.client.get(self.base).json()),1)
        self.upload("invoice.pdf")
        self.assertTrue(self.client.get(self.url).json()["stale"])

    def test_bad_date(self):
        self.body["values"]={"delivery_date":"invalid"}
        self.assertEqual(self.client.post(self.url,json=self.body).status_code,422)
