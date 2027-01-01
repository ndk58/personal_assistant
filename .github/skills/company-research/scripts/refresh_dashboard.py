"""Index the latest dated HTML report per company in the private dashboard."""
import json
import re
import sys
import unicodedata
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote


def refresh(work):
    folder = work / 'personal/dashboard/Work Application Dashboard'
    index = folder / 'index.html'
    catalog = folder / 'companies.json'
    page = index.read_text()
    companies = json.loads(catalog.read_text())
    known = {Path(unquote(c['briefingFile'])).parent.name: c
             for c in companies if c.get('briefingFile')}
    cards = []
    for directory in sorted((work / 'company').iterdir(), key=lambda p: p.name.casefold()):
        files = sorted(directory.glob('????-??-??-*-research.html'))
        if not files:
            continue
        report = files[-1]
        stamp = date.fromisoformat(report.name[:10])
        if not report.stat().st_size:
            raise ValueError(f'Empty report: {report}')
        entry = known.get(directory.name)
        if entry is None:
            normalized = unicodedata.normalize('NFD', directory.name.lower())
            base = ''.join(c for c in normalized if not unicodedata.combining(c))
            slug = re.sub('[^a-z0-9]+', '-', base).strip('-') or directory.name
            if any(c['slug'] == slug for c in companies):
                raise ValueError(f'Check duplicate company identity: {directory.name}')
            entry = dict(name=directory.name, slug=slug)
            companies.append(entry)
        url = '../../../' + quote(report.relative_to(work).as_posix())
        entry['briefingFile'] = url
        cards.append(f'<a data-company="{escape(entry["slug"])}" href="{url}">'
                     f'<strong>{escape(entry["name"])}</strong>'
                     f'<time datetime="{stamp}">{stamp:%d %b %Y}</time></a>')
    if not cards:
        raise ValueError('No company reports found')
    start, end = '<!-- reports:start -->', '<!-- reports:end -->'
    before, rest = page.split(start)
    _, after = rest.split(end)
    block = f'<h2 id="report-heading">Company research · {len(cards)}</h2>\n' + '''
<input type="search" id="company-search" aria-label="Search company reports" placeholder="Search companies">
<p id="report-result" role="status"></p>
<div id="reports">
''' + '\n'.join(cards) + '\n</div>'
    for path, content in [(catalog, json.dumps(companies, ensure_ascii=False, indent=2)+'\n'),
                          (index, before+start+'\n'+block+'\n'+end+after)]:
        if path.read_text() != content:
            temp = path.with_suffix('.tmp')
            temp.write_text(content)
            temp.replace(path)


if __name__ == '__main__':
    refresh(Path(sys.argv[1]))
