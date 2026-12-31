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
