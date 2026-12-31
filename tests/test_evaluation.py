from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples
from backend.evaluation import summary
from unittest.mock import patch


class Evaluation(SignedIn):
    def setUp(self):
        super().setUp()
        self.base="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        self.client.post(self.base+"/evidence",files={"file":("invoice.pdf",(samples/"invoice.pdf").read_bytes())})

    def history(self):
        return self.client.get("/evaluations").json()

    def test_private(self):
        self.client.post(self.base+"/ask",json={"query":"amount privatephrase"})
        data=self.history()
        self.assertEqual(data['metrics']['ask']['retrieved'],1)
        self.assertNotIn("privatephrase",str(data))
        other,_=self.account()
        self.assertFalse(other.get('/evaluations').json()['rows'])

    def test_rating(self):
        run=self.client.post(self.base+"/workflows",json={"order":"1024"}).json()
        url=self.base+"/workflows/"+run["id"]+"/feedback"
        other,_=self.account()
        self.assertEqual(other.put(url,json={"rating":"helpful"}).status_code,404)
        for rating in ["unclear","helpful"]:
            self.assertEqual(self.client.put(url,json={"rating":rating}).status_code,200)
        self.assertEqual(self.history()["metrics"]["workflow"]["helpful"],1)
        self.assertEqual(len(self.history()["rows"]),1)
        self.client.post(self.base+"/reviews",json=sample)
        self.assertEqual(self.client.put(url,json={"rating":"unclear"}).status_code,409)

    def test_rejection(self):
        self.client.post(self.base+"/workflows",json={"order":"999"})
        self.assertEqual(self.history()["metrics"]["workflow"]["rejected"],1)

    def test_failure(self):
        from fastapi import HTTPException
        with patch("backend.hybrid.retrieve",side_effect=HTTPException(503,"offline")):
            self.assertEqual(self.client.post(self.base+"/ask",json={"query":"invoice"}).status_code,503)
        self.assertEqual(self.history()["metrics"]["ask"]["failed"],1)

    def test_latency(self):
        self.assertIsNone(summary([])["median_ms"])
        rows=[dict(elapsed_ms=i,rating=None,passages=0,outcome="insufficient") for i in range(1,21)]
        self.assertEqual(summary(rows)["p95_ms"],19)
        self.assertEqual(summary(rows)["median_ms"],10.5)
