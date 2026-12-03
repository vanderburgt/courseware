# Server setup

`cloud-init.yaml` turns a fresh **Ubuntu 24.04** server at Hetzner Cloud (a CX23 in the course: 2 vCPU, 4 GB) into a participant's workplace. Participants paste it into the *Cloud config* field when they create the server (setup workshop, step 3). The setup tutorial shows this file through `data-include`, so this is the only copy.

## What it does

| Area | Setting |
|---|---|
| User | `dev` with passwordless sudo; the SSH keys chosen at Hetzner are copied from root; login shells start in `~/work` |
| SSH | keys only (`PasswordAuthentication no`); root keeps key login because Coolify manages the host as root over SSH |
| Firewall | ufw: deny incoming except 22, 80, 443. `courseware-docker-guard` (systemd, `DOCKER-USER` chain in iptables and ip6tables): from the internet only ports 80 and 443 reach containers, because Docker-published ports bypass ufw, over IPv4 and IPv6 |
| Updates | unattended-upgrades daily, automatic reboot at 04:00 when a kernel update needs it |
| Memory | 4 GB swap file |
| Tools | git, gh, Node.js 24, uv, Claude Code (native installer, auto-updates), pi (`npm install -g @earendil-works/pi-coding-agent`, for participants on OpenRouter or another provider), jq, sqlite3, ripgrep, tmux, build-essential |
| Coolify | official installer, version pinned in `COOLIFY_VERSION` (the one tested in the last dry run; it updates itself afterwards) |
| Coolify admin | created by the installer (`ROOT_USER_*`) with a random password; the credentials are kept in `/var/lib/courseware/coolify-admin` (root only) and in `~dev/.config/coolify/env` (mode 600), and removed from Coolify's `.env` |
| Coolify API | switched on, sign-up switched off, one `root` token for the agent, all through `php artisan tinker` in the Coolify container; stored in `~dev/.config/coolify/env` with `COOLIFY_URL=http://localhost:8000` |
| Agent bootstrap | `~dev/work/AGENTS.md` (+ `CLAUDE.md`): tells the participant's agent to log in to GitHub, clone `vanderburgt/courseware` (public) and follow `INSTALL.md`. `courseware install` replaces it |
| Claude Code | `~dev/.claude/settings.json` pre-approves the read-only commands of the setup, so permission prompts are about changes |
| pi | installed, no key and no settings: the participant stores an OpenRouter key with `pi auth login openrouter --api-key` (setup page, step 6). pi asks nothing until `courseware install` has linked the permission extension and pi was restarted |
| Status | `server-status` (also at every login), log in `/var/log/courseware-setup.log`, rerun with `sudo courseware-setup` (every step is safe to repeat) |

Measured in the dry runs of 2026-12-02 (CX23, Coolify 4.7.8 and 4.7.10): `dev` can log in after 1 to 2 minutes, the setup is ready after 3 to 5 minutes; the Coolify install is the longest step.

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
2. `python3 scripts/dryrun.py up` creates a real CX23 with the file as user data and tests it. It needs the API token of a Hetzner project (`HCLOUD_TOKEN`, or the file `~/.config/courseware/hcloud-token`); everything it creates is labelled `managed-by=courseware-dryrun`, and `dryrun.py down` deletes only that. What it checks:

   | Stage | |
   |---|---|
   | `setup` | cloud-init finishes, the log ends with `== done`; seconds per step and until `dev` can log in |
   | `inside` | on the server (`scripts/dryrun/remote-checks.sh`): user, key-only SSH, ufw, the docker guard and its place in the FORWARD chain, updates, swap, tools, the bootstrap `AGENTS.md`, Coolify's containers, the token, the stored admin login, sign-up closed, API on |
   | `outside` | port 22 open; 8000, 6001 and 6002 closed, also with those ports opened in the Hetzner firewall (the rule on the server alone); password login refused |
   | `install` | this checkout copied to `~/courseware`, `courseware install`, a domain connected to Coolify as `INSTALL.md` does (on sslip.io), the `server-check` skill |
   | `app` | a small app built and deployed through `coolify-api`, fetched from outside over http |
   | `rerun` | `sudo courseware-setup` a second time ends ready and keeps the token |
   | `reboot` | after a reboot (as at 04:00 for a kernel update): `inside`, `outside` and the app again |

   `--coolify-version X` tests another Coolify version than the pinned one; `--authorize ~/.ssh/authorized_keys` also lets your own key log in.
3. By hand, on that server (`dryrun.py status` shows the address): the steps a person does, which the script cannot: Claude login, the GitHub code, and the first app over https on a real domain (setup page, steps 6 to 9).
4. `python3 scripts/dryrun.py down`.

After a clean run with a newer Coolify, set `COOLIFY_VERSION` in `cloud-init.yaml` to the version tested. The admin and token step uses Coolify internals (`artisan tinker`), so a new version needs a new dry run.

Recovering the Coolify admin password if it is ever lost: `sudo docker exec -it coolify php artisan root:reset-password`.

## Security model

- **Network.** The Hetzner Cloud Firewall lets in only 22, 80, 443 and ICMP. On the server, ufw does the same for host services, and `courseware-docker-guard` (a `DOCKER-USER` rule) lets the internet reach containers only on 80 and 443, because Docker-published ports bypass ufw. So Coolify's own ports (8000, 6001, 6002) are closed twice, even if a participant gets the Hetzner firewall wrong.
- **Coolify.** No public dashboard and no public API. The admin account is created by the setup with a random password, so the "first visitor becomes admin" race does not exist; sign-up is off. The agent uses the API on `http://localhost:8000` with a root token in `~/.config/coolify/env` (mode 600). That adds no privilege: `dev` already has sudo. The participant sees the admin login only in their own terminal (`coolify-api admin`), never in the chat.
- **Deployments.** Coolify pulls private repositories with a read-only deploy key per repository. GitHub cannot reach Coolify, so there are no webhooks; the agent deploys after each push.
- **SSH.** Port 22 is open to any source on purpose: participants work from the venue, home and the office, and cannot maintain an IP allowlist. What protects it is key-only login (no password to guess, so mass brute-forcing gets nowhere) and daily security updates for OpenSSH itself. The step up, for participants who want it later, is Tailscale: SSH only over their private tailnet, port 22 closed in the Hetzner firewall, and the Hetzner web console as the way back in. Keys only. Root keeps key login because Coolify manages its host over SSH as root (`PermitRootLogin prohibit-password`). Participants log in as `dev`. The participant's laptop key has no passphrase, a deliberate simplification: the key is as safe as their laptop login.
- **The agent.** `dev` has passwordless sudo so the agent does not get stuck on password prompts. Claude Code still asks before each command that changes something (read-only setup commands are pre-approved in `~/.claude/settings.json`), and the workspace AGENTS.md tells it to keep away from Coolify internals, firewall and SSH settings.
- **Updates.** Unattended security upgrades daily, automatic reboot at 04:00 when needed. Coolify updates itself.
