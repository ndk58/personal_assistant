# Offline personal assistant dashboard

Keep this directory in the shared repository. Keep the tracker, company research,
images, settings and generated files in a separate private work directory.
The HTML contains personal data. Only share the builder and fictional examples.

## Run

From the repository root with Python 3.10 or later, pass the path to your private work directory.

```sh
python3 dashboard/build.py ../personal_data/work
```

Open **`personal/dashboard/index.html`** under that directory. The welcome page
links to the work application dashboard and three placeholders for freelance work,
real estate management and private appointments. Each section links back home.
The original work dashboard URL remains available.

The menu and placeholders come from `home.py` and `index.template.html`.
They take no private inputs. The work section uses `work.template.html` and
the private tracker. Keep work settings, assets and the company catalog in
`personal/dashboard/Work Application Dashboard/`. Rebuild after edits to the
source templates. Generated pages are replaced on the next build.
The dashboard works offline. Run the same command after changing the tracker or company data.
No server, API key or package installation is required for a tracker-only build.
Pandoc is needed to turn Markdown briefings into HTML.

## Start with a tracker

Save a UTF-8 file at `personal/applications/Application_Tracker.md` under your work directory.
This fictional example is enough for the first build.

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
catalog as private source data. The builder updates report paths and retains
additional fields. For example, add these fields to a company's entry.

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

Run `python3 -m unittest discover -s dashboard` to test using temporary fictional data.
