# Installing courseware on a participant's server

Instructions for a coding agent (Claude Code, pi, Hermes, Codex or any other) that a participant has asked to set up their course server. The participant pasted a prompt from the setup tutorial; it named the course, for example `ai-coding-for-research`.

Talk to the participant in the course language (`language` in `courses/<course>/course.toml`; `nl` is Dutch). They are not programmers. Before each step, say in one sentence what you are about to do. When they have to act (open a link, type a code, restart you), say exactly what to do and wait.

## 0. Is the server ready?

```bash
server-status
```

It must say the setup is done (`Werkplek klaar`). While it is still running, tell the participant and check again every 30 seconds. If it failed, show the last 30 lines of `/var/log/courseware-setup.log`, explain them, and ask the participant to call the instructor.

## 1. Install the course

The repository is already at `~/courseware` (the participant's prompt cloned it there). Then:

```bash
~/courseware/bin/courseware install <course>
```

This links the course's skills for Claude Code (`~/.claude/skills`), for agents that read `~/.agents/skills` (pi, Codex and others) and for Hermes when it is installed, puts helper commands in `~/.local/bin`, and writes `~/work/AGENTS.md` plus `~/work/CLAUDE.md`. Show the participant the summary it prints, in plain words.

## 2. GitHub

```bash
gh auth status
```

When not logged in, follow `~/courseware/skills/github-login/SKILL.md` step by step (you drive a device login; the participant approves in their browser). Also do its step 3 (git identity) when already logged in but `git config --global user.email` is empty.

## 3. Check the server

```bash
~/courseware/skills/server-check/scripts/check.sh
```

Explain the result as `~/courseware/skills/server-check/SKILL.md` describes. At this point it is normal that the Coolify token is missing; that comes later in the tutorial. Ask the participant to open `http://<public-ip>:8000` on their laptop and confirm that it does not load.

## 4. Fill in "Mijn werkplek"

In `~/work/AGENTS.md`, below the courseware block, fill in what you know: the server's IP address (`curl -s http://169.254.169.254/hetzner/v1/metadata/public-ipv4`) and the GitHub username. Ask the participant for their domain name and fill it in. Leave the Coolify address for the Coolify step.

## 5. Restart

Skills and AGENTS.md are read when the agent starts. Tell the participant to restart you in the workspace:

- Claude Code: type `/exit`, then `cd ~/work && claude`
- pi: `/quit` or Ctrl+C twice, then `cd ~/work && pi`
- Hermes, Codex, others: quit, then start again from `~/work`

Then tell them to continue with the next step of the tutorial page.

## Updating later

`courseware update` pulls the newest material and reinstalls the same course. Never edit, commit or push inside `~/courseware`.
