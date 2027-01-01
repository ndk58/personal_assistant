"""Structured application records, company metadata and links to private Markdown."""
from contextlib import contextmanager
from datetime import date
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote

from knowledge import create_index, digest, reindex
from tracker import read_tracker


def migrate(conn):
    create_index(conn)
    for sql in (
        """CREATE TABLE work_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)""",
        """CREATE TABLE companies (slug TEXT PRIMARY KEY, name TEXT NOT NULL, metadata TEXT NOT NULL)""",
        """CREATE TABLE ratings (slug TEXT PRIMARY KEY REFERENCES companies, platform TEXT,
            score REAL CHECK(score BETWEEN 1 AND 5), reviews INTEGER, scope TEXT,
            checked TEXT, url TEXT)""",
        """CREATE TABLE reports (path TEXT PRIMARY KEY REFERENCES documents ON DELETE CASCADE,
            slug TEXT REFERENCES companies, report_date TEXT, outlook TEXT)""",
        """CREATE TABLE vacancies (id TEXT PRIMARY KEY, slug TEXT REFERENCES companies,
            employer TEXT NOT NULL, position TEXT NOT NULL, location TEXT, country TEXT, url TEXT)""",
        """CREATE TABLE applications (id TEXT PRIMARY KEY, vacancy_id TEXT UNIQUE REFERENCES vacancies,
            applied TEXT, status TEXT NOT NULL)""",
        """CREATE TABLE status_history (seq INTEGER PRIMARY KEY, application_id TEXT REFERENCES applications,
            status TEXT NOT NULL, event_date TEXT, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE TABLE outreach (id TEXT PRIMARY KEY, sent TEXT, employer TEXT, position TEXT, status TEXT)""",
        """CREATE VIEW interviews AS SELECT application_id,event_date,status FROM status_history
            WHERE status LIKE 'Interview%'""",
        """CREATE VIEW company_research AS SELECT r.slug,r.report_date,r.path,d.sha256,r.outlook,
            s.sha256 AS salary_hash, s.start_line AS salary_line
            FROM reports r JOIN documents d USING(path)
            LEFT JOIN sections s ON r.path=s.path AND lower(s.heading)='salary range'""",
    ):
        conn.exec_driver_sql(sql)


@contextmanager
def connection(work, write=False):
    path = work.parent / 'database/assistant.sqlite'
    db = sqlite3.connect(path.as_uri()+'?mode=rw', uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    finally:
        db.close()


def state(db, key):
    row = db.execute('SELECT value FROM work_state WHERE key=?',(key,)).fetchone()
    return row[0] if row else None


def remember(db, key, value):
    db.execute('INSERT OR REPLACE INTO work_state VALUES(?,?)',(key,value))


def put_company(db, entry):
    obj = entry.copy()
    slug, name = obj.pop('slug'), obj.pop('name')
    rating = obj.pop('rating', None)
    db.execute("""INSERT INTO companies VALUES(?,?,?) ON CONFLICT(slug) DO UPDATE SET
                name=excluded.name,metadata=excluded.metadata""",(slug,name,json.dumps(obj)))
    if rating:
        db.execute('INSERT OR REPLACE INTO ratings VALUES(?,?,?,?,?,?,?)',
                   (slug, rating['platform'],rating['score'],rating['count'],
                    rating['scope'],rating['checked'],rating['url']))


def catalog(db):
    result = []
    for c in db.execute("""SELECT c.*,platform,score,reviews,scope,checked,url
                           FROM companies c LEFT JOIN ratings USING(slug) ORDER BY c.rowid"""):
        item = dict(slug=c['slug'],name=c['name'],**json.loads(c['metadata']))
        if c['platform']:
            item['rating'] = dict(platform=c['platform'], score=c['score'],count=c['reviews'],
                                  scope=c['scope'],checked=c['checked'],url=c['url'])
        result.append(item)
    return result


def event_date(status):
    stamp = re.search(r'\d{4}-\d{2}-\d{2}',status)
    return date.fromisoformat(stamp[0]).isoformat() if stamp else None


def record(db, item):
    key = item['id']
    slug = item['slug']
    db.execute("INSERT OR IGNORE INTO companies VALUES(?,?,'{}')",(slug,item['employer']))
    db.execute('INSERT INTO vacancies VALUES(?,?,?,?,?,?,?)',
               (key,slug,item['employer'],item['position'],item['location'],item['country'],item['url']))
    db.execute('INSERT INTO applications VALUES(?,?,?,?)',(key,key,item['date'],item['status']))
    if not item['status'].startswith('Awaiting') and item['date'] != '—':
        db.execute('INSERT INTO status_history(application_id,status,event_date) VALUES(?,?,?)',
                   (key,'Submitted',item['date']))
    when = item['date'] if item['status']=='Awaiting response' else event_date(item['status'])
    db.execute('INSERT INTO status_history(application_id,status,event_date) VALUES(?,?,?)',
               (key,item['status'],when if when!='—' else None))


def dashboard_data(db):
    items, interviews = [], []
    for row in db.execute("""SELECT a.id, applied AS date,status,slug,employer,position,
                  location,country,url FROM applications a JOIN vacancies v
                  ON a.vacancy_id=v.id ORDER BY a.rowid"""):
        item = dict(row)
        when = event_date(item['status'])
        if when and item['status'].startswith('Rejected'):
            item['rejectionDate'] = when
        if when and item['status'].startswith('Interview scheduled'):
            interviews.append(dict(date=when,employer=item['employer'],slug=item['slug']))
        items.append(item)
    outreach = [dict(r) for r in db.execute('SELECT id,sent AS date,employer,position,status FROM outreach')]
    return dict(applications=items, outreach=outreach, interviews=interviews)


def seed(db, tracker, settings, companies):
    for c in companies:
        put_company(db,c)
    if tracker.exists():
        updated, data = read_tracker(tracker,settings,companies)
        for item in data['applications']:
            record(db,item)
        for item in data['outreach']:
            db.execute('INSERT INTO outreach VALUES(:id,:date,:employer,:position,:status)',item)
        if dashboard_data(db) != data:
            raise ValueError('Tracker migration failed round-trip verification')
        remember(db,'tracker_hash',digest(tracker.read_bytes()))
        remember(db,'updated',updated)
    remember(db,'revision','0')


def index_reports(db, work, companies):
    changed = reindex(db,work)
    slugs = {Path(unquote(c['briefingFile'])).parent.name:c['slug']
             for c in companies if c.get('briefingFile')}
    for row in db.execute("""SELECT path FROM documents WHERE kind='company'
                             AND path NOT IN (SELECT path FROM reports)""").fetchall():
        path = row[0]
        slug = slugs.get(Path(path).parent.name)
        if not slug:
            continue
        section = db.execute("""SELECT body FROM sections WHERE path=?
                    AND lower(heading)='group outlook' ORDER BY start_line LIMIT 1""",(path,)).fetchone()
        label = re.search(r'\b(Positive|Mixed|Negative|Insufficient evidence)\b',section[0]) if section else None
        db.execute('INSERT INTO reports VALUES(?,?,?,?)',
                   (path,slug,Path(path).name[:10],label[1] if label else None))
    return changed


def sync(work, tracker, settings, companies):
    with connection(work, True) as db:
        if state(db,'revision') is None:
            seed(db,tracker,settings,companies)
        else:
            known = {c['slug']:c for c in catalog(db)}
            for c in companies:
                if c['slug'] not in known:
                    put_company(db,c)
                elif c.get('briefingFile') and c['briefingFile']!=known[c['slug']].get('briefingFile'):
                    put_company(db,dict(known[c['slug']],briefingFile=c['briefingFile']))
        companies = catalog(db)
        index_reports(db,work,companies)
        return companies, state(db,'updated') or '', dashboard_data(db), int(state(db,'revision'))


def tracker_snapshot(db, path):
    """Keep the original narrative, source annotations and notes around SQL rows."""
    text = path.read_text() if path.exists() else ''
    data = dashboard_data(db)
    rows = {item['id']:item for item in data['applications']}
    total = len(rows)
    waiting = sum(r['status']=='Awaiting response' for r in rows.values())
    rejected = sum(r['status'].startswith('Rejected') for r in rows.values())
    summary = (f'**Status:** {total} confirmed applications; {waiting} awaiting response, '
               f'{rejected} rejected. {len(data["outreach"])} outreach records tracked separately.')
    updated = '**Last updated:** '+state(db,'updated')
    if not text:
        text = '# Application tracker\n\n'+updated+'\n'+summary+'\n'
    text = re.sub(r'^\*\*Status:\*\*.*$',lambda _:summary,text,flags=re.M)
    text = re.sub(r'^\*\*Last updated:\*\*.*$',lambda _:updated,text,flags=re.M)
    lines = text.splitlines()
    end = None
    for i,line in enumerate(lines):
        match = re.match(r'^\|\s*(A\d+)\s*\|',line)
        if match:
            item = rows.pop(match[1])
            parts = re.split(r'(?<!\\)\|',line)
            parts[6] = ' '+item['status']+' '
            lines[i] = '|'.join(parts)
            end = i+1
        elif line.startswith('| ID | Applied'):
            end = i+2
    if end is None:
        lines.extend(['','## Confirmed applications','',
                      '| ID | Applied | Employer | Position | Location | Status | Notes |',
                      '|---|---|---|---|---|---|---|'])
        end = len(lines)
    for i,item in enumerate(rows.values()):
        title = item['position']
        if item['url']:
            title = f'[{title}]({item["url"]})'
        cells = [item['id'],item['date'],item['employer'],title,item['location'],item['status'],'']
        lines.insert(end+i,'| '+' | '.join(v.replace('|',r'\|') for v in cells)+' |')
    return '\n'.join(lines)+'\n'


def change(store, work, revision, item, key=None):
    """Apply one confirmed submission or status event and export the register."""
    from portfolio import Conflict
    tracker = work/'personal/applications/Application_Tracker.md'
    with connection(work, True) as db:
        if int(state(db,'revision')) != revision:
            raise Conflict
        old = digest(tracker.read_bytes()) if tracker.exists() else None
        if old != state(db,'tracker_hash'):
            raise ValueError('Tracker changed outside SQLite. Reconcile the file before saving.')
        store.backup('work')
        if key is None:
            number = db.execute('SELECT max(CAST(substr(id,2) AS INTEGER)) FROM applications').fetchone()[0]
            key = f'A{(number or 0)+1:03d}'
            duplicate = db.execute("""SELECT 1 FROM vacancies WHERE (url<>'' AND url=?)
                    OR (lower(employer)=lower(?) AND lower(position)=lower(?) AND location=?)""",
                    (item['url'],item['employer'],item['position'],item['location'])).fetchone()
            if duplicate:
                raise ValueError('This vacancy is already recorded.')
            record(db,dict(item,id=key,status='Awaiting response'))
        else:
            status = item['status']
            when = item.get('date')
            if when:
                status += (' — reported ' if status=='Rejected' else ' — ')+when
            if not db.execute('UPDATE applications SET status=? WHERE id=?',(status,key)).rowcount:
                raise ValueError('Application not found')
            db.execute('INSERT INTO status_history(application_id,status,event_date) VALUES(?,?,?)',
                       (key,status,when))
        current = db.execute('''SELECT slug,position,url,status FROM vacancies v
                     JOIN applications a ON a.vacancy_id=v.id WHERE a.id=?''',(key,)).fetchone()
        info = {k:current[k] for k in ('position','url','status')}
        db.execute("UPDATE companies SET metadata=json_set(metadata,'$.application',json(?)) WHERE slug=?",
                   (json.dumps(info),current['slug']))
        remember(db,'revision',str(revision+1))
        remember(db,'updated',date.today().strftime('%d %B %Y').lstrip('0'))
        text = tracker_snapshot(db,tracker)
        tracker.parent.mkdir(parents=True,exist_ok=True)
        tmp = tracker.with_suffix('.md.tmp')
        tmp.write_bytes(text.encode())
        remember(db,'tracker_hash',digest(text.encode()))
    tmp.replace(tracker)
    return key
