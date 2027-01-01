import json
from import_edits import reconcile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient
from server import create_app
from workdb import connection, index_reports, catalog
from knowledge import search,read_section


class WorkTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.work = self.data/'work'
        self.report = self.work/'company/Example/2025-01-01-example-research.md'
        self.report.parent.mkdir(parents=True)
        self.report.write_text('# Example\n\n## Group outlook\n\n**Mixed**\n\n## Salary range\n\nSample pay.\n')
        self.report.with_suffix('.html').write_text('<h1>Example</h1>')
        self.tracker = self.work/'personal/applications/Application_Tracker.md'
        self.tracker.parent.mkdir(parents=True)
        self.tracker.write_text('| A001 | 2024-12-01 | Example | Editor | Remote | Awaiting response | Original note |\n')
        self.app = create_app(self.data)
        self.addCleanup(self.app.state.store.engine.dispose)
        self.api = TestClient(self.app,base_url='http://localhost')
        self.addCleanup(self.api.close)

    def post(self, path, body, revision):
        return self.api.post('/api/work/applications'+path,json=body,
                             headers={'If-Match':str(revision),'X-Dashboard':'1'})

    def test_records(self):
        item = dict(date='2025-01-01',employer='Example',position='Writer',url='https://example.org')
        self.assertEqual(self.post('',item,0).json()['id'],'A002')
        self.assertEqual(self.post('',item,0).status_code,409)
        self.assertEqual(self.post('',item,1).status_code,422)
        self.assertEqual(self.post('/A001/status',dict(status='Interview scheduled',date='2025-01-07'),1).status_code,200)
        self.assertEqual(len(self.api.get('/api/work').json()['interviews']),1)
        self.assertEqual(self.post('/A001/status',dict(status='Rejected'),2).status_code,200)
        self.assertIn('Rejected | Original note',self.tracker.read_text())
        self.assertIn('A002',self.tracker.read_text())
        reopened = create_app(self.data)
        reopened.state.store.engine.dispose()
        with connection(self.work) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM status_history').fetchone()[0],4)
            self.assertEqual(db.execute('SELECT count(*) FROM interviews').fetchone()[0],1)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_retrieval(self):
        with connection(self.work,True) as db:
            original = search(db,'example salary')[0]
            args = (db,self.work,original['path'],original['sha256'])
            self.assertIn('Sample pay', read_section(*args))
            self.assertEqual(index_reports(db,self.work,catalog(db))['changed'],[])
            self.report.write_text('## Salary range\n\nRevised.')
            with self.assertRaises(ValueError):
                read_section(*args)
            self.assertEqual(len(index_reports(db,self.work,catalog(db))['changed']),1)
            self.assertFalse(search(db,'Sample pay'))
            self.assertTrue(search(db,'Revised'))
            self.report.unlink()
            index_reports(db,self.work,catalog(db))
            self.assertFalse(search(db,'Revised'))

    def test_explicit_reconciliation(self):
        self.tracker.write_text(self.tracker.read_text().replace('Awaiting response','Rejected'))
        reconcile(self.work,'tracker',0)
        self.assertEqual(self.api.get('/api/work').json()['applications'][0]['status'],'Rejected')
        target = self.work/'personal/dashboard/Work Application Dashboard/companies.json'
        items = json.loads(target.read_text())
        items[0]['positionCountries'] = {'GB':'United Kingdom'}
        target.write_text(json.dumps(items))
        reconcile(self.work,'companies',1)
        with connection(self.work) as db:
            self.assertEqual(catalog(db)[0]['positionCountries'],{'GB':'United Kingdom'})
        with self.assertRaises(ValueError):
            reconcile(self.work,'tracker',0)

    def test_external_edits(self):
        self.tracker.write_text('Edited manually')
        self.assertEqual(self.post('/A001/status',dict(status='Rejected'),0).status_code,422)
        self.assertEqual(self.tracker.read_text(),'Edited manually')
