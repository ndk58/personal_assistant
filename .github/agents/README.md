# GitHub Copilot Agents

Repository custom agents live in this directory with a `.agent.md` extension.

Each agent should contain YAML frontmatter followed by Markdown instructions:

```markdown
---
name: agent-name
description: Short description of the agent's purpose.
tools:
  - read
  - search
  - edit
---

# Agent Name

Agent instructions...
```
