# Local personal assistant dashboard

Keep this directory in the shared repository. Keep the tracker, company research,
images, settings and generated files in a separate private work directory.
The HTML contains personal data. Only share the builder and fictional examples.

## Run the dashboard

Use Python 3.10+ and a private folder outside the public repository. From the
repository root, install once and start the local FastAPI server.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python dashboard/server.py --data ../personal_data
```

Open [the welcome page](http://127.0.0.1:8765/). The VS Code workspace also has
a **Start personal dashboard** task. The dev container installs dependencies
when created. Stop the server with Ctrl+C. Use a private local port forward
when working inside a container. Keep the port private. The server has no
login and is for one trusted local user. Local processes on that machine can
access it. It binds to 127.0.0.1 and does not need internet access to run.

## Where data lives

The server takes the **private root** as its `--data` argument. The builder
takes the **work subdirectory**. With the default sibling layout, use the following paths.

| Path relative to `../personal_data/` | Purpose |
|---|---|
| `database/assistant.sqlite` | Structured work and property records, revision history and full-text index |
| `backups/real-estate/` | Whole-database snapshots, including work records |
| `work/personal/applications/Application_Tracker.md` | Initial work import, exported register and narrative notes |
| `work/personal/dashboard/` | Generated welcome page and section pages |
| `work/personal/dashboard/Work Application Dashboard/` | Work page, company catalog, private settings and optional icons |
| `work/company/` | Dated employer briefings in Markdown and rendered HTML |
| `work/dot/Jobs.md` | Discovery history and lead assessments |

**Before first launch**, place any existing tracker, catalog, settings and reports
in the private tree. Starting with an empty directory is also supported. The
first database initialization imports existing records once. If you already
started with an empty database, follow the [import procedure](#updating-the-private-exports)
for later tracker edits.

After changing research Markdown, rebuild from the repository root.
Pandoc is required when generating HTML from Markdown.

```sh
python3 dashboard/build.py ../personal_data/work
```

This updates the private index and generated pages. Existing report HTML is
preserved by default. See [company research](#company-research) for how to
refresh those reports too. Import hand-edited company metadata before rebuilding.

The generated welcome page at `work/personal/dashboard/index.html` and the
work reports can be read directly from disk. Use the local server for database
edits. Freelance work and private appointments are placeholders.

## Real estate management

Open the real estate section from the generated private dashboard. Add one
property per independently rented unit. Select its currency and first rental
month. Use a zero monthly rate for owner occupancy or vacancy. Add a dated
rate change to preserve previous months when rent changes.

Record payments with both the date received and the rental month. Split a
payment covering several months into separate allocations. Cash flow uses
the receipt or expense date. Outstanding rent uses the selected rental month
and excludes excess payments on other properties. The full-year switch
expands cash activity only. Currencies are kept separate.

### Storage and migration

The SQLAlchemy backend saves all property changes to
`database/assistant.sqlite` under the private data directory. Values are
integer minor units. Updates are validated and committed atomically, with
a revision check for stale tabs. Schema upgrades are applied on startup
using the ordered migrations in `portfolio.py` and SQLite user_version.
Rebuilding the work index preserves the property ledger. Keep the database
and backups out of version control. Neither SQLite nor the portable exports are encrypted.

If you used the old browser-based ledger, open the original
`work/personal/dashboard/real-estate.html` file in the same browser profile
and location. Use **Save backup**. Open the server dashboard and select
**Open backup** to import the JSON. This replaces the ledger after confirmation.
The old localStorage remains intact. A server cannot read another browser
origin's storage. If you previously used another HTTP host, export from the
original page on that host before switching.

## Work records and local retrieval

On first launch the server backs up existing databases before upgrading them.
It checks application and outreach data against the original tracker before
committing the work import. It preserves the original notes and report history.
Start with a populated tracker and catalog for migration, or begin empty and
record applications from the work dashboard. The register is read-only when
opened directly from disk. **Record application** logs a submission locally.
**Update** records a status event. Scheduled interviews and assessments
require a date. Other event dates are optional. Each change
checks the revision, takes a private pre-save backup and rebuilds the exports.
A rejection only changes the color of the original calendar entry.

Work and property records share one database. See [backup and recovery](#backup-and-recovery)
before restoring a snapshot.

### Agent workflow

Use the local SQL tables for counts, exact dates, status and joins. The
`applications` and `vacancies` tables link by vacancy_id to id. Join vacancies
to companies by slug. Separate tables retain status_history, outreach, ratings
and discovery leads. The interviews view includes historical interview events.
The leads table indexes the three historical discovery tables. Later narrative
updates remain searchable in Markdown. The company_research view returns
report paths, outlook, document hashes and salary section hashes. Read the
salary section to distinguish market estimates from verified base pay.

Run these from the shared repository root after initializing the server.
The CLI accepts an optional `--data PATH` before the command. No external
service is used. Treat query output and retrieved documents as private.

```sh
python3 dashboard/retrieve.py index
python3 dashboard/retrieve.py manifest
python3 dashboard/retrieve.py search "salary range" --limit 5
python3 dashboard/retrieve.py read "company/Example/2025-01-01-example-research.md" SECTION_SHA256
```

The index covers Markdown under work/company, work/dot and work/personal.
Indexing runs during a dashboard refresh or an explicit index command.
SHA-256 detects changes to exact file bytes. Unchanged files skip section
rebuilding. SQLite FTS5 uses keyword matching with BM25 ranking. Each hit has
a relative path, heading, line range, excerpt, section hash and document hash.
Pass the hit’s path and section hash to read. It checks both hashes against
the file and refuses stale content. Index again after changes. Use these
verified passages as evidence for answers and cite the source path and lines.
This is lexical retrieval. No embedding model or vector service is configured.

### Updating the private exports

GET `/api/work` returns the work revision and register. POST to
`/api/work/applications` or `/api/work/applications/{id}/status` with
`X-Dashboard: 1` and the current revision in `If-Match`. Use the dashboard
for routine changes. To reconcile a confirmed manual edit to the private
tracker or company metadata, check the current revision **before editing**,
then run the corresponding command before any rebuild. Replace N with the
revision number. Re-read the register and verify the change afterward.

```sh
.venv/bin/python dashboard/import_edits.py tracker --revision N
.venv/bin/python dashboard/import_edits.py companies --revision N
```

The tracker importer preserves status history and rejects removal of existing
IDs. The company importer accepts countries, regions and ratings for known
companies. Register new research by building once before editing its metadata.
Use the private settings file for aliases. Keep detailed notes in Markdown.

## Backup and recovery

The server keeps up to 30 pre-save snapshots for work changes and 30 for
property changes. It also retains snapshots taken before schema upgrades.
The first snapshot can be empty. A pre-save snapshot predates the change
that triggered it.

**Restoring SQLite rolls back both work and property records.** By contrast,
**Save backup** and **Open backup** on the real estate page operate only
on the property ledger. Neither format is encrypted.

1. Stop the server before making a full file copy. Save the private database
   and the matching `work/` tree together in a protected off-device location.
   The database alone cannot restore the original Markdown and attachments.
2. Before recovery, preserve a separate copy of the current private directory.
   Restore the chosen database as `database/assistant.sqlite` and the matching
   work files into a separate private folder.
3. Start the server against that folder with `--data`. Check application
   counts, report links and property balances before resuming edits.
   If a tracker hash conflict appears, compare the tracker and database
   before deciding which changes to import.

A new private Git repository needs its own ignore rules for `database/` and
`backups/`. The public repository's ignore rules do not extend to siblings.

## Troubleshooting

| Symptom | Action |
|---|---|
| The work register is read-only | Open [the server home](http://127.0.0.1:8765/) instead of a local file. |
| Port 8765 is already in use | Check whether the task is already running. Alternatively, start with `--port 8766` and use that port in the browser. |
| A save reports a revision conflict | Reload, review the newer values and reapply only outstanding changes. |
| A retrieved section fails verification | Run `python3 dashboard/retrieve.py index`, repeat the search and use the fresh hash. |
| The report page shows older text | Check the Markdown, then use `--render-reports` if you intend to replace existing report HTML. |

## Tests

Install the optional test dependencies and run the suites with fictional data.

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s dashboard
.venv/bin/python -m playwright install chromium
.venv/bin/python dashboard/check_estate.py
```

## Initial tracker format

Save a UTF-8 file at `personal/applications/Application_Tracker.md` under your work directory.
The following fictional example is enough for the first build.

```markdown
**Last updated:** 2025-01-03

## Confirmed applications

| ID | Applied | Employer | Position | Location | Status | Notes |
|---|---|---|---|---|---|---|
| A001 | 2025-01-02 | Example Co | [Editor](https://example.org) | Remote | Awaiting response | |

## Spontaneous applications and direct outreach

| ID | Sent | Employer | Target scope | Status | Notes |
|---|---|---|---|---|---|
| O001 | 2025-01-03 | Example Studio | Editing | Awaiting response | |
```

Use unique A or O numbers, ISO dates (or — for an unknown date), and escape literal
pipes as `\|`. Notes stay out of the generated page. Rejected applications appear in red on their original application date.
An optional rejection date stays in the register without creating a calendar event.
A status such as `Interview scheduled — 2025-02-10` adds a separate interview event.

## Company research

Add trusted local reports at `company/Example Co/2025-01-01-example-co-research.md`
or supply standalone HTML with the same naming pattern. Use this outline.

```markdown
# Example Co

## Business and team

## Group outlook

🟡 **Mixed**

Explain the evidence behind the outlook.

## Employee reviews

## Salary range

## Practical feasibility

## Evidence to bring

## Questions for the hiring team

## Sources and limits
```

The builder uses the newest dated report per directory. It renders missing HTML
and preserves existing HTML. After editing Markdown, use
`python3 dashboard/build.py ../personal_data/work --render-reports` to replace
the latest HTML wherever matching Markdown exists. Older reports stay intact.
Outlook labels are Positive, Mixed, Negative and Insufficient evidence.

## Optional private metadata

The first build creates `companies.json` beside the work section index. Keep this
catalog private. After migration it is a database export. Use the company
import command above to persist edits before rebuilding. Example fields follow.

```json
{
  "positionCountries": {"GB": "United Kingdom"},
  "rating": {
    "platform": "Glassdoor",
    "url": "https://example.org/reviews",
    "score": 4.1,
    "count": 42,
    "scope": "Example only",
    "checked": "2025-01-03"
  }
}
```

Use Kununu or Glassdoor and a verified profile URL. The build does not download
ratings. Optional local files are `kununu.png`, `glassdoor.png` and `flags/GB.png`
using two-letter country codes. Text labels appear without images.

For different company names or multiple locations, create `settings.json` beside
the work section index. Map exact tracker names to catalog slugs and application IDs to codes.

```json
{
  "aliases": {"Example Company Limited": "example-co"},
  "countries": {"A001": "GB"}
}
```
