import json
import unittest
from unittest.mock import patch
from backend.hybrid import rank,answer,Ask
from tests.base import SignedIn
from tests.test_review import sample,client
from tests.test_evidence import samples


def passage(text,page=1,score=.5):
    return dict(document_id="demo",filename="sample.pdf",page=page,method="PDF text",
                chunk=1,text=text,similarity=score)


class Hybrid(unittest.TestCase):
    def test_identifier(self):
        rows=rank("INV-2401",[passage("Invoice INV-9999",score=.8),passage("Invoice INV-2401",score=.1)])
        self.assertEqual(rows[0]["lexical_rank"],1)
        self.assertEqual(rows[0]["dense_rank"],2)
        self.assertAlmostEqual(rows[0]["rrf"],1/61+1/62)

    def test_no_id(self):
        q=Ask(query="Invoice INV-5555")
        self.assertEqual(answer(q,rank(q.query,[passage("Invoice INV-2401")]))["status"],"insufficient")

    def test_conflict(self):
        q=Ask(query="When was it delivered?",use_llm=True)
        rows=rank(q.query,[passage("Delivered: 10 December 2026"),passage("Delivered: 11 December 2026",2)])
        with patch('backend.hybrid.local_quotes') as llm:
            result=answer(q,rows)
            self.assertEqual(result["status"],"conflict")
            self.assertIn("[2]",result["answer"])
            llm.assert_not_called()

    def test_llm_validation(self):
        q=Ask(query="How much did I pay?",use_llm=True)
        rows=rank(q.query,[passage("Amount paid: INR 2499")])
        with patch("backend.hybrid.httpx.Client") as factory:
            res=factory.return_value.__enter__.return_value.post.return_value
            for value,text,source,status in [("2499","Amount paid: INR 2499",1,"draft"),
                                              ("9000","Amount paid: INR 2499",1,"excerpts"),
                                              ("9000","fictional quote",1,"supported"),
                                              ("9000","Amount paid: INR 2499",7,"supported")]:
                res.json.return_value={"message":{"content":json.dumps(dict(answer="You paid "+value,
                    quotes=[dict(id=source,text=text)]))}}
                out=answer(q,rows)
                self.assertEqual(out["status"],status)
                self.assertNotIn("9000",out["answer"])

    def test_unavailable(self):
        q=Ask(query="How much did I pay?",use_llm=True)
        with patch("backend.hybrid.local_quotes",side_effect=ValueError):
            res=answer(q,rank(q.query,[passage("Amount paid: INR 2499")]))
            self.assertIn("2499",res["answer"])
            self.assertTrue(res["note"])


class HybridAPI(SignedIn):
    def setUp(self):
        super().setUp()
        self.base="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]

    def test_ownership(self):
        other,_=self.account()
        for c,code in [(other,404),(client,401)]:
            self.assertEqual(c.post(self.base+"/ask",json={"query":"amount"}).status_code,code)

    def test_answer(self):
        self.client.post(self.base+"/evidence",files={"file":("invoice.pdf",(samples/"invoice.pdf").read_bytes())})
        url=self.base+"/ask"
        r=self.client.post(url,json={"query":"How much did I pay?"}).json()
        self.assertIn("INR 2499 [1]",r["answer"])
        self.assertEqual(r["results"][0]["page"],1)
        self.assertEqual(self.client.post(url,json={"query":"What is the warranty?"}).json()["status"],"insufficient")
        self.assertEqual(self.client.post(url,json={"query":"  "}).status_code,422)
