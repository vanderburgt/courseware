# AI coding voor onderzoek

Journalists and researchers without programming experience build their own research tools with an AI coding agent: from idea to a web app on their own server, under their own domain name. Course language: Dutch.

## Workshops

| # | Folder | Title | Kind | Participant page |
|---|---|---|---|---|
| 1 | `workshops/prep` | Hoe software werkt + voorbereidingen | self-study at home, 45 to 60 minutes | `site/index.html` |
| 2 | `workshops/setup` | Je setup installeren + je eerste tool | live, 3 h, the instructor and 4 to 6 participants go through the page together | `site/index.html` |
| | `workshops/docent` | Draaiboek workshopdag | for the instructor: published at `/ai-coding-voor-onderzoek/docent/`, not listed on the course page | `site/index.html` |

The order and the shared skills are set in `course.toml`.

## What participants end up with

- Accounts: Hetzner Cloud, TransIP (domain), GitHub, and Claude Pro or, for pi, OpenRouter with credits.
- A Hetzner CX23 (Ubuntu 24.04, 2 vCPU, 4 GB) set up by `server/cloud-init.yaml`: firewall, key-only SSH, automatic updates, Claude Code and pi, git, gh, Node, uv, and Coolify closed to the internet with an API token ready for the agent.
- `~/courseware` (this repository) and `courseware install ai-coding-voor-onderzoek`, done by their agent after one sentence from them: the skills below plus `~/work/AGENTS.md`.
- Apps at `https://<app>.<domain>`, a first app `hallo` online.

Participants have no technical background. They do six hands-on steps; the agent does the rest. The cloud-init installs everything, creates the Coolify admin account and stores an API token for the agent; its placeholder `~/work/AGENTS.md` tells the agent how to set up the workspace after one sentence from the participant. The run sheet for the day is `workshops/docent`, the security model is in `server/README.md`.

Monthly cost for a participant, as of November 2026: CX23 about €5.50–6 plus VAT, backups 20% of that, Claude Pro, a domain at a few euros per year; together about €30. Check Hetzner's prices before quoting them; they rose in June 2026.

## Skills

| Skill | Where | Use |
|---|---|---|
| courseware | shared | update course material, find tutorial content |
| server-check | shared | check server security and tooling, explain it |
| github-login | shared | agent-driven `gh` device login, git identity |
| coolify | shared | deploy keys, deploy after push, logs, env vars, storage, basic auth via `coolify-api` |
| new-project | shared | new tool folder + private GitHub repo + AGENTS.md |
| idea-brief | this course | turn the idea from the prep into a short brief |

## Participant workspace

`workspace.md` becomes the generated block of `~/work/AGENTS.md` (`{{skills}}` and the other placeholders are filled in by `courseware install`). `workspace-notes.md` is written once below it: the "Mijn AI-setup" section the agent fills in during setup and the participant can extend.
