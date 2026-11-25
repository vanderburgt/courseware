# Server setup

`cloud-init.yaml` turns a fresh **Ubuntu 24.04** server at Hetzner Cloud into a participant's workplace. Participants paste it into the *Cloud config* field when they create the server (setup workshop, step 3). The setup tutorial shows the same file through `data-include`, so this is the only copy.

## What it does

| Area | Setting |
|---|---|
| User | `dev` with passwordless sudo; the SSH keys chosen at Hetzner are copied from root |
| SSH | keys only (`PasswordAuthentication no`); root keeps key login because Coolify manages the host as root over SSH |
| Firewall | ufw: deny incoming except 22, 80, 443. The Hetzner Cloud Firewall in front is the real gate: Docker-published ports bypass ufw |
| Updates | unattended-upgrades daily, automatic reboot at 04:00 when a kernel update needs it |
| Memory | 2 GB swap file |
| Tools | git, gh (GitHub CLI), Node.js 24, uv, Claude Code (native installer, auto-updates), jq, sqlite3, ripgrep, tmux, build-essential |
| Coolify | official installer (`cdn.coollabs.io/coolify/install.sh`), dashboard on port 8000, which the Hetzner firewall keeps closed |
| Status | `server-status` (also at every login), log in `/var/log/courseware-setup.log`, rerun with `sudo courseware-setup` |

Expected run time: about 10 minutes after boot (measure it in the dry run).

## Why plain Ubuntu and not Hetzner's Coolify app

Hetzner's *Coolify* app ([hetznercloud/apps](https://github.com/hetznercloud/apps/tree/main/apps/hetzner/coolify)) is Ubuntu 24.04 with Docker preinstalled; Coolify itself is installed by a script hooked into root's `.bashrc`, which runs on the first interactive root login. Participants log in as `dev`, so that hook would never run, and its script is not in the public repository. Installing Coolify from this cloud-init with the official installer gives the same result in a known order: hardening first, then the tools, then Coolify.

The cloud-init also works on the Coolify app image (same base, Docker already there). Do not log in as root on such a server: that runs Hetzner's Coolify setup on top.

## The Hetzner firewall

Create it before the server and attach it at creation:

| Direction | Protocol | Port | Source |
|---|---|---|---|
| Inbound | TCP | 22 | any |
| Inbound | ICMP | | any |
| Inbound | TCP | 80 | any |
| Inbound | TCP | 443 | any |

Ports 8000, 6001 and 6002 (Coolify dashboard, realtime, terminal) stay closed. The first account registered on a fresh Coolify becomes its admin, so the dashboard must not be reachable before the participant has registered. They do that through an SSH tunnel, then move the dashboard behind the proxy at `https://coolify.<domain>`.

## Testing a change

1. `cloud-init schema -c server/cloud-init.yaml` (also part of `scripts/check.py`). Hetzner accepts up to 32 KiB of user data.
2. Create a CX33 in a test project with the file as user data, for example with the [hcloud CLI](https://github.com/hetznercloud/cli):
   ```bash
   hcloud server create --name cw-test --type cx33 --image ubuntu-24.04 --location nbg1 \
     --ssh-key laptop --firewall werkplek --user-data-from-file server/cloud-init.yaml
   ```
3. `ssh dev@<ip>`, wait for `server-status`, then follow the setup page to the end and run `~/courseware/skills/server-check/scripts/check.sh`.
4. From outside: `curl -m 5 http://<ip>:8000` must time out.
5. `hcloud server delete cw-test`.
