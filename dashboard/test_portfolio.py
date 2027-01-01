import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from server import create_app

SAMPLE = dict(version=1, properties=[dict(id='apt', name='Example', currency='EUR', address='',
               rents=[{'from':'2025-01','amount':100000}])], entries=[
    dict(id='paid', property='apt', type='rent', date='2025-02-01', period='2025-01', amount=95000, note=''),
    dict(id='bill', property='apt', type='expense', date='2025-01-03', category='Utilities', amount=5000, note='')
])
EMPTY = dict(version=1, properties=[], entries=[])


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.app = create_app(self.data)
        self.store = self.app.state.store
        self.addCleanup(self.store.engine.dispose)
        self.api = TestClient(self.app, base_url='http://localhost', raise_server_exceptions=False)
        self.addCleanup(self.api.close)

    def save(self, data, revision=0):
        return self.api.put('/api/portfolio', json=data, headers={'X-Dashboard':'1','If-Match':str(revision)})

    def test_roundtrip_backup_and_restart(self):
        self.assertEqual(self.save(SAMPLE).json(), {'revision':1})
        reopened = create_app(self.data).state.store
        self.assertEqual(reopened.read()['portfolio'], SAMPLE)
        reopened.engine.dispose()
        self.assertEqual(self.save(EMPTY,1).status_code,200)
        backup = sorted(self.store.backups.glob('*.sqlite'))[-1]
        db = sqlite3.connect(backup)
        self.assertEqual(db.execute('SELECT count(*) FROM transactions').fetchone()[0],2)
        db.close()

    def test_guards(self):
        self.assertEqual(self.api.get('/api/portfolio',headers={'Host':'external.example'}).status_code,400)
        self.assertEqual(self.api.get('/api/portfolio',headers={'Origin':'https://external.example'}).status_code,403)
        self.assertEqual(self.api.put('/api/portfolio',json=EMPTY).status_code,403)
        for path in ['/database/assistant.sqlite','/work/personal/applications/Application_Tracker.md',
                     '/work/personal/dashboard/Work%20Application%20Dashboard/companies.json']:
            self.assertEqual(self.api.get(path).status_code,404)

    def test_conflict_validation_and_failed_backup(self):
        self.assertEqual(self.save(SAMPLE).status_code,200)
        self.assertEqual(self.save(EMPTY).status_code,409)
        self.assertEqual(self.save(dict(SAMPLE, properties=[]),1).status_code,422)
        with patch.object(self.store,'backup',side_effect=OSError):
            self.assertEqual(self.save(EMPTY,1).status_code,500)
        self.assertEqual(self.store.read()['portfolio'],SAMPLE)
