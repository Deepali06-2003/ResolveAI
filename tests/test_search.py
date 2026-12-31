import unittest
from uuid import uuid4
from psycopg.types.json import Jsonb
from backend.embeddings import encoder
from backend.db import connect
from tests.base import SignedIn
from tests.test_review import sample, client


class ModelTests(unittest.TestCase):
    def test_overlap(self):
        chunks=list(encoder().chunks(" ".join(["case"]*290)))
        self.assertEqual([len(c.split()) for c in chunks],[160,160,34])

    def test_vectors(self):
        vectors=encoder().encode(["payment amount","invoice total"])
        self.assertEqual(vectors.shape,(2,384))
        self.assertAlmostEqual(float(vectors[0]@vectors[0]),1,places=5)


class SearchTests(SignedIn):
    def setUp(self):
        super().setUp()
        self.key=self.client.post("/cases",json=sample).json()["case_id"]
        self.url="/cases/"+self.key
        self.add_document(["Invoice INV-2401. Order 1024. Amount paid: INR 2499. Delivered on 10 December.",
                           "Customer: My headphones arrived damaged. Support: Replacement refused. Report filed late."])

    def add_document(self,texts):
        pages=[dict(number=i+1,method="OCR",text=t) for i,t in enumerate(texts)]
        with connect() as c:
            c.execute("""INSERT INTO evidence(id,case_id,filename,kind,digest,original,pages)
                         VALUES(%s,%s,'test.pdf','pdf',%s,%s,%s)""",
                      (uuid4(),self.key,str(uuid4()),b"test",Jsonb(pages)))

    def test_retrieval(self):
        for question,page in [("How much did I pay?",1),("Why was my replacement rejected?",2)]:
            r=self.client.post(self.url+"/search",json={"query":question,"limit":1})
            self.assertEqual(r.status_code,200,r.text)
            found=r.json()["results"]
            self.assertEqual(len(found),1)
            self.assertEqual(found[0]["page"],page)
            self.assertEqual(found[0]["method"],"OCR")

    def test_incremental(self):
        def build():
            return self.client.post(self.url+"/index").json()
        self.assertEqual(build()["added"],2)
        self.assertEqual(build()["added"],0)
        self.add_document(["", "Additional shipping information"])
        result=build()
        self.assertEqual((result["chunks"],result["added"]),(3,1))

    def test_isolation(self):
        other,_=self.account()
        question={"query":"payment"}
        for path in ["/index","/search"]:
            self.assertEqual(client.post(self.url+path,json=question).status_code,401)
            self.assertEqual(other.post(self.url+path,json=question).status_code,404)
        self.client.post(self.url+"/index")
        second=self.client.post("/cases",json=sample).json()["case_id"]
        self.assertEqual(self.client.post("/cases/"+second+"/search",json=question).json()["results"],[])

    def test_invalid(self):
        for body in [{"query":" "},{"query":"cost","limit":11}]:
            self.assertEqual(self.client.post(self.url+"/search",json=body).status_code,422)
