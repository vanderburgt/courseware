# Workshop day: what must be ready

The working list while we prepare the workshop day. Tick an item only when its test passed; the test is named behind it. Not published on the site.

Started 2026-12-02. The self-study page (`workshops/prep`) was out of scope, except for three changes asked for on 2026-12-02: 45 to 60 minutes instead of two hours, UI explained, and pi named as the open alternative to Claude.

## 1. Hetzner test project

- [x] API token of the Momus Hetzner project on the devbox, in `/work/state/hcloud-token` (mode 600). Test: `python3 scripts/dryrun.py status` answers without an error.
- [x] Token is read-write. Test: `dryrun.py up` created servers (2026-12-02).

## 2. Cloud-init (`server/cloud-init.yaml`)

- [x] Dry-run script: `scripts/dryrun.py` (stages setup, inside, outside, install, app, rerun, reboot; see `server/README.md`).
- [x] Run with the then pinned Coolify 4.7.8 (fsn1). Found and fixed: the shared skills list was gone from `course.toml`; the docker guard did not cover IPv6. After the fixes 0 FAIL.
- [x] Run with Coolify 4.7.10 from scratch (nbg1): 131 checks, 0 FAIL. `COOLIFY_VERSION` is now 4.7.10.
- [x] Final run with the file as committed (nbg1, 4.7.10): 131 checks, 0 FAIL.
- [x] Setup duration measured: `dev` can log in after 67 to 106 s, ready after 2.9 to 4.7 min. The pages and `server-status` now say "ongeveer 5 minuten".
- [x] Warnings explained: `github` and `git-identity` are the steps a person does.
- [x] By hand on a test server, with a real domain (2026-12-02, with Claude Code): steps 6 to 9 of the setup page. `hallo` came online over https with a Let's Encrypt certificate, server-check without warnings.
- [x] Test servers removed. Test: `dryrun.py down` says nothing is left.

Seen during the runs: a CX23 was refused in nbg1 once ("error during placement") and available there fifteen minutes later. Participants may have to pick the other location; step 3 of the setup page says so.

## 2b. A participant on pi + OpenRouter (added 2026-12-02)

- [x] Facts checked against pi 1.7.0's own docs: npm package `@earendil-works/pi-coding-agent`, `pi auth login openrouter --api-key` (no echo), skills in `~/.agents/skills`, `AGENTS.md` from the working folder upwards, no permission prompts.
- [x] cloud-init installs pi on every server.
- [x] Permission extension for pi (`harness/pi/extensions/courseware-toestemming.ts`), linked by `courseware install`. Tests: `scripts/test_pi_gate.mjs` (decisions); in real pi on the devbox: refused without a screen, and in the terminal screen (tmux) "Nee" blocked and "Ja" ran.
- [x] Real question to pi through OpenRouter after `courseware install` in a throwaway home: names the six skills, reads `AGENTS.md`, read-only command runs, changing command held back.
- [x] Hetzner dry run with pi in the cloud-init (nbg1, 2026-12-02): 137 checks, 0 FAIL; ready after 3.1 min, pi adds about 10 s. A real question to pi on that server (`OPENROUTER_API_KEY=... PI_MODEL=... dryrun.py check install`): skills, `AGENTS.md`, read-only command and the held-back command all as expected; no key left on the server.
- [x] Model for the pi participant, decided 2026-12-02: `moonshotai/kimi-k2.6` (the tests ran on it); named on the instructor page.
- [ ] By hand: step 6 (pi block) to 9 on a test server with a real OpenRouter key.
- [x] Pages say pi (with OpenRouter or EdenAI) is the open source / open weights alternative: prep step 4, setup intro and step 6, course page, instructor page.
- [ ] EdenAI with pi: not built into pi; works through `~/.pi/agent/models.json` (OpenAI-compatible endpoint `https://api.edenai.run/v3`) according to both docs, but untested here (no EdenAI key). Try it before promising it to a participant.

## 3. Setup page (`workshops/setup`)

- [x] Browser test: values fill the commands, cloud-init on the page, stepper, phone width, dark mode. Test: `scripts/browser_test.py`.
- [x] Times and server messages match the dry run. The Hetzner console labels are checked in the test by hand (section 2).
- [x] Decided 2026-12-02: no changes for going through it together; the page stays as it is.

## 4. Instructor page (`workshops/docent`)

- [x] First version: checklists, participant sheet, run sheet with clock times, what goes wrong, fallbacks, security questions. Replaces `workshops/setup/instructor.md`. Test: `scripts/browser_test.py`.
- [x] Published at `/ai-coding-voor-onderzoek/docent/`, not listed on the course page, no feedback script. Test: `scripts/check.py`.
- [x] Decided 2026-12-02: no key of its own; behind the site key and unlisted is enough.
- [ ] Content and times read by the instructor.
- [x] Setup time updated from the dry run (about 5 minutes).

## 5. Guardrails repository for participants (interactive session, after 1 to 4)

To put together with the instructor; nothing built yet.

- [ ] Where it lives: this repository (`workspace.md` + skills, installed by `courseware install`) or a separate one.
- [ ] `AGENTS.md` for the participant's workspace: review of the current `workspace.md`.
- [ ] Skill: design for data-rich apps (tables, maps, charts, filters; looks good and works on a phone).
- [ ] Skill: finding the right datasets (CBS, PDOK, data.overheid.nl, Woo documents, ...), with provenance.
- [ ] Skills: journalistic method (hypothesis, verification, sources, privacy and AVG, right of reply).
- [ ] Skill: testing what was built before saying it works.
- [ ] Each skill has a test: `scripts/check.py` for the format, and a run with an agent on a test server for the behaviour.

## 6. Before the day

- [ ] Repository public, ruleset and push protection verified (they only work once it is public).
- [ ] Course site redeployed from `main` (done 2026-12-02 for the state of that afternoon; again after later changes); setup, instructor and feedback pages checked on the live site.
- [ ] CX23 orderable in Nuremberg and Falkenstein. Test: `dryrun.py up` on the day before.
- [ ] The checklists on the instructor page done.
