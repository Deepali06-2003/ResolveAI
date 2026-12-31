import unittest
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)
sample = dict(delivery="2026-12-10", complaint="2026-12-12", days=7, reason="late")


from tests.base import SignedIn
class ReviewTests(SignedIn):
    def run_case(self, **changes):
        response = self.client.post("/review", json=sample | changes)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_conflict(self):
        result = self.run_case()
        self.assertEqual(result["status"], "Possible contradiction")
        self.assertIn("2026-12-17", result["draft"])

    def test_inclusive(self):
        self.assertEqual(self.run_case(complaint="2026-12-17")["status"], "Possible contradiction")

    def test_count_delivery(self):
        result = self.run_case(complaint="2026-12-17", count_delivery=True)
        self.assertEqual(result["deadline"], "2026-12-16")
        self.assertEqual(result["status"], "Dates support late reporting")

    def test_missing(self):
        self.assertEqual(self.run_case(days=None)["status"], "Missing evidence")

    def test_reversed(self):
        self.assertEqual(self.run_case(complaint="2026-12-08")["status"], "Check dates")

    def test_other_reason(self):
        self.assertEqual(self.run_case(reason="other")["draft"], "")

    def test_bad_window(self):
        self.assertEqual(self.client.post("/review", json=sample | {"days": -1}).status_code, 422)

    def test_leap_year(self):
        self.assertEqual(self.run_case(delivery="2024-02-28",complaint="2024-03-01",days=2)["deadline"],"2024-03-01")
