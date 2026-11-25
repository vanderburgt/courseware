# Server setup

`cloud-init.yaml` turns a fresh **Ubuntu 24.04** server at Hetzner Cloud (a CX23 in the course: 2 vCPU, 4 GB) into a participant's workplace. Participants paste it into the *Cloud config* field when they create the server (setup workshop, step 3). The setup tutorial shows this file through `data-include`, so this is the only copy.

## What it does

| Area | Setting |
|---|---|
| User | `dev` with passwordless sudo; the SSH keys chosen at Hetzner are copied from root; login shells start in `~/work` |
| SSH | keys only (`PasswordAuthentication no`); root keeps key login because Coolify manages the host as root over SSH |
| Firewall | ufw: deny incoming except 22, 80, 443. `courseware-docker-guard` (systemd, `DOCKER-USER` chain): from the internet only ports 80 and 443 reach containers, because Docker-published ports bypass ufw |
| Updates | unattended-upgrades daily, automatic reboot at 04:00 when a kernel update needs it |
| Memory | 4 GB swap file |
| Tools | git, gh, Node.js 24, uv, Claude Code (native installer, auto-updates), jq, sqlite3, ripgrep, tmux, build-essential |
| Coolify | official installer, version pinned in `COOLIFY_VERSION` (the one tested in the last dry run; it updates itself afterwards) |
| Coolify admin | created by the installer (`ROOT_USER_*`) with a random password; the credentials are kept in `/var/lib/courseware/coolify-admin` (root only) and in `~dev/.config/coolify/env` (mode 600), and removed from Coolify's `.env` |
| Coolify API | switched on, sign-up switched off, one `root` token for the agent, all through `php artisan tinker` in the Coolify container; stored in `~dev/.config/coolify/env` with `COOLIFY_URL=http://localhost:8000` |
| Agent bootstrap | `~dev/work/AGENTS.md` (+ `CLAUDE.md`): tells the participant's agent to log in to GitHub, accept the invitation, clone `vanderburgt/courseware` and follow `INSTALL.md`. `courseware install` replaces it |
| Claude Code | `~dev/.claude/settings.json` pre-approves the read-only commands of the setup, so permission prompts are about changes |
| Status | `server-status` (also at every login), log in `/var/log/courseware-setup.log`, rerun with `sudo courseware-setup` (every step is safe to repeat) |

Expected run time: about 10 minutes after boot (measure it in the dry run).

## Coolify stays off the internet

Nothing of Coolify itself is reachable from outside: not the dashboard (8000), not realtime (6001) or the terminal (6002), and Coolify gets no public domain. Two independent layers close those ports: the Hetzner Cloud Firewall (22, 80, 443 and ICMP inbound) and `courseware-docker-guard` on the server. Traefik on 80 and 443 serves only the participant's apps.

Consequences, all handled by the `coolify` skill:

- The agent uses the API on `http://localhost:8000`.
- GitHub cannot send webhooks, so the agent deploys after each push.
- Private repositories are connected with a read-only deploy key per repository (`coolify-api deploy-key`), not a GitHub App, which would need a public Coolify.
- A participant who wants to see the dashboard opens it through an SSH tunnel (`ssh -L 8000:localhost:8000 dev@<ip>`) and reads the login with `coolify-api admin` in that terminal.

Why not a public dashboard at `https://coolify.<domain>`: a fresh Coolify gives the admin account to whoever registers first, and keeps sign-up open afterwards. A public login page for a tool that is root on the server is also an attack surface nobody in this course should have to maintain.

## Why plain Ubuntu and not Hetzner's Coolify app

Hetzner's *Coolify* app ([hetznercloud/apps](https://github.com/hetznercloud/apps/tree/main/apps/hetzner/coolify)) is Ubuntu 24.04 with Docker; Coolify itself is installed by a script hooked into root's `.bashrc`, on the first interactive root login. Participants log in as `dev`, so that hook would never run, and its script is not in the public repository. This cloud-init also works on the app image, but nobody should then log in as root.

## Testing a change

1. `python3 scripts/check.py` runs `cloud-init schema` on the file (when cloud-init is installed) and checks the 32 KiB user-data limit.
2. Create a CX23 in a test project with the file as user data, for example with the [hcloud CLI](https://github.com/hetznercloud/cli):
   ```bash
   hcloud server create --name cw-test --type cx23 --image ubuntu-24.04 --location nbg1 \
     --ssh-key laptop --firewall werkplek --user-data-from-file server/cloud-init.yaml
   ```
3. `ssh dev@<ip>`, wait for `server-status`, then follow the setup page to the end and run `~/courseware/skills/server-check/scripts/check.sh`.
4. From outside: `curl -m 5 http://<ip>:8000` must time out. Open 8000 in the Hetzner firewall for a minute and try again: it must still time out (the host rule).
5. `hcloud server delete cw-test`.

Recovering the Coolify admin password if it is ever lost: `sudo docker exec -it coolify php artisan root:reset-password`.
