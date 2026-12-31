import os
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from backend import auth


class HostedRegistration(unittest.TestCase):
    @patch.dict(os.environ, {"RESOLVE_HOSTED": "1", "RESOLVE_INVITE": "a"*40})
    @patch.object(auth, "connect")
    def test_hosted_invitation(self, connect):
        data = dict(username="example", password="test-password-1234")
        for code in (None, "b"*40, "é"*40):
            with self.assertRaises(HTTPException) as exc:
                auth.register(auth.Registration(**data, invite=code))
            self.assertEqual(exc.exception.status_code, 403)
        connect.assert_not_called()
        self.assertEqual(auth.register(auth.Registration(**data, invite="a"*40)),
                         {"username": "example"})
        connect.assert_called_once()
        del os.environ["RESOLVE_INVITE"]
        with self.assertRaises(HTTPException):
            auth.register(auth.Registration(**data))
