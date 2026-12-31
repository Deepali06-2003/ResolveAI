from tests.base import SignedIn
from tests.test_review import sample
from tests.test_evidence import samples


class Strategies(SignedIn):
    def setUp(self):
        super().setUp()
        self.base="/cases/"+self.client.post("/cases",json=sample).json()["case_id"]
        self.url=self.base+"/workflows"
        self.upload("invoice.pdf")

    def upload(self,name):
        self.client.post(self.base+"/evidence",files={"file":(name,(samples/name).read_bytes())})

    def start(self,**kw):
        run=self.client.post(self.url,json={"order":"1024",**kw}).json()
        self.run=self.url+"/"+run["id"]
        return run["strategies"]

    def test_gaps(self):
        plan=self.start(reply="declined")
        self.assertEqual(plan["recommended"],"collect")
        self.assertEqual(self.client.post(self.run+"/decision",json={"decision":"approve","strategy":"escalate"}).status_code,422)

    def test_conflict(self):
        self.upload("payment.pdf")
        plan=self.start()
        self.assertEqual(plan["recommended"],"verify")
        self.assertEqual(len(plan["sources"]),2)

    def test_choice(self):
        self.start(category="damage")
        r=self.client.post(self.run+"/decision",json={"decision":"approve","strategy":"request"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.client.get(self.url).json()["run"]["decision"]["strategy"],"request")
        self.assertIn("Follow-up plan",str(self.client.get(self.run+"/documents").json()["report"]))

    def test_wait(self):
        plan=self.start(reply="waiting")
        self.assertIn("wait",[o["key"] for o in plan["options"]])
        self.assertEqual(len(plan["follow_up"]),4)
