---
name: markdown-to-pdf
description: Convert a Markdown file to a PDF using the repository conversion script.
---

# Markdown to PDF

Use this skill when the user asks to convert, export, or save Markdown as PDF.

## Workflow

1. Determine the Markdown input path and whether the user specified an output path.
2. If no output path is specified, use the input filename with a `.pdf` extension in the same directory.
3. Run the converter from the repository root:

   ```bash
   python3 .github/skills/markdown-to-pdf/scripts/md_to_pdf.py INPUT.md -o OUTPUT.pdf
   ```

4. Report the created PDF path. Do not report success unless the script exits successfully.

## Requirements

The script requires Python 3 and at least one supported PDF renderer. The
devcontainer installs Pandoc and WeasyPrint. wkhtmltopdf and Chromium/Chrome
are also supported fallbacks.

## Numbered manuscripts

The converter recognizes ATX headings such as `## Page 1 — Start` and
`## Pagina 2 — Il ritorno`. Each numbered heading starts a fresh A4 sheet.
Following headings at the same or higher level also start fresh sheets, keeping
back matter separate. Use deeper headings for subsections on the same page.

Front matter stays before the first numbered section. The converter preserves
the source order and printed heading numbers. Long sections can span sheets.
For a branching manuscript, verify that each numbered section starts at the top
of its sheet and check the last numbered section against the start of the ending.
Flag skipped or reordered labels without silently renumbering the manuscript.

Numbered manuscripts use print CSS with an HTML-to-PDF renderer. The recommended
combination is Pandoc for Markdown parsing and WeasyPrint for PDF output.
Ordinary documents retain the direct Pandoc PDF route when available.
