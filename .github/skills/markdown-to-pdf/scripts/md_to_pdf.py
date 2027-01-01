#!/usr/bin/env python3

import argparse
import html
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


HTML_TEMPLATE = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{title}</title>
  <style>
    @page {{ size: A4; margin: 20mm; }}
    body {{ font-family: sans-serif; line-height: 1.5; color: #222; max-width: 800px; margin: 0 auto; }}
    pre {{ background: #f4f4f4; padding: 12px; overflow-wrap: anywhere; white-space: pre-wrap; }}
    code {{ font-family: monospace; }}
    blockquote {{ border-left: 4px solid #ccc; margin-left: 0; padding-left: 16px; color: #555; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #bbb; padding: 6px 8px; }}
    img {{ max-width: 100%; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


def inline_markdown(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
    return text


def markdown_to_html(markdown):
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    chunks = []
    paragraph = []
    list_items = []
    code_lines = []
    in_code = False

    def flush_paragraph():
        if paragraph:
            chunks.append("<p>" + "<br>\n".join(inline_markdown(line) for line in paragraph) + "</p>")
            paragraph.clear()

    def flush_list():
        if list_items:
            chunks.append("<ul>" + "".join(f"<li>{inline_markdown(item)}</li>" for item in list_items) + "</ul>")
            list_items.clear()

    for line in lines:
        if line.startswith("```"):
            flush_paragraph()
            flush_list()
            if in_code:
                chunks.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
                code_lines.clear()
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(line)
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            chunks.append(f"<h{level}>{inline_markdown(heading.group(2))}</h{level}>")
            continue

        list_match = re.match(r"^\s*[-*+]\s+(.+)$", line)
        if list_match:
            flush_paragraph()
            list_items.append(list_match.group(1))
            continue

        if not line.strip():
            flush_paragraph()
            flush_list()
            continue

        quote_match = re.match(r"^>\s?(.*)$", line)
        if quote_match:
            flush_paragraph()
            flush_list()
            chunks.append("<blockquote>" + inline_markdown(quote_match.group(1)) + "</blockquote>")
            continue

        flush_list()
        paragraph.append(line)

    if in_code:
        chunks.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
    flush_paragraph()
    flush_list()
    return "\n".join(chunks)


# Numbered manuscript headings carry layout semantics. Mark rendered headings
# so quoted text, code examples and ordinary navigation links stay untouched.
PAGE_TITLE = re.compile(r"^(?:Page|Pagina)\s+\d+\b", re.IGNORECASE)
HEADING = re.compile(r'^<h([1-6])([^>]*)>(.*?)</h\1>', re.MULTILINE | re.DOTALL)
BOOK_STYLE = """
    @page { margin: 16mm 18mm; }
    th, td { padding: 1.5px 6px; }
    h2 { margin-bottom: .45em; }
    h3, h4, h5, h6 { margin: .55em 0 .25em; font-size: 1.08em; }
    body { font-size: 10pt; line-height: 1.2; }
    p, ul, ol, blockquote { margin-top: .32em; margin-bottom: .32em; }
    .page-start { page-break-before: always; break-before: page; margin-top: 0; }
    body > .page-start:first-child { page-break-before: auto; break-before: auto; }
"""


def paginate(body):
    """Start numbered pages and their following back matter on fresh sheets."""
    page_level = None

    def mark(match):
        nonlocal page_level
        level, attrs, content = match.groups()
        title = html.unescape(re.sub(r"<[^>]+>", "", content)).strip()
        if PAGE_TITLE.match(title):
            page_level = int(level)
        elif page_level is None or int(level) > page_level:
            return match.group()
        if 'class="' in attrs:
            attrs = attrs.replace('class="', 'class="page-start ', 1)
        else:
            attrs += ' class="page-start"'
        return f'<h{level}{attrs}>{content}</h{level}>'

    return HEADING.sub(mark, body)


def book_html(source, pandoc):
    if not re.search(r"^#{1,6}[ \t]+(?:Page|Pagina)[ \t]+\d+\b", source, re.I | re.M):
        return None
    if pandoc:
        result = subprocess.run(
            [pandoc, "--from=gfm-raw_html", "--to=html5", "--wrap=none"],
            input=source, capture_output=True, text=True, encoding="utf-8",
        )
        body = result.stdout if result.returncode == 0 else markdown_to_html(source)
    else:
        body = markdown_to_html(source)
    marked = paginate(body)
    return marked if marked != body else None


def run(command, description):
    try:
        subprocess.run(command, check=True)
    except FileNotFoundError:
        return False
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{description} failed with exit code {exc.returncode}") from exc
    return True


def convert(input_path, output_path):
    source = input_path.read_text(encoding="utf-8")
    pandoc = shutil.which("pandoc")

    book = book_html(source, pandoc)
    if pandoc and book is None:
        try:
            result = subprocess.run(
                [pandoc, str(input_path), "--standalone", "--to=pdf", "--output", str(output_path)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if result.returncode == 0:
                return
        except OSError:
            pass

    html_text = HTML_TEMPLATE.format(title=html.escape(input_path.stem), body=book or markdown_to_html(source))
    if book:
        html_text = html_text.replace("</style>", BOOK_STYLE + "</style>", 1)
        base = html.escape(input_path.parent.as_uri() + "/")
        html_text = html_text.replace("<head>", f'<head><base href="{base}">', 1)

    with tempfile.TemporaryDirectory(prefix="md-to-pdf-") as temp_dir:
        html_path = Path(temp_dir) / "document.html"
        html_path.write_text(html_text, encoding="utf-8")

        wkhtmltopdf = shutil.which("wkhtmltopdf")
        if wkhtmltopdf:
            if run([wkhtmltopdf, "--quiet", str(html_path), str(output_path)], "wkhtmltopdf"):
                return

        for browser_name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
            browser = shutil.which(browser_name)
            if browser:
                if run(
                    [browser, "--headless", "--disable-gpu", "--no-sandbox", f"--print-to-pdf={output_path}", str(html_path)],
                    f"{browser_name} PDF conversion",
                ):
                    return

        if not importlib.util.find_spec("weasyprint") and shutil.which("weasyprint"):
            if run(["weasyprint", str(html_path), str(output_path)], "WeasyPrint"):
                return

        if importlib.util.find_spec("weasyprint"):
            try:
                from weasyprint import HTML

                HTML(filename=str(html_path)).write_pdf(str(output_path))
                return
            except Exception as exc:
                raise RuntimeError(f"WeasyPrint conversion failed: {exc}") from exc

    raise RuntimeError(
        "No PDF renderer found. Install Pandoc, wkhtmltopdf, Chromium/Chrome, or Python WeasyPrint."
    )


def parse_args():
    parser = argparse.ArgumentParser(description="Convert a Markdown file to PDF.")
    parser.add_argument("input", type=Path, help="Path to the input Markdown file")
    parser.add_argument("-o", "--output", type=Path, help="Output PDF path")
    return parser.parse_args()


def main():
    args = parse_args()
    input_path = args.input.expanduser().resolve()
    output_path = args.output.expanduser().resolve() if args.output else input_path.with_suffix(".pdf")

    if not input_path.is_file():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        return 1
    if input_path.suffix.lower() not in {".md", ".markdown"}:
        print(f"Error: input must be a Markdown (.md or .markdown) file: {input_path}", file=sys.stderr)
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        convert(input_path, output_path)
    except (RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not output_path.is_file():
        print(f"Error: converter did not create output: {output_path}", file=sys.stderr)
        return 1
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
