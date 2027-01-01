"""Read the public tracker format, omitting private notes from the dashboard."""
import re
import unicodedata
from datetime import date
from urllib.parse import urlsplit


def slugify(name):
    normalized = unicodedata.normalize('NFD', name.casefold())
    base = ''.join(c for c in normalized if not unicodedata.combining(c))
    return re.sub('[^a-z0-9]+', '-', base).strip('-') or name


def web_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('Expected an HTTP or HTTPS link')
    return url


def read_tracker(path, settings, companies):
    text = path.read_text(encoding='utf-8')
    updated = re.search(r'^\*\*Last updated:\*\* (.+)$', text, re.M)
    aliases = {c['name']: c['slug'] for c in companies}
    aliases.update(settings.get('aliases', {}))
    countries = {c['slug']: list(c.get('positionCountries', {})) for c in companies}
    applications, outreach, interviews = [], [], []
    seen = set()
    for line in text.splitlines():
        if not re.match(r'^\s*\|\s*[AO]\d+\s*\|', line):
            continue
        fields = [v.strip().replace(r'\|', '|') for v in
                  re.split(r'(?<!\\)\|', line.strip().strip('|'))]
        key, applied, employer, title = fields[:4]
        formal = key.startswith('A')
        if len(fields) != (7 if formal else 6) or key in seen:
            raise ValueError(f'Invalid or repeated tracker row {key}')
        seen.add(key)
        if applied != '—':
            date.fromisoformat(applied)
        status = fields[-2]
        if not formal:
            outreach.append(dict(id=key, date=applied, employer=employer,
                                 position=title, status=status))
            continue
        slug = aliases.get(employer, slugify(employer))
        choices = countries.get(slug, [])
        country = settings.get('countries', {}).get(key, choices[0] if len(choices)==1 else '')
        link = re.fullmatch(r'\[(.*?)\]\((https?://\S+)\)(.*)', title)
        if link:
            title = link[1] + link[3]
        item = dict(id=key, date=applied, employer=employer, position=title,
                    country=country, location=fields[4], status=status, slug=slug,
                    url=web_url(link[2].strip('<>')) if link else '')
        stamp = re.search(r'\d{4}-\d{2}-\d{2}', status)
        if stamp:
            when = date.fromisoformat(stamp[0]).isoformat()
            if status.startswith('Rejected'):
                item['rejectionDate'] = when
            elif status.startswith('Interview scheduled'):
                interviews.append(dict(date=when, employer=employer, slug=slug))
        applications.append(item)
    return (updated[1] if updated else '', dict(applications=applications,
                                                outreach=outreach, interviews=interviews))
