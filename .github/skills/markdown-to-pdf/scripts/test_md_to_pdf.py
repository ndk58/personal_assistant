"""Run with python3 -m unittest discover -s .github/skills/markdown-to-pdf/scripts."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

import md_to_pdf as pdf


class PaginationTests(unittest.TestCase):
    def test_book_boundaries(self):
        source = """# Story

## Page 1 — Start

### Clues

Turn to page 2.

## Page 2 — End

## Notes
"""
        body = pdf.book_html(source, None)
        self.assertEqual(body.count('class="page-start"'), 3)
        self.assertIn('<h3>Clues</h3>', body)
        self.assertIn('<p>Turn to page 2.</p>', body)

    def test_italian_preserves_source_order(self):
        body = pdf.book_html('## Pagina 3\n\n## Pagina 1\n', None)
        self.assertEqual(body.count('class="page-start"'), 2)
        self.assertLess(body.index('Pagina 3'), body.index('Pagina 1'))

    def test_non_book(self):
        for source in ('## Chapter 1\n## Chapter 2', 'Turn to page 2.',
                       '## Page layout', '```md\n## Page 2\n```'):
            self.assertIsNone(pdf.book_html(source, None))

    def test_heading_attributes(self):
        body = pdf.paginate('<h2 id="start" class="chapter">Page 1</h2>')
        self.assertIn('id="start" class="page-start chapter"', body)

    @unittest.skipUnless(importlib.util.find_spec("pymupdf"), "Optional PDF text verification")
    def test_rendered_pages(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "story.md"
            for word in ("Page", "Pagina"):
                source.write_text(f"# Story\n\n## {word} 1\n\nA\n\n## {word} 2\n\nB\n", encoding="utf-8")
                target = source.with_suffix(".pdf")
                pdf.convert(source, target)
                with pymupdf.open(target) as doc:
                    self.assertEqual([p.get_text().splitlines()[0] for p in doc],
                                     ["Story", f"{word} 1", f"{word} 2"])


if __name__ == "__main__":
    unittest.main()
