# Installing courseware on a participant's server

Instructions for a coding agent (Claude Code, pi, Hermes, Codex or another) on a participant's server set up with `server/cloud-init.yaml`. You get here from the setup's placeholder `~/work/AGENTS.md`, which already had you check `server-status`, log the participant in to GitHub and clone this repository to `~/courseware`.

**The participant has no technical background and this day is already a lot.** Speak their language (`language` in `courses/<course>/course.toml`; `nl` is Dutch), in short plain sentences. Do the work yourself; involve them only where this file says so. Do not show command output; say in one sentence what happened. Ask one question at a time.

## 1. Install the course

```bash
~/courseware/bin/courseware list                  # find the slug of the course they named
~/courseware/bin/courseware install <course>
```

This links the course's skills for Claude Code (`~/.claude/skills`), for agents that read `~/.agents/skills` (pi, Codex and others) and for Hermes when it is installed, puts `courseware` and `coolify-api` in `~/.local/bin`, and replaces the placeholder `~/work/AGENTS.md` with the course's own (plus `~/work/CLAUDE.md`). For pi it also links the course's permission extension (`~/.pi/agent/extensions/`): pi itself never asks before a command, with the extension it asks the participant before every command that changes something, as Claude Code does. It starts working after the restart in step 6.

## 2. Git identity

```bash
login=$(gh api user -q .login); id=$(gh api user -q .id); name=$(gh api user -q '.name // .login')
git config --global user.name "$name"
git config --global user.email "$id+$login@users.noreply.github.com"
```

The noreply address keeps their own e-mail address out of their commits. No need to explain this unless they ask.

## 3. Their domain

Ask: "Welke domeinnaam heb je geregistreerd?" Write it, without `www` or `https://`, under "Mijn AI-setup" in `~/work/AGENTS.md` (below the courseware block), together with:

- Server: `curl -s http://169.254.169.254/hetzner/v1/metadata/public-ipv4`
- Coolify: `alleen via de server (http://localhost:8000); dashboard: coolify-api admin`
- GitHub-gebruiker: `gh api user -q .login`

## 4. Coolify

The setup already created Coolify's admin account and a token for you. Connect the participant's domain:

```bash
coolify-api check
SERVER=$(coolify-api GET /servers | jq -r '.[] | select(.name == "localhost") | .uuid')
coolify-api PATCH /servers/$SERVER "{\"wildcard_domain\":\"https://<domain>\"}"
coolify-api GET /servers/$SERVER/proxy | jq -r .status       # "running"; otherwise POST /servers/$SERVER/proxy/restart
```

Then check DNS: `getent ahostsv4 test.<domain>` must give the server's IP. If not, tell them their domain does not point to the server yet, that this can take up to half an hour, and that they should check step 4 of the tutorial page (the two A records for `@` and `*`, the TransIP parking records removed). Go on regardless.

## 5. Check the server

```bash
~/courseware/skills/server-check/scripts/check.sh
```

Tell them only the result: "alles in orde", or what is wrong in one sentence each, and fix what `~/courseware/skills/server-check/SKILL.md` says you may fix. Ask them to open `http://<ip>:8000` on their laptop: it must not load.

## 6. Restart

Skills and AGENTS.md are read when the agent starts. Tell them:

- Claude Code: type `/exit`, then `claude`
- pi: type `/quit`, then `pi`
- Hermes, Codex, others: quit, then start the agent again

The login shell starts in `~/work`, so a plain restart is enough. Then they continue with the next step on the tutorial page.

## Updating later

`courseware update` pulls the newest material and reinstalls the same course. Never edit, commit or push inside `~/courseware`: it is the instructor's repository.
