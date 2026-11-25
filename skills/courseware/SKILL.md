---
name: courseware
description: Course material, skills and agent instructions from the courseware repository (~/courseware). Use when the participant asks about their course, a workshop, a tutorial page or exercise, wants the newest course material or skills ("update de cursus"), or when skills or the workspace AGENTS.md seem missing or outdated.
---

# Courseware

The instructor's courseware repository is checked out at `~/courseware`. It holds the courses (tutorial pages, exercises), the shared skills and the server setup. Treat it as read-only: never edit, commit or push there. The participant's own work lives in their workspace (`~/work`).

## Commands

```bash
courseware status            # which course is installed, for which harnesses, broken links
courseware update            # git pull + install the same course again (new skills, new AGENTS.md block)
courseware list              # courses in the checkout
courseware install <course>  # first install, or switch course
```

`courseware` is on PATH after the first install (`~/.local/bin`). Before that, run `~/courseware/bin/courseware`.

What install does:
- links each skill of the course into the skill folder of each harness (`~/.claude/skills`, `~/.agents/skills`, `~/.hermes/skills`) and tools from a skill's `bin/` into `~/.local/bin`;
- writes the course block in `~/work/AGENTS.md` between `<!-- courseware:begin ... -->` and `<!-- courseware:end -->`. Text outside that block (the participant's notes, "Mijn werkplek") is kept on every update;
- writes `~/work/CLAUDE.md` with `@AGENTS.md`, so Claude Code reads the same file.

After an install or update, tell the participant to restart the agent in `~/work` (Claude Code: `/exit`, then `claude`), because skills and AGENTS.md are read at startup.

If `git pull` fails because of local changes in `~/courseware`, show `git -C ~/courseware status` and ask before running `git -C ~/courseware stash`; the changes were not supposed to be there.

## Finding course material

```
~/courseware/courses/<course>/course.toml                   title, workshops in order, skills
~/courseware/courses/<course>/workshops/<workshop>/site/    the tutorial page (index.html) the participant sees
~/courseware/courses/<course>/workshops/<workshop>/*.md     notes and exercises next to the page
~/courseware/server/                                         the cloud-init that set up this server
```

When the participant asks about a step from a tutorial page, read that page's HTML and answer from it, in their language, at their level.
