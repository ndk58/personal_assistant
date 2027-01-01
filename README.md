# Personal Assistant

Run a local dashboard for job applications, company research and rental properties. The assistant also includes reusable GitHub Copilot agents and skills. You can use the dashboard independently of Copilot.

## Quick start

From the repository root on Linux or macOS, use Python 3.10 or later with SQLite FTS5 support.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python dashboard/server.py --data ../personal_data
```

Open [the dashboard](http://127.0.0.1:8765/). Stop the server with Ctrl+C. A new private directory starts empty. If you have an existing application tracker, read the [migration guide](dashboard/README.md#work-records-and-local-retrieval) before first launch.

The server listens on the local loopback interface and has no login. Use it on a trusted machine and keep port 8765 private. Anyone with access to that local service can view and change records.

## What you can do

| Section | Features |
|---|---|
| Work applications | Record submissions, update statuses, view a calendar and search company briefings. Recording a submission does not contact an employer. |
| Company research | Review employee ratings, business outlook, pay evidence and interview questions. |
| Real estate | Track properties, rent changes, partial payments and expenses. Review monthly cash flow by currency. |
| Freelance work and private appointments | Menu placeholders for future features. |

## Workspace layout

The [VS Code workspace](personal_assistant.code-workspace) opens three sibling directories. Only the first directory contains the shared engine.

```text
workspaces/
├── personal_assistant/   Public code, templates, documentation and tests
├── personal_data/        Private database, Markdown, exports and backups
└── creative_cafe/        Independent creative projects
```

For the [Dev Container](.devcontainer/devcontainer.json), create both sibling directories before reopening the repository in the container. Empty directories are sufficient. The container mounts them under `/workspaces`, installs Python dependencies and document tools, and forwards port 8765. Open `personal_assistant.code-workspace` and choose **Tasks → Run Task → Start personal dashboard**. Skip the terminal launch if the task is already running.

For a standalone terminal installation, `--data` can point to another private directory outside the shared repository. The creative workspace is optional for that installation. Some skills assume the default container paths.

## How the pieces fit together

- [FastAPI server](dashboard/server.py) serves the local pages and validates write requests with the work and property modules.
- SQLite stores application records, company metadata, property accounts and a private full-text index. Markdown holds detailed research and notes.
- [The builder](dashboard/build.py) produces the private dashboard from reusable templates. Open the server URL for editing. Static files are useful for reading work reports.
- [Local retrieval](dashboard/README.md#agent-workflow) ranks matching sections and verifies their SHA-256 hashes against the source files.

See the [dashboard guide](dashboard/README.md) for storage, backups, imports, report formats, testing and troubleshooting. See [agents](.github/agents/README.md) for the base agent and [skills](.github/skills/README.md) for task-specific workflows.

## Keep private data separate

Never commit personal records, generated dashboards, query results, database snapshots or credentials here. Use fictional examples in tests and documentation. A sibling directory has its own Git rules. Check its permissions, ignore patterns and remotes separately. Keep a private backup of both SQLite and the Markdown source files.
