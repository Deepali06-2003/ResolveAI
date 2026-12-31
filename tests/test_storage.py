import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from backend import db
from tests.test_review import client, sample


from tests.base import SignedIn
class StorageTests(SignedIn):
    @classmethod
    def setUpClass(cls):
        db.initialize()

    def create(self):
        response = self.client.post("/cases", json=sample)
        self.assertEqual(response.status_code, 201)
        key = response.json()["case_id"]
        self.addCleanup(self.remove, key)
        return "/cases/" + key

    def remove(self, key):
        with db.connect() as conn:
            conn.execute("DELETE FROM cases WHERE id=%s", (key,))

    def test_reopen(self):
        url = self.create()
        self.assertEqual(self.client.get(url).json()[0]["result"]["deadline"], "2026-12-17")
        self.assertIn(url.split("/")[-1], [c["case_id"] for c in self.client.get("/cases").json()])

    def test_history(self):
        url = self.create()
        res = self.client.post(url+"/reviews", json=sample | {"complaint":"2026-12-18"})
        self.assertEqual(res.status_code, 201)
        new, old = self.client.get(url).json()
        self.assertEqual(new["result"]["status"], "Dates support late reporting")
        self.assertEqual(old["result"]["status"], "Possible contradiction")

    def test_concurrent(self):
        url = self.create()
        with ThreadPoolExecutor(2) as pool:
            versions = pool.map(lambda _: self.client.post(url+"/reviews", json=sample).json()["revision"], range(2))
            self.assertEqual(sorted(versions), [2, 3])

    def test_unknown(self):
        self.assertEqual(self.client.get("/cases/"+str(uuid4())).status_code, 404)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["database"], "ready")
