import unittest
from unittest.mock import patch
from pathlib import Path
from uuid import uuid4
from backend.audit import analyze
from backend.inference import classify,ROOT
from tests.base import SignedIn
from tests.test_review import sample,client
from tests.test_evidence import samples

def doc(text,order="1024"):
    return dict(id=str(uuid4()),filename="sample.pdf",pages=[dict(number=1,method="PDF text",
                text=(f"Order {order}\n" if order else "")+text)])

def check(data,code):
    return next(r for r in data["checks"] if r["code"]==code)

invoice=doc("Invoice INV-2401\nAmount paid: INR 2499\nDelivered: 10 December 2026\nReport damage within 7 days after delivery.")
report=doc("Complaint date: 12 December 2026\nSupport: Replacement refused. Report filed late.")

class Rules(unittest.TestCase):
    def test_timing(self):
        item=check(analyze([invoice,report]),"timing")
        self.assertEqual(item["status"],"conflict")
        self.assertIn("2026-12-17",item["message"])
        self.assertEqual(len(item["sources"]),4)

    def test_reversed(self):
        self.assertEqual(check(analyze([invoice,doc("Complaint date: 09 December 2026")]),"chronology")["status"],"review")

    def test_unknown_anchor(self):
        res=analyze([doc("Delivered: 10 December 2026\nReporting window: 7 days"),report])
        self.assertEqual(check(res,"timing")["status"],"review")

    def test_other_order(self):
        res=analyze([invoice,doc("Payment receipt\nAmount paid: INR 8000","8091")])
        self.assertEqual(len(res["orders"]),2)
        self.assertFalse(any(c["status"]=="conflict" for c in res["checks"]))

    def test_ambiguous_page(self):
        res=analyze([doc("Order 1000"),doc("No usable number",None)])
        self.assertEqual(len(res["excluded"]),2)
        self.assertFalse(res["orders"])

    def test_conflicting_dates(self):
        res=analyze([invoice,report,doc("Delivered: 11 December 2026")])
        self.assertEqual(check(res,"delivery")["status"],"conflict")
        self.assertIn("withheld",check(res,"timing")["message"])

    def test_currency(self):
        for amount,expected in [("USD 200","review"),("INR 2699","conflict"),("INR 2499.00","info")]:
            r=analyze([invoice,doc("Payment receipt\nAmount paid: "+amount)])
            self.assertEqual(check(r,"payment")["status"],expected)

    def test_partial(self):
        r=analyze([invoice,doc("Payment receipt\nPartial payment\nAmount paid: INR 20")])
        self.assertEqual(check(r,"payment")["status"],"review")

    def test_no_model(self):
        with patch("backend.audit.classify",side_effect=FileNotFoundError):
            res=analyze([report,doc("Replacement approved.")],True)
            self.assertIn("Unavailable",res["nli"])

    @unittest.skipUnless((ROOT/"model_quint8_avx2.onnx").exists(),"Optional NLI weights absent")
    def test_live_model(self):
        result=classify("The replacement was approved.","The replacement was refused.")
        self.assertEqual(result["label"],"contradiction")
        self.assertAlmostEqual(sum(result["scores"].values()),1,places=5)


class AuditAPI(SignedIn):
    def test_access_and_report(self):
        url="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        other,_=self.account()
        self.assertEqual(client.get(url+"/audit").status_code,401)
        self.assertEqual(other.get(url+"/audit").status_code,404)
        for name in ["invoice.pdf","payment.pdf","other-order.pdf"]:
            r=self.client.post(url+"/evidence",files={"file":(name,(samples/name).read_bytes())})
            self.assertEqual(r.status_code,201)
        report=self.client.get(url+"/audit").json()
        self.assertEqual(report["orders"],["1024","8091"])
        self.assertIn("200.00",check(report,"payment")["message"])

    def test_separate_answers(self):
        url="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        for name in ["invoice.pdf","other-order.pdf"]:
            self.client.post(url+"/evidence",files={"file":(name,(samples/name).read_bytes())})
        a=self.client.post(url+"/ask",json={"query":"How much did I pay?"}).json()
        self.assertEqual(a["status"],"review")
        b=self.client.post(url+"/ask",json={"query":"How much did I pay for order 1024?"}).json()
        self.assertIn("2499",b["answer"])
        self.assertNotIn("8000",str([i["text"] for i in b["results"]]))
