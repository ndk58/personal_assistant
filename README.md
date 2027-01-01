# Personal Assistant

A VS Code workspace template for using GitHub Copilot on personal tasks while
keeping private data separate from the assistant's source repository.

## Workspace structure

The repository and personal data are kept in separate sibling directories:

```text
/workspaces
├── personal_assistant/  # This repository
└── personal_data/       # Private, task-specific data
```

The dev container binds `personal_data` into the development environment at
`/workspaces/personal_data`. The included VS Code workspace also exposes it as
a `personal_data` folder, making private data available without adding it to
the assistant repository.

## Getting started

1. Open this repository in VS Code.
2. Choose **Dev Containers: Reopen in Container** when prompted.
3. Open `personal_assistant.code-workspace` to view both folders together.

The expected private-data location is the sibling repository or directory
`../personal_data`. Add task files, notes, and configuration to that directory;
use the files in `personal_assistant` for reusable instructions, agents, skills,
and workspace configuration.

## Repository layout

```text
personal_assistant/
├── .devcontainer/
│   └── devcontainer.json        # Container and personal_data bind mount
├── .github/
│   ├── agents/                  # Custom Copilot agents
│   └── skills/                  # Repository skills
└── personal_assistant.code-workspace
                                # VS Code multi-root workspace
```

## Customization

- Add repository-specific agent instructions under `.github/agents/`.
- Add reusable, task-oriented guidance under `.github/skills/`.
- Adjust the bind mount or VS Code folders in
  `.devcontainer/devcontainer.json` and
  `personal_assistant.code-workspace`.

## Included skills

- **Base** — repository-wide coding guidance and public-repository privacy rules.
- **Markdown to PDF** — converts Markdown documents to PDF with Pandoc or
  WeasyPrint.
- **Application tracker** — provides guarded workflow instructions for updating
  a private application tracker stored under `personal_data`. The tracker itself
  is not stored in this public repository.
- **Job fit** — compares vacancies with private CV evidence and
  the latest private search filters. It checks eligibility and scores each role
  independently. Dot leads and reviews are logged privately unless marked
  as examples or excluded from recording.
- **Company research** — uses public employer research guidance and reads
  candidate-specific private data only from `personal_data/work/personal`.

## Privacy

Keep secrets, credentials, and sensitive personal records out of this
repository. Store them in `personal_data`, and verify ignore and sharing rules
before committing or publishing workspace changes.

This repository is public. Do not commit personal names, contact details,
employment or application records, résumés, interview notes, salary information,
meeting links, credentials, tokens, private keys, or other sensitive data.
Personal and task-specific information must remain under `personal_data`.
## Personal assistant dashboard

[Run the local dashboard](dashboard/README.md) with a welcome menu for work applications, freelance work, real estate and appointments. Start the **Start personal dashboard** task in VS Code and open [the local assistant](http://127.0.0.1:8765/). SQLite stores work and property records and indexes private Markdown for local retrieval. The templates and builder live here. The generated dashboard stays in the private work directory.
