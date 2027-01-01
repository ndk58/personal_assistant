import json
import re
from urllib.parse import unquote
import shutil
import tempfile
import unittest
from pathlib import Path

from build import refresh


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.folder = self.work / 'personal/dashboard/Work Application Dashboard'
        self.index = self.folder / 'index.html'
        self.tracker = self.work / 'personal/applications/Application_Tracker.md'
        self.tracker.parent.mkdir(parents=True)
        self.tracker.write_text(
            '| A001 | 2025-01-02 | Example Co | [Editor](https://example.org) | Remote | '
            'Rejected — reported 2025-02-01 | Hidden notes |\n'
            '| O001 | 2025-01-03 | Example | Editing | Awaiting response | Hidden notes |\n')
        self.company = self.work / 'company/Example Co'
        self.company.mkdir(parents=True)

    def test_home_navigation_and_privacy(self):
        refresh(self.work)
        root = self.folder.parent
        home = root / 'index.html'
        page = home.read_text()
        self.assertIn('What would you like to do today?', page)
        cards = re.findall(r'<a class="tile" href="([^"]+)"', page)
        self.assertEqual(len(set(cards)), 4)
        self.assertEqual(page.count('Coming soon'), 2)
        self.assertIn('href="../index.html"', self.index.read_text())
        for href in cards:
            section = root / unquote(href)
            if section == self.index:
                continue
            content = section.read_text()
            if href == 'real-estate.html':
                self.assertIn('Record rent', content)
                self.assertIn('href="index.html"', content)
                continue
            self.assertIn('Coming soon', content)
            self.assertIn('class="back" href="index.html"', content)
        for file in root.glob('*.html'):
            self.assertNotIn('Example Co', file.read_text())
            self.assertNotIn('@@', file.read_text())
        self.tracker.write_text('')
        refresh(self.work)
        self.assertEqual(home.read_text(), page)

    def test_tracker_only(self):
        refresh(self.work)
        page = self.index.read_text()
        self.assertIn('1 formal applications', page)
        self.assertIn('"rejectionDate": "2025-02-01"', page)
        self.assertNotIn('item.rejectionDate', page)
        self.assertIn('item.status.startsWith("Rejected") ? "rejection" : "application"', page)
        self.assertNotIn('Hidden notes', page)
        self.assertNotIn('@@', page)
        refresh(self.work)
        self.assertEqual(page, self.index.read_text())

    def test_invalid_input_preserves_index(self):
        refresh(self.work)
        page = self.index.read_text()
        self.tracker.write_text(self.tracker.read_text() * 2)
        with self.assertRaises(ValueError):
            refresh(self.work)
        self.assertEqual(page, self.index.read_text())

    def test_escape_and_status(self):
        self.tracker.write_text('| A002 | — | </script> | QA | Remote | Interview scheduled — 2025-03-05 | x |')
        refresh(self.work)
        page = self.index.read_text()
        self.assertEqual(page.count('</script>'), 1)
        self.assertIn('"interviews": [{"date": "2025-03-05"', page)

    @unittest.skipUnless(shutil.which('pandoc'), 'Pandoc unavailable')
    def test_newest_report(self):
        old = self.company / '2024-01-01-example-research.html'
        old.write_text('Archived')
        source = self.company / '2025-01-01-example-research.md'
        source.write_text('# Example Co\n\n## Group outlook\n\n**Mixed**\n')
        refresh(self.work)
        self.assertIn('2025-01-01-example-research.html#group-outlook', self.index.read_text())
        self.assertIn('Group outlook · Mixed', self.index.read_text())
        self.assertEqual(old.read_text(), 'Archived')
        self.assertEqual(json.loads((self.folder / 'companies.json').read_text())[0]['slug'], 'example-co')
        self.assertIn('index.html#companies', source.with_suffix('.html').read_text())


if __name__ == '__main__':
    unittest.main()
