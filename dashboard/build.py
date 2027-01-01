"""Build an offline personal assistant dashboard inside a private work directory."""
import json
import re
import argparse
import subprocess
from home import home_pages
import workdb
from tracker import read_tracker, slugify, web_url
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
        if not (folder / f'{platform.lower()}.png').is_file():
            value = f'{platform} {score:.1f}'
        badge = (f'<a class="rating" href="{escape(web_url(rating["url"]))}" target="_blank" '
                 f'rel="noopener noreferrer" aria-label="{escape(entry["name"])} · '
                 f'{escape(label)} · Opens in a new tab" title="{escape(label)}">{value}</a>')
    else:
        badge = f'<span class="rating" title="{label}">{value}</span>'
    dot = outlook_dot(report, url, entry['name'])
    return (f'<span class="company-badge">{position_flags(entry, folder)}'
            f'<span class="rating-row">{badge}{dot}</span></span>')



def render_report(source):
    template = Path(__file__).with_name('report.template.html')
    markdown = source.read_text(encoding='utf-8')
    if 'index.html#companies' not in markdown:
        markdown = ('[← Company directory](../../personal/dashboard/'
                    'Work%20Application%20Dashboard/index.html#companies)\n\n' + markdown)
    return subprocess.run(
        ['pandoc', '--standalone', '--from=markdown-raw_html', '--to=html5',
         '--template', str(template), '--metadata', 'pagetitle=' + source.parent.name],
        input=markdown, capture_output=True, check=True, text=True, encoding='utf-8'
    ).stdout


def write_changed(path, content):
    if not path.exists() or path.read_text(encoding='utf-8') != content:
        temp = path.with_suffix(path.suffix + '.tmp')
        temp.write_text(content, encoding='utf-8')
        temp.replace(path)


def refresh(work, render_reports=False):
    work = work.resolve()
    folder = work / 'personal/dashboard/Work Application Dashboard'
    index = folder / 'index.html'
    catalog = folder / 'companies.json'
    tracker = work / 'personal/applications/Application_Tracker.md'
    if not tracker.is_file() and not (work / 'company').is_dir():
        raise ValueError('Expected a tracker or a company directory under WORK')
    page = Path(__file__).with_name('work.template.html').read_text(encoding='utf-8')
    companies = json.loads(catalog.read_text()) if catalog.exists() else []
    config = folder / 'settings.json'
    settings = json.loads(config.read_text()) if config.exists() else {}
    database = work.parent/'database/assistant.sqlite'
    if database.exists():
        with workdb.connection(work) as db:
            if db.execute('PRAGMA user_version').fetchone()[0]<2:
                raise ValueError('Start the dashboard server to upgrade the private database first.')
            if workdb.state(db,'revision') is not None:
                companies = workdb.catalog(db)
    known = {Path(unquote(c['briefingFile'])).parent.name: c
             for c in companies if c.get('briefingFile')}
    cards = []
    reports = []
    for directory in sorted((work / 'company').glob('*/'), key=lambda p: p.name.casefold()):
        pattern = '????-??-??-*-research'
        files = sorted(set(directory.glob(pattern + '.html')) |
                       {p.with_suffix('.html') for p in directory.glob(pattern + '.md')})
        if not files:
            continue
        report = files[-1]
        stamp = date.fromisoformat(report.name[:10])
        source = report.with_suffix('.md')
        if source.exists() and (render_reports or not report.exists()):
            write_changed(report, render_report(source))
        if not report.stat().st_size:
            raise ValueError(f'Empty report: {report}')
        entry = known.get(directory.name)
        if entry is None:
            entry = next((c for c in companies if not c.get('briefingFile')
                          and c['name'] == directory.name), None)
        if entry is None:
            slug = slugify(directory.name)
            if any(c['slug'] == slug for c in companies):
                raise ValueError(f'Check duplicate company identity: {directory.name}')
            entry = dict(name=directory.name, slug=slug)
            companies.append(entry)
        url = '../../../' + quote(report.relative_to(work).as_posix())
        entry['briefingFile'] = url
        reports.append((entry['slug'], report, url, stamp))
    revision = None
    if database.exists():
        companies, updated, data, revision = workdb.sync(work,tracker,settings,companies)
    elif tracker.exists():
        updated, data = read_tracker(tracker, settings, companies)
    else:
        updated, data = 'Tracker unavailable', dict(applications=[], outreach=[], interviews=[])
    by_slug = {c['slug']:c for c in companies}
    for slug, report, url, stamp in reports:
        entry = by_slug[slug]
        cards.append(f'<div data-company="{escape(entry["slug"])}">'
                     f'{company_badge(entry, folder, report, url)}<a class="briefing" href="{url}"><strong>{escape(entry["name"])}</strong>'
                     f'<time datetime="{stamp}">{stamp:%d %b %Y}</time></a></div>')
    block = f'<h2 id="report-heading">Company research · {len(cards)}</h2>\n' + '''
<input type="search" id="company-search" aria-label="Search company reports" placeholder="Search companies">
<p id="report-result" role="status"></p>
<div id="reports">
''' + '\n'.join(cards) + '\n</div>'
    data['revision'] = revision
    flags = {}
    for c in companies:
        for code, name in c.get('positionCountries', {}).items():
            flags[code] = position_flags({'positionCountries': {code: name}}, folder)
    flags['EMEA'] = position_flags({'positionRegion': 'Remote · EMEA'}, folder)
    data['flags'] = flags
    summary = ' · '.join(filter(None, [escape(updated),
        f'{len(data["applications"])} formal applications', f'{len(data["outreach"])} outreach messages']))
    tokens = {'REPORTS': block, 'SUMMARY': summary,
              'DATA': json.dumps(data, ensure_ascii=True).replace('<', r'\u003c')}
    output = re.sub(r'@@([A-Z]+)@@', lambda m: tokens[m[1]], page)
    pages = home_pages()
    folder.mkdir(parents=True, exist_ok=True)
    for path, content in [(catalog, json.dumps(companies, ensure_ascii=False, indent=2)+'\n'),
                          (index, output)]:
        write_changed(path, content)
    for filename, content in pages.items():
        write_changed(folder.parent / filename, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path, help='Private work directory')
    parser.add_argument('--render-reports', action='store_true',
                        help='Regenerate latest HTML briefings from Markdown using Pandoc')
    args = parser.parse_args()
    refresh(args.work, args.render_reports)


if __name__ == '__main__':
    main()
