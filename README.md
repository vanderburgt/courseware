# courseware

Course material, agent skills and tools for our courses on building research tools with AI coding agents. One repository for all courses: each course has workshops with their own training material (tutorial pages, exercises, instructor notes), and skills are either shared between courses or belong to one course.

The same repository serves two audiences:

- **Participants' agents** clone it on the participant's own server and install one course: its skills and the instructions for the participant's workspace. This works for Claude Code and for other harnesses (pi, Hermes, Codex) through the open formats [AGENTS.md](https://agents.md) and [Agent Skills](https://agentskills.io).
- **The public course site** is built from it: one static site with every course's tutorial pages, deployed with Coolify from the `Dockerfile`.

## Layout

```
courses/<course>/
  course.toml               title, language, summary, workshop order, shared skills to include
  README.md                 overview for instructors
  workspace.md              becomes the course block of ~/work/AGENTS.md on a participant's server
  workspace-notes.md        written once below it ("Mijn AI-setup"), then the participant's
  skills/<skill>/SKILL.md   skills only this course uses
  workshops/<workshop>/
    workshop.toml           title, kind (self-study | live | instructor), duration, summary;
                            instructor: published, but not listed on the course page, no feedback script;
                            optional highlight = true: a blue-bordered "start here" card on the course page
    site/                   published: index.html and its assets
    *.md                    not published: notes, exercises in progress
skills/<skill>/             shared skills (Agent Skills format: SKILL.md + scripts/ + bin/)
server/cloud-init.yaml      the participant server setup (Hetzner, Ubuntu 24.04, Coolify)
bin/courseware              installs a course for the harnesses on a participant's server
harness/pi/extensions/      what pi needs beyond skills: the permission extension
INSTALL.md                  what a participant's agent follows to install a course
scripts/build_site.py       builds dist/ (the public site)
scripts/check.py            checks manifests, skills, pages, links, cloud-init, installer and feedback
feedback/                   participants' feedback on the workshop pages (feedback/README.md)
Dockerfile, deploy/         nginx image serving dist/, with the feedback service
```

## Courses

| Course | Workshops |
|---|---|
| [AI coding voor onderzoek](courses/ai-coding-voor-onderzoek/) | prep (self-study), setup (live) |

## How a participant gets set up

1. **Prep at home** (`workshops/prep`): how software works, and accounts at Hetzner, a domain registrar, GitHub and Claude.
2. **Setup on the day** (`workshops/setup`), under supervision. The participant does: SSH key on the laptop → Hetzner project, SSH key, firewall (22, 80, 443) → CX23 with Ubuntu 24.04 and `server/cloud-init.yaml` → DNS `@` and `*` to the server → `ssh dev@<ip>` → `claude` login → one sentence: "Stel mijn AI-setup in voor de cursus …". The agent then follows the placeholder `~/work/AGENTS.md` from the cloud-init: GitHub device login (the participant types a code), clone this repository, `INSTALL.md` (`courseware install`, git identity, the participant's domain into Coolify, server check). Then the first app online.

Coolify is never reachable from the internet: the cloud-init creates its admin account and an API token for the agent, which works on `http://localhost:8000`. Details in `server/README.md`.

## Harness support

`courseware install <course>` (see `bin/courseware --help`):

| Harness | Skills | Workspace instructions |
|---|---|---|
| Claude Code | `~/.claude/skills/<name>` | `~/work/CLAUDE.md` imports `@AGENTS.md` |
| pi | `~/.agents/skills/<name>`, and `harness/pi/extensions/*.ts` in `~/.pi/agent/extensions/` | walks up from its directory to `~/work/AGENTS.md` |
| Codex | `~/.agents/skills/<name>` | `~/.codex/AGENTS.md` links to `~/work/AGENTS.md` |
| Hermes | `~/.hermes/skills/<name>` | reads `AGENTS.md` in the directory it starts in |
| Others reading Agent Skills | `~/.agents/skills` | `AGENTS.md` |

pi runs every command without asking. `harness/pi/extensions/courseware-toestemming.ts` makes it ask the participant before each command that changes something (not before commands that only read), as Claude Code does; `scripts/test_pi_gate.mjs` tests its decisions, and `courseware install` links it whenever pi is installed.

Codex and Hermes do not look above a project's git root, so each project's own `AGENTS.md` (made by the `new-project` skill) points back to `~/work/AGENTS.md`. Skills are symlinks into the checkout, so `courseware update` (a `git pull`) updates them in place; restart the agent afterwards.

## Writing material

- **New course**: `courses/<slug>/` with `course.toml`, `workspace.md`, `README.md`, and its workshops. Slugs are lowercase with hyphens.
- **New workshop**: `courses/<course>/workshops/<slug>/` with `workshop.toml` and `site/index.html`; add the slug to `workshops` in `course.toml`. A page is self-contained HTML; assets go next to it in `site/`. To show a file from the repository on a page without copying it, use `<pre data-include="path/from/repo/root"></pre>`; the build fills it in.
- **New skill**: `skills/<name>/SKILL.md` (shared, then list it under `[skills] shared` in each course that wants it) or `courses/<course>/skills/<name>/SKILL.md` (course-only). Frontmatter `name` equals the folder name; `description` is one line saying what it does and when to use it. Executables in a skill's `bin/` land on the participant's PATH.
- Course pages and participant-facing text in the course language; repository docs and skill instructions in English (agents follow them; skills tell the agent to talk to the participant in the course language).

Run the checks before committing:

```bash
python3 scripts/check.py
```

## Course site

```bash
python3 scripts/build_site.py          # → dist/
python3 -m http.server -d dist 8000    # look at it locally
```

Deploy on Coolify: new resource from this repository, build pack **Dockerfile**, port **80**, a domain such as `https://cursus.<domain>`. While the repository is private, Coolify needs access: *Private Repository (with GitHub App)*, or *(with Deploy Key)* plus that key as a read-only deploy key on the repository. Pushes to `main` rebuild the site by themselves with the GitHub App, or with a webhook (the resource's *Webhooks* tab, added under the repository's *Settings › Webhooks*); without either, press *Redeploy* after a push. The site publishes only the `site/` folders and `server/cloud-init.yaml`. Instructor notes are not on the site, but anyone who can read the repository can read them.

**Access key.** The site is closed with one shared key, set as the environment variable `SITE_KEY` on the Coolify resource (a-z, 0-9 and `-`, at least 8 characters, for example three random words: `zon-fiets-kaart`). Send participants the link `https://<site>/ai-coding-voor-onderzoek/?toegang=<key>`: it stores the key in a cookie for a year and drops it from the address. Anyone without the cookie gets a page with one password field (case-insensitive). Without a valid `SITE_KEY` nobody gets in; a new key locks everyone out until they use the new link. Search engines are told to stay away (`robots.txt`, `X-Robots-Tag`). This keeps strangers out, nothing more: the key is shared, so anyone with the e-mail gets in, and the same material is in this repository. The gate is in `deploy/` (`40-site-key.sh` writes the key into nginx at start); `scripts/check.py` tests it with a real nginx when one is installed. Do not also switch on Coolify's basic auth, and if Coolify health-checks the container, point it at `/robots.txt` (everything else answers 401 without the key).

**Feedback.** Every workshop page lets participants give feedback on a chapter, a step or selected text, and asks one question at the end. It is stored in the container: give the Coolify resource a volume at `/data` and an environment variable `DOCENT_KEY` (12 characters or more), then read it at `https://<site>/feedback/` or on any page with `?docent`. Details in `feedback/README.md`.

## Visibility and safety

The repository is **public**, so participants clone it without an account or invitation, and nobody but the maintainers can write to it. That matters more than who can read it: every participant's agent pulls skills and setup instructions from here and runs them, so write access is the thing to guard. Do not add participants as collaborators.

- Never commit participant data, credentials, private notes or anything else that should not be public. GitHub secret scanning with push protection is on and blocks pushes that contain known token formats; it does not catch everything.
- `main` is protected by a ruleset: no force pushes, no deletion.
- Pages and skills describe the setup openly. That is fine: the servers' safety rests on keys, firewalls and updates, not on the setup being secret.
