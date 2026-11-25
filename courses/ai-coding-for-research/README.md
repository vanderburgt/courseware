# AI coding for research

Journalists and researchers without programming experience build their own research tools with an AI coding agent: from idea to a web app on their own server, under their own domain name. Course language: Dutch.

## Workshops

| # | Folder | Title | Kind | Participant page |
|---|---|---|---|---|
| 1 | `workshops/prep` | Hoe software werkt | self-study at home, 2–2.5 h | `site/index.html` |
| 2 | `workshops/setup` | Je eigen werkplek | live, 3 h, under supervision | `site/index.html`, instructor notes in `instructor.md` |

The order and the shared skills are set in `course.toml`.

## What participants end up with

- Accounts: Hetzner Cloud, TransIP (domain), GitHub, Claude Pro.
- A Hetzner CX33 (Ubuntu 24.04) set up by `server/cloud-init.yaml`: firewall, key-only SSH, automatic updates, Claude Code, git, gh, Node, uv, Coolify.
- `~/courseware` (this repository) and `courseware install ai-coding-for-research`: the skills below plus `~/work/AGENTS.md` for their agent.
- Coolify at `https://coolify.<domain>`, apps at `https://<app>.<domain>`, a first app `hallo` online.

Monthly cost for a participant, as of November 2026: server about €8.50–9 plus VAT (CX33) and backups 20% of that, Claude Pro, a domain at a few euros per year. Check Hetzner's prices before quoting them; they rose in June 2026.

## Skills

| Skill | Where | Use |
|---|---|---|
| courseware | shared | update course material, find tutorial content |
| server-check | shared | check server security and tooling, explain it |
| github-login | shared | agent-driven `gh` device login, git identity |
| coolify | shared | deploy, logs, env vars, storage, basic auth via `coolify-api` |
| new-project | shared | new tool folder + private GitHub repo + AGENTS.md |
| idea-brief | this course | turn the idea from the prep into a short brief |

## Participant workspace

`workspace.md` becomes the generated block of `~/work/AGENTS.md` (`{{skills}}` and the other placeholders are filled in by `courseware install`). `workspace-notes.md` is written once below it: the "Mijn werkplek" section the agent fills in during setup and the participant can extend.
