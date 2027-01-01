# GitHub Copilot skills

Skills describe repeatable tasks for the [personal assistant](../../README.md). Each skill has a dedicated directory and a `SKILL.md` file. Open the linked instructions for the full workflow.

| Skill | When to use it | Result |
|---|---|---|
| [Base](base/SKILL.md) | Implement or review a change in this repository | Focused edits, validation and a privacy check |
| [Job fit](job-fit/SKILL.md) | Assess vacancies against a private CV and current search filters | Eligibility, fit, gaps and next steps. Dot leads also trigger private logging and employer research. |
| [Company research](company-research/SKILL.md) | Investigate an employer or recruiter | Sourced briefing, practical constraints, pay evidence and interview questions |
| [Application tracker](application-tracker/SKILL.md) | Record a user-confirmed submission, outreach or status change | Updated private records, counts and dashboard |
| [Markdown to PDF](markdown-to-pdf/SKILL.md) | Export a Markdown document | PDF beside the source or at the requested destination |

## Work records and privacy

A lead, a recommendation and a confirmed application have different meanings. Check existing records before adding a submission. Track spontaneous outreach separately. A job evaluation does not authorize applying or contacting anyone.

The default private root is `/workspaces/personal_data`. After migration, SQLite owns structured records. Markdown contains long-form evidence and notes. Use the dashboard for routine changes. For an authorized edit to a tracker or catalog export, follow the [revision and import procedure](../../dashboard/README.md#updating-the-private-exports) before rebuilding. A rebuild can replace generated files.

Use [local retrieval](../../dashboard/README.md#agent-workflow) to locate and verify relevant evidence. Keep private details out of public examples, scripts and external queries. Respect requests for a read-only evaluation.

## Adding a skill

Create `<skill-name>/SKILL.md` with YAML frontmatter followed by instructions. Keep supporting scripts under the same directory when they serve only that skill. Shared dashboard logic belongs in [dashboard](../../dashboard/).

```markdown
---
name: example-review
description: Review a fictional report for missing source citations.
---

Read the supplied report. Identify claims without evidence and list the
sections to revisit. Leave the source unchanged.
```

Document the inputs, permitted changes, output location and verification steps. Test with fictional data, including the case where a required input is missing. Add the new skill to the table above.
