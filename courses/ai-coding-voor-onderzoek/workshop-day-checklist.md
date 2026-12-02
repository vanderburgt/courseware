# Workshop day: what must be ready

The working list while we prepare the workshop day. Tick an item only when its test passed; the test is named behind it. Not published on the site.

Started 2026-12-02. Out of scope for now: the self-study page (`workshops/prep`).

## 1. Hetzner test project

- [ ] API token of the Momus Hetzner project on the devbox, in `/work/state/hcloud-token` (mode 600). Test: `python3 scripts/dryrun.py status` answers without an error.
- [ ] Token is read-write (creating servers needs that). Test: `dryrun.py up` gets past `== create`.

## 2. Cloud-init (`server/cloud-init.yaml`)

- [x] Dry-run script: `scripts/dryrun.py` (stages setup, inside, outside, install, app, rerun, reboot; see `server/README.md`). Test: `scripts/check.py` parses it; refuses to run without a token.
- [ ] First real run with the pinned Coolify (4.7.8). Test: `dryrun.py up`, 0 FAIL.
- [ ] Run with the current stable Coolify (4.7.10 on 2026-12-02). Test: `dryrun.py up --coolify-version 4.7.10`, 0 FAIL; then set `COOLIFY_VERSION`.
- [ ] Setup duration measured, and the pages say the measured time (setup page step 3 and 5, `server-status`, instructor page `#setup-min`).
- [ ] Every FAIL and warning from the runs fixed or explained here.
- [ ] By hand on a test server, with a real domain: steps 6 to 9 of the setup page (Claude login, the sentence of step 7, GitHub code, `hallo` over https, server-check). Needs the owner's GitHub account while the repository is private.
- [ ] Test servers removed. Test: `dryrun.py down` says nothing is left.

## 3. Setup page (`workshops/setup`)

- [x] Browser test: values fill the commands, cloud-init on the page, stepper, phone width, dark mode. Test: `scripts/browser_test.py`.
- [ ] Text matches what the dry run showed (Hetzner console labels, times, messages on the server).
- [ ] Reads well for a group going through it together with the instructor (now written for working alone with a raised hand).
- [ ] Open question: which changes does the instructor still want on this page?

## 4. Instructor page (`workshops/docent`)

- [x] First version: checklists, participant sheet, run sheet with clock times, what goes wrong, fallbacks, security questions. Replaces `workshops/setup/instructor.md`. Test: `scripts/browser_test.py`.
- [x] Published at `/ai-coding-voor-onderzoek/docent/`, not listed on the course page, no feedback script. Test: `scripts/check.py`.
- [ ] Reviewed by the instructor: content, times, and whether "behind the site key, unlisted" is closed enough (the alternative is behind `DOCENT_KEY`).
- [ ] Times and pitfalls updated from the dry run.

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
- [ ] Course site redeployed from `main`; setup, instructor and feedback pages checked on the live site.
- [ ] CX23 orderable in Nuremberg and Falkenstein. Test: `dryrun.py up` on the day before.
- [ ] The checklists on the instructor page done.
