import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app

client=TestClient(app)


class Monitoring(unittest.TestCase):
    def test_live(self):
        with patch('backend.monitor.db.connect',side_effect=RuntimeError):
            self.assertEqual(client.get('/live').json(),{'status':'alive'})

    def test_ready(self):
        from backend import db
        db.initialize()
        self.assertEqual(client.get('/ready').status_code,200)

    def test_degraded(self):
        with patch('backend.monitor.db.connect',side_effect=RuntimeError('private')),patch('backend.monitor.encoder',side_effect=ValueError):
            r=client.get('/ready')
            self.assertEqual(r.status_code,503)
            self.assertFalse(r.json()['checks']['database'])
            self.assertFalse(r.json()['checks']['embeddings'])
            self.assertNotIn('private',r.text)

    def test_metadata(self):
        with self.assertLogs('resolve.requests') as logs:
            r=client.get('/cases/private-case?token=private-value',headers={'Authorization':'Bearer private-token'})
        record=json.loads(logs.records[0].getMessage())
        self.assertNotIn('private',str(record))
        self.assertEqual(record['request_id'],r.headers['x-request-id'])
        self.assertEqual(record['status'],r.status_code)
        self.assertEqual(r.headers['cache-control'],'no-store')
