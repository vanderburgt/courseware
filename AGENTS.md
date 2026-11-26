# courseware: instructions for agents working on this repository

This file is for agents that help the instructor write and maintain the courses. Agents on a participant's server follow `INSTALL.md` and the generated `~/work/AGENTS.md` instead.

Read `README.md` for the layout. The rules that matter most:

- **Two audiences.** Pages in `courses/*/workshops/*/site/` are for participants: journalists and researchers without programming experience, in the course language (Dutch for `ai-coding-voor-onderzoek`). Skill instructions, `INSTALL.md` and repository docs are in English. Skills tell the agent to speak the course language with the participant.
- **Participant pages are self-contained HTML**: one `index.html` per workshop with its assets beside it, no build step except `data-include`. Keep the visual language of `ai-coding-voor-onderzoek/workshops/prep/site/index.html` (its tokens, fonts, stepper diagrams, light and dark mode). The setup page reuses that page's CSS block verbatim, followed by its own additions; when the prep CSS changes, copy the block over.
- **Style of participant text**: short sentences, `je`, plain words, one idea per step, a "Klaar als" line per step in live workshops. Link back to the prep chapter that explains a concept rather than explaining it again.
- **One source per fact.** The cloud-init lives only in `server/cloud-init.yaml`; pages include it. Skill lists in the participant's AGENTS.md come from the skills' own frontmatter.
- **Skills** follow the Agent Skills format: `SKILL.md` with frontmatter `name` (equal to the folder, lowercase-hyphen) and a one-line `description` that says what the skill does and when to use it. Keep them harness-neutral: shell commands and files, no tool names of one specific agent. Scripts go in `scripts/`, commands for the participant's PATH in `bin/`.
- **Security defaults** in everything participants run: secrets never through the chat or into git, apps behind basic auth until the participant says otherwise, the Coolify dashboard never open to the internet, ask before anything that deletes, publishes or costs money.
- **Feedback** (`feedback/README.md`): every workshop page gets the feedback script at build time. It finds chapters (`section.ch > .chhead h3`), parts without chapter headings (`.part h2`) and steps (`.assign > div` with an `h4`) by that structure, and files feedback under their `id`, so keep the structure and do not rename ids without reason. One `<section class="ch" data-feedback-end="…">` per page places the end question.
- **Nothing private in the repository**: it is public for participants. No participant names, domains, IPs or tokens.
- **Facts about outside services** (Hetzner, TransIP, GitHub, Coolify, harness paths) change. Verify against the current docs or a dry run before changing a page, and say in the commit what was verified.

Before committing, run `python3 scripts/check.py` and fix every error. It validates manifests and skills, builds the site, checks local links, validates the cloud-init schema (when `cloud-init` is installed) and runs `bin/courseware` against a throwaway home directory.
