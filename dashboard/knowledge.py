"""Private, local full-text retrieval. Canonical document contents stay in Markdown."""
import hashlib
import re


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def create_index(conn):
    for sql in (
        """CREATE TABLE documents (
          path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, kind TEXT NOT NULL,
          indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE VIRTUAL TABLE sections USING fts5(
          path, heading, body, start_line UNINDEXED, end_line UNINDEXED, sha256 UNINDEXED,
          tokenize='unicode61 remove_diacritics 2')""",
        """CREATE TABLE leads (
          source TEXT REFERENCES documents(path) ON DELETE CASCADE,
          line INTEGER, kind TEXT, reported TEXT, employer TEXT, position TEXT,
          score TEXT, location TEXT, compensation TEXT, listing TEXT,
          PRIMARY KEY(source,line))""",
    ):
        conn.exec_driver_sql(sql)


def chunks(text):
    """Heading boundaries plus bounded windows for long tables and notes."""
    lines = text.splitlines(keepends=True)
    heading, start, size, fence = '', 0, 0, None
    for i, line in enumerate(lines):
        match = not fence and re.match(r'^#{1,6}\s+(.+)', line)
        if i > start and (match or size + len(line) > 4000):
            yield heading, start + 1, i, ''.join(lines[start:i])
            start, size = i, 0
        if match:
            heading = match[1].strip()
        if line.startswith(('```','~~~')):
            fence = None if fence == line[:3] else fence or line[:3]
        size += len(line)
    if lines:
        yield heading, start + 1, len(lines), ''.join(lines[start:])


def lead_rows(text):
    group = None
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith('## '):
            group = None
        if not line.startswith('|'):
            continue
        parts = [v.strip() for v in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
        if parts[0] in ('#', 'Discussed', 'First reported'):
            group = {'#':'permanent', 'Discussed':'watchlist', 'First reported':'freelance'}[parts[0]]
            continue
        if not group or parts[0].startswith(('-', ':')):
            continue
        if group == 'permanent':
            parts = parts[1:]
        if len(parts) != 8:
            raise ValueError(f'Unexpected lead columns at line {number}')
        yield (number, group, *parts[:6], parts[-1])


def reindex(conn, work):
    existing = dict(conn.execute('SELECT path,sha256 FROM documents').fetchall())
    changes = []
    for folder in ('company', 'personal', 'dot'):
        for file in sorted((work / folder).rglob('*.md')):
            if not file.is_file() or file.resolve() != file.absolute():
                continue
            path = file.relative_to(work).as_posix()
            raw = file.read_bytes()
            sha = digest(raw)
            if existing.pop(path, None) == sha:
                continue
            text = raw.decode('utf-8')
            changes.append(path)
            conn.execute('DELETE FROM sections WHERE path=?', (path,))
            conn.execute('DELETE FROM documents WHERE path=?', (path,))
            conn.execute('INSERT INTO documents(path,sha256,kind) VALUES(?,?,?)', (path,sha,folder))
            conn.executemany('INSERT INTO sections VALUES(?,?,?,?,?,?)', (
                (path,h,b,a,z,digest(b.encode())) for h,a,z,b in chunks(text)))
            if path == 'dot/Jobs.md':
                conn.executemany('INSERT INTO leads VALUES(?,?,?,?,?,?,?,?,?,?)',
                                 ((path,*row) for row in lead_rows(text)))
    for path in existing:
        conn.execute('DELETE FROM sections WHERE path=?', (path,))
        conn.execute('DELETE FROM documents WHERE path=?', (path,))
    return {'changed':changes, 'removed':sorted(existing)}


def search(conn, query, limit=8):
    terms = re.findall(r'\w+', query)
    if not terms:
        return []
    expression = ' AND '.join('"' + term + '"' for term in terms)
    rows = conn.execute("""SELECT s.path,heading,start_line,end_line,s.sha256,
           d.sha256 AS document_sha256, snippet(sections,2,'[',']',' … ',18) AS excerpt
           FROM sections s JOIN documents d ON d.path=s.path WHERE sections MATCH ?
           ORDER BY bm25(sections,3,5,1),s.path,start_line LIMIT ?""",
           (expression, max(1,min(100,limit))))
    return [dict(zip([c[0] for c in rows.description], r)) for r in rows]


def read_section(conn, work, path, sha):
    row = conn.execute("""SELECT start_line,end_line,d.sha256 FROM sections s
        JOIN documents d ON s.path=d.path WHERE s.path=? AND s.sha256=?""",(path,sha)).fetchone()
    if not row:
        raise ValueError('Unknown section hash or path. Refresh the index and search again.')
    file = work / path
    if file.resolve() != file.absolute() or not file.resolve().is_relative_to(work.resolve()):
        raise ValueError('Document outside the private work tree')
    raw = file.read_bytes()
    body = ''.join(raw.decode().splitlines(keepends=True)[row[0]-1:row[1]])
    if digest(raw) != row[2] or digest(body.encode()) != sha:
        raise ValueError('Document changed. Refresh the index and search again.')
    return body
