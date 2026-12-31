import secrets
import unittest
from uuid import uuid4
from fastapi.testclient import TestClient
from app import app
from backend import db


class SignedIn(unittest.TestCase):
    def account(self):
        c = TestClient(app)
        data = dict(username="test_"+uuid4().hex[:15], password=secrets.token_urlsafe())
        self.assertEqual(c.post("/auth/register",json=data).status_code,201)
        self.addCleanup(self.remove_account, data["username"])
        res = c.post("/auth/login",json=data)
        c.headers["Authorization"] = "Bearer "+res.json()["access_token"]
        return c,data

    def remove_account(self,name):
        with db.connect() as conn:
            conn.execute("DELETE FROM cases WHERE owner_id IN (SELECT id FROM accounts WHERE username=%s)",(name,))
            conn.execute("DELETE FROM accounts WHERE username=%s",(name,))

    def setUp(self):
        from backend.guard import limits
        with limits.lock:
            limits.entries.clear()
        db.initialize()
        self.client,self.credentials=self.account()
