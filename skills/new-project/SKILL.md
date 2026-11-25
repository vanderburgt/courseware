---
name: new-project
description: Start a new tool or app for the participant as its own project folder in ~/work with git, a private GitHub repository, AGENTS.md, README and .gitignore that keeps data and secrets out. Use when the participant wants to begin building something new, a new tool, a new app or a new experiment.
---

# New project

Each tool gets its own folder in the workspace, its own git history and its own private GitHub repository. That keeps projects apart, lets Coolify deploy each one separately and lets the participant throw an experiment away without harm.

## 1. Agree on the basics (ask, one question at a time)

- What it should do, in one or two sentences. If there is a brief in `~/work/ideas/`, read it and confirm.
- A short name: lowercase, words joined with hyphens (`raadsbesluiten`, `woo-tracker`). It becomes the folder, the GitHub repository and the web address `<name>.<domain>`.
- Check the name is free: `ls ~/work/<name>` and `gh repo view <name>` must both fail.

## 2. Create it

```bash
cd ~/work && mkdir <name> && cd <name> && git init -b main
```

Write these files (in the participant's language for text they read):

`AGENTS.md`:

```markdown
# <name>

<What it does, for whom, in two or three sentences.>

Course rules for this workspace: read ~/work/AGENTS.md first (some agents do not load it from here).

## Sources
<Where the data comes from: URL, API, dataset; licence or terms; how often it changes.>

## How it works
<Filled in as the project grows: frontend, backend, database, where data is stored.>

## Run and deploy
<How to start it locally and the test command. Online: https://<name>.<domain> via Coolify.>

## Decisions
<Dated one-liners of choices the participant made, so later sessions know why.>
```

`CLAUDE.md`: one line, `@AGENTS.md`.

`README.md`: title, what it does, the web address once it is online.

`.gitignore`:

```
.env
.env.*
data/
*.sqlite
*.db
node_modules/
.venv/
__pycache__/
.DS_Store
```

## 3. First commit and GitHub

```bash
git add -A && git commit -m "Nieuw project: <name>"
gh repo create <name> --private --source . --push --description "<one line>"
```

Private by default. Making a repository public is the participant's decision; ask, and explain that everything in its history becomes visible.

## 4. Next

- Build in small steps, commit after each step that works.
- Choose a stack the participant can keep running: one `Dockerfile`, a single process, SQLite or files in `/data` for storage. Python (FastAPI) or Node are both fine; pick one and stay with it.
- Put it online with the `coolify` skill as soon as there is something to see, behind a password until the participant says otherwise.
