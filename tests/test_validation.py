import unittest
from unittest.mock import patch
from tests.test_hybrid import passage
from backend.hybrid import Ask,answer,rank
from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples


class Validation(unittest.TestCase):
    def check(self,draft,source="Amount paid: INR 2499",query="How much did I pay?"):
        body=Ask(query=query,candidate=draft)
        return answer(body,rank(query,[passage(source)]))

    def test_paid(self):
        r=self.check("You paid INR 2499.")
        self.assertEqual(r["validation"]["verdict"],"matched")
        self.assertEqual(r["validation"]["sources"][0]["quote"],"Amount paid: INR 2499")

    def test_mixed(self):
        r=self.check("You paid INR 2499. The seller approved a refund.")
        self.assertEqual([c["passed"] for c in r["validation"]["claims"]],[True,False])
        self.assertNotIn("refund",str(r))

    def test_rewording(self):
        for draft in ("You paid USD 2499","You never paid 2499","Refunded INR 2499","You paid INR 24999"):
            self.assertEqual(self.check(draft)["validation"]["verdict"],"withheld")

    def test_total_is_not_payment(self):
        self.assertEqual(self.check("You paid INR 2499","Invoice total: INR 2499")["validation"]["verdict"],"withheld")

    def test_negative(self):
        self.assertEqual(self.check("Delivered on 2026-12-10","Never delivered on 10 December 2026",
                                    "When was it delivered?")["status"],"insufficient")

    def test_date(self):
        r=self.check("Delivered on 2026-12-10","Delivered on 10 December 2026","When was it delivered?")
        self.assertEqual(r["validation"]["verdict"],"matched")

    def test_no_field(self):
        with patch("backend.hybrid.local_quotes") as llm:
            q=Ask(query="Warranty?",use_llm=True)
            r=answer(q,rank(q.query,[passage("Warranty applies")]))
            self.assertEqual(r["validation"]["verdict"],"insufficient")
            llm.assert_not_called()

    def test_partial_quote(self):
        q=Ask(query="How much did I pay?",use_llm=True)
        rows=rank(q.query,[passage("Amount paid: INR 2499")])
        with patch("backend.hybrid.local_quotes",return_value=([(rows[0],"INR 2499")],"You paid 2499")):
            self.assertEqual(answer(q,rows)["validation"]["verdict"],"withheld")

    def test_disagreement(self):
        q=Ask(query="Amount",candidate="You paid 2499")
        r=answer(q,rank(q.query,[passage("Amount paid: INR 2499"),passage("Amount paid: INR 2500")]))
        self.assertEqual(r["validation"]["verdict"],"conflict")
        self.assertEqual(len(r["validation"]["sources"]),2)


class ValidationAPI(SignedIn):
    def test_review(self):
        base="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        self.client.post(base+"/evidence",files={"file":("invoice.pdf",(samples/"invoice.pdf").read_bytes())})
        q={"query":"How much did I pay?","candidate":"You paid INR 2499. A refund was issued."}
        out=self.client.post(base+"/ask",json=q).json()
        self.assertEqual(out["validation"]["verdict"],"withheld")
        self.assertIn("2499",out["answer"])
        self.assertNotIn("refund",out["answer"])
        run=self.client.post(base+"/workflows",json={"order":"1024","question":q["query"]}).json()
        self.assertEqual(run["retrieval"]["validation"]["verdict"],"extracted")
        self.assertEqual(self.client.get(base+"/workflows").json()["run"]["retrieval"],run["retrieval"])
