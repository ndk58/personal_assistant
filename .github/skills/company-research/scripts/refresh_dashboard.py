"""Index the latest dated HTML report per company in the private dashboard."""
import json
import re
import sys
import unicodedata
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote


def position_flags(entry, folder):
    flags = []
    for code, country in entry.get('positionCountries', {}).items():
        if not re.fullmatch('[A-Z]{2}', code):
            raise ValueError(f'Invalid country code: {code}')
        icon = f'flags/{code}.png'
        if (folder / icon).is_file():
            flags.append(f'<img src="{icon}" width="24" height="16" '
                         f'alt="{escape(country)}" title="{escape(country)}">')
        else:
            flags.append(f'<span title="{escape(country)}">{code}</span>')
    if not flags:
        label = escape(entry.get('positionRegion', 'Location unconfirmed'))
        if label == 'Remote · EMEA' and (folder / 'flags/EU.png').is_file():
            return (f'<span class="location"><img src="flags/EU.png" width="24" height="16" '
                    f'alt="{label}" title="{label}"></span>')
        return f'<span class="location">{label}</span>'
    return '<span class="location">' + ' '.join(flags) + '</span>'


def outlook_dot(report, url, name):
    colors = {'Positive': '#158655', 'Mixed': '#df9200',
              'Negative': '#cb3232', 'Insufficient evidence': '#788798'}
    section = report.read_text().partition('id="group-outlook"')[2].split('<h2', 1)[0]
    if not section:
        return ''
    text = re.sub(r'<[^>]+>', ' ', section)
    status = next((key for key in colors if key in text), 'Insufficient evidence')
    label = f'{escape(name)} · Group outlook · {status}'
    return (f'<a class="outlook" href="{url}#group-outlook" style="color:{colors[status]}" '
            f'aria-label="{label}" title="{label}"></a>')


def company_badge(entry, folder, report, url):
    rating = entry.get('rating')
    label = 'No verified Kununu or Glassdoor rating'
    value = '—'
    if rating:
        platform = rating['platform']
        score = rating['score']
        if platform not in ('Kununu', 'Glassdoor') or not 1 <= score <= 5:
            raise ValueError(f'Invalid rating for {entry["slug"]}')
        label = (f'{platform} · {score:.1f}/5 · {rating["count"]:,} reviews · '
                 f'{rating["scope"]} · Checked {rating["checked"]}')
        value = (f'<img src="{platform.lower()}.png" alt="{platform}" '
                 f'width="16" height="16">{score:.1f}')
    if rating:
        badge = (f'<a class="rating" href="{escape(rating["url"])}" target="_blank" '
                 f'rel="noopener noreferrer" aria-label="{escape(entry["name"])} · '
                 f'{escape(label)} · Opens in a new tab" title="{escape(label)}">{value}</a>')
    else:
        badge = f'<span class="rating" title="{label}">{value}</span>'
    dot = outlook_dot(report, url, entry['name'])
    return (f'<span class="company-badge">{position_flags(entry, folder)}'
            f'<span class="rating-row">{badge}{dot}</span></span>')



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
        cards.append(f'<div data-company="{escape(entry["slug"])}">'
                     f'{company_badge(entry, folder, report, url)}<a class="briefing" href="{url}"><strong>{escape(entry["name"])}</strong>'
                     f'<time datetime="{stamp}">{stamp:%d %b %Y}</time></a></div>')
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
