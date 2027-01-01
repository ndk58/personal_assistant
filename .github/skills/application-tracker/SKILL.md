---
name: application-tracker
description: Update the private job application tracker when the user confirms a submission, rejection, interview, assessment, offer, withdrawal, or other application change.
---

# Job Application Tracker

Use this skill for all changes to the job application source of truth.

## Source of truth

The tracker is:

- `/workspaces/personal_data/work/personal/applications/Application_Tracker.md`

When the private database is initialized, SQLite is authoritative for structured
records. The tracker is its Markdown export and the source of narrative notes.
Before editing read the current work revision from GET /api/work on the local
dashboard or work_state in the private SQLite database. Follow the workflow
below for the Markdown export, then run the tracker import before any refresh.
Use dashboard/README.md for the private paths, revision checks and API.
Without a migrated database the Markdown register is authoritative. A job recommendation, lead, draft, or application
page does not prove submission. Spontaneous career outreach is not a formal vacancy
application unless the user explicitly confirms otherwise.

## Update workflow

1. Read the tracker before making changes.
2. Confirm from the user's message that the change is user-authorized and which event occurred.
3. Search existing rows for the employer and role or requisition ID before adding or updating anything.
4. Use the smallest valid change:
   - add a new formal application row;
   - add an outreach row;
   - update the status and notes of an existing record;
   - add interview, assessment, offer, or rejection details to notes;
   - add a source-reconciliation note when relevant.
5. Preserve existing rows and wording unless they are directly being corrected.
6. Update the summary counts and `Last updated` date after a change.
7. Read the resulting file and verify:
   - the record is not duplicated;
   - status and count changes agree;
   - the ID sequence is complete;
   - Markdown table formatting remains valid.

## Authorized events

Update formal applications for confirmed:

- submission;
- rejection or withdrawal;
- interview invitation or scheduled interview;
- interview completed;
- assessment or test;
- offer;
- offer accepted or declined;
- application moved to a new process stage.

Update outreach separately for confirmed:

- career email or other direct outreach;
- response;
- interview or meeting from outreach;
- withdrawal or rejection.

## New formal application

Add a row to the `Confirmed applications` table:

```markdown
| A### | YYYY-MM-DD | Employer | [Position](URL) | Location / setup | Status | Verified submission by the user; known details and caveats. |
```

- Generate the next available ID with the `A` prefix.
- Always fill the Applied date in the tracker and dashboard. Use the date the user supplies. If omitted, use the calendar date of the submission report in the user’s time zone and note this default in reconciliation. Update both records if corrected.
- Use `—` for genuinely unknown values.
- Link the direct requisition URL when known.
- Mark inferred or unconfirmed titles explicitly, for example: `— likely`.
- Do not invent location, salary, employment type, work setup, requisition ID, or response date.
- Keep agent compatibility scores separate from the record of the confirmed application.

## New outreach

Add a row to `Spontaneous applications and direct outreach`:

```markdown
| O### | YYYY-MM-DD | Employer | Target scope | Status | User-confirmed outreach details. |
```

- Generate the next available ID with the `O` prefix.
- Do not count outreach as a formal vacancy application.

## Status updates

Use clear status text and include the event date in notes.
Examples:

- `Awaiting response`
- `Interview scheduled — YYYY-MM-DD`
- `Interview completed — YYYY-MM-DD`
- `Assessment scheduled — YYYY-MM-DD`
- `Assessment completed — YYYY-MM-DD`
- `Offer received — YYYY-MM-DD`
- `Rejected — reported YYYY-MM-DD`
- `Withdrawn — YYYY-MM-DD`
- `Offer accepted — YYYY-MM-DD`
- `Offer declined — YYYY-MM-DD`

For a rejection, record only the evidence and feedback the user supplied. Silence is not
a rejection.

For an interview or assessment, preserve:

- date and time when known;
- time zone;
- interview stage or format;
- participants or panel when known;
- location or meeting link availability;
- preparation or next-action items.

Do not record meeting links or other sensitive private data unless the user explicitly
asks to retain them in the tracker.

## Summary and reconciliation

After any update:

- set `Last updated` to the confirmed current date;
- count all formal rows under `Confirmed applications`, excluding outreach;
- report the number awaiting response and rejected rows;
- count interviews and other active stages if the existing summary format supports them;
- update only facts established by current tracker evidence;
- add source/reconciliation notes for any correction or new confirmation.

## Safety rules

- Never add or change a row based only on an agent recommendation.
- Never mark an application sent unless the user explicitly confirmed it.
- Never assume a rejection from silence.
- Except for the application date default above, never infer dates, IDs, URLs, salary, location, or employment terms.
- Never remove historical evidence or overwrite a previous status; append a status
  history or update the existing status with a dated note.
- Prefer preserving ambiguity and adding an explicit "unconfirmed" or "to verify"
  qualifier.

## Refresh the private dashboard

For a migrated database, run `.venv/bin/python dashboard/import_edits.py tracker --revision N` using the revision checked before the edit. This also rebuilds the dashboard. Verify the SQLite records. On a conflict reconcile the latest data before reapplying the edit. For a standalone Markdown installation, run `python3 dashboard/build.py /workspaces/personal_data/work` from the assistant repository root. Verify the generated counts and affected record. Keep company aliases and application country overrides in the private dashboard's settings.json. Edit source data and rebuild instead of editing generated index.html.
