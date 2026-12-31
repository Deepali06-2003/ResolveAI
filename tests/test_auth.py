from tests.base import SignedIn
from tests.test_review import sample,client
from backend import db


class AuthTests(SignedIn):
    def test_signed_out(self):
        for path in ["/cases","/review"]:
            self.assertEqual(client.post(path,json=sample).status_code,401)
        self.assertEqual(client.get("/cases").status_code,401)

    def test_revocation(self):
        self.assertEqual(self.client.post("/auth/logout").status_code,200)
        self.assertEqual(self.client.get("/auth/me").status_code,401)

    def test_private(self):
        other,_=self.account()
        key=self.client.post("/cases",json=sample).json()["case_id"]
        url="/cases/"+key
        self.assertEqual(other.get("/cases").json(),[])
        self.assertEqual(other.get(url).status_code,404)
        self.assertEqual(other.post(url+"/reviews",json=sample).status_code,404)
        self.assertEqual(len(self.client.get(url).json()),1)

    def test_login(self):
        bad=self.credentials|dict(password="wrong-password")
        self.assertEqual(client.post("/auth/login",json=bad).status_code,401)
        self.assertEqual(client.post("/auth/register",json=self.credentials).status_code,409)

    def test_invalid(self):
        res=client.post("/auth/register",json=self.credentials|dict(password="short_secret"[:9]))
        self.assertEqual(res.status_code,422)
        self.assertNotIn("short_sec",res.text)

    def test_expiry(self):
        with db.connect() as conn:
            conn.execute("UPDATE sessions SET expires_at=now() WHERE account_id=(SELECT id FROM accounts WHERE username=%s)",(self.credentials["username"],))
        self.assertEqual(self.client.get("/cases").status_code,401)
