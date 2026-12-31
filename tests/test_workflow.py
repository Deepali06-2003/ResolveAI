import json
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from tests.base import SignedIn
from tests.test_review import sample,client
from tests.test_evidence import samples


class WorkflowTests(SignedIn):
    def setUp(self):
        super().setUp()
        self.base="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        self.url=self.base+"/workflows"
        self.upload("invoice.pdf")

    def upload(self,name):
        self.assertEqual(self.client.post(self.base+"/evidence",files={"file":(name,(samples/name).read_bytes())}).status_code,201)

    def start(self,**kwargs):
        res=self.client.post(self.url,json={"order":"1024","question":"How much did I pay?",**kwargs})
        self.assertEqual(res.status_code,201,res.text[:300])
        data=res.json()
        self.decide=self.url+"/"+data["id"]+"/decision"
        return data

    def test_pause(self):
        data=self.start()
        self.assertEqual(data["status"],"awaiting_review")
        self.assertTrue(data["verified"])
        self.assertEqual(data["route"],"collect")
        self.assertIn("2499",data["retrieval"]["answer"])
        self.assertEqual(self.client.get(self.url).json()["run"]["id"],data["id"])
        approved=self.client.post(self.decide,json={"decision":"approve"})
        self.assertEqual(approved.json()["status"],"approved")
        self.assertEqual(self.client.post(self.decide,json={"decision":"approve"}).status_code,409)

    def test_private(self):
        self.start()
        other,_=self.account()
        self.assertEqual(client.get(self.url).status_code,401)
        self.assertEqual(other.get(self.url).status_code,404)
        self.assertEqual(other.post(self.url,json={"order":"1024"}).status_code,404)
        self.assertEqual(other.post(self.decide,json={"decision":"approve"}).status_code,404)

    def test_stale(self):
        self.start()
        self.upload("payment.pdf")
        self.assertTrue(self.client.get(self.url).json()["run"]["stale"])
        self.assertEqual(self.client.post(self.decide,json={"decision":"approve"}).status_code,409)
        newer=self.start()
        self.assertEqual(newer["route"],"investigate")

    def test_return(self):
        self.start()
        self.assertEqual(self.client.post(self.decide,json={"decision":"return"}).status_code,422)
        data=self.client.post(self.decide,json={"decision":"return","note":"Check payment"}).json()
        self.assertEqual(data["status"],"returned")
        self.assertEqual(data["decision"]["note"],"Check payment")

    def test_order(self):
        self.upload("other-order.pdf")
        self.assertEqual(self.client.post(self.url,json={"order":"UNRELATED"}).status_code,422)
        data=self.start()
        self.assertNotIn("8000",str(data["retrieval"]))
        self.assertEqual(data["audit"]["orders"],["1024"])

    def test_planner(self):
        with patch("backend.workflow.choose_plan",return_value={"first":"coverage","source":"test"}):
            data=self.start()
            self.assertLess(data["steps"].index("Evidence checklist"),data["steps"].index("Contradiction checks"))

    def test_multiple(self):
        self.start()
        old=self.decide
        self.start()
        self.assertEqual(self.client.post(old,json={"decision":"approve"}).status_code,404)
        with ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda _:self.client.post(self.decide,json={"decision":"approve"}).status_code,range(2)))
        self.assertEqual(sorted(codes),[200,409])

    def test_complete(self):
        self.upload("matching-payment.pdf")
        self.upload("support.png")
        data=self.start(category="damage")
        self.assertEqual(data["route"],"investigate")
        self.assertEqual(data["checklist"]["score"],100)
        self.assertTrue(data["verified"])

    def test_saved_revision(self):
        self.start()
        self.client.post(self.base+"/reviews",json=sample)
        self.assertEqual(self.client.post(self.decide,json={"decision":"approve"}).status_code,409)

    def test_summarize(self):
        self.upload("matching-payment.pdf")
        self.upload("refund-request.pdf")
        from backend.db import connect
        from psycopg.types.json import Jsonb
        from uuid import uuid4
        with connect() as c:
            page=dict(number=1,method="PDF text",text="Order 1024\nComplaint date: 12 December 2026\nSupport: Replacement approved.")
            c.execute("""INSERT INTO evidence(id,case_id,filename,kind,digest,original,pages)
            VALUES(%s,%s,'reply.pdf','pdf','test',%s,%s)""",(uuid4(),self.base.split('/')[-1],b'test',Jsonb([page])))
        data=self.start(category="general")
        self.assertEqual(data["route"],"summarize")
        self.assertEqual(data["status"],"awaiting_review")
