---
name: server-check
description: Check the participant's course server - setup finished, firewall, SSH, automatic updates, memory and disk, tools, GitHub and Coolify - and explain the result in plain language. Use after the setup, when something on the server seems broken, or when the participant asks whether their server is safe or set up correctly.
---

# Server check

Run the read-only check and explain the outcome:

```bash
~/courseware/skills/server-check/scripts/check.sh
```

Each line is `OK`, `WARN` or `FAIL` with a short detail. Tell the participant in their language, without jargon, what is fine and what needs attention. They are not technical: "alles in orde" covers all OK lines; spend a sentence on each WARN and FAIL, and fix what the table below allows before bothering them.

## What to do with a WARN or FAIL

| Line | Meaning | What to do |
|---|---|---|
| setup still running | cloud-init is busy (about 10 minutes after boot) | wait; `server-status` shows the step |
| setup failed | a step of the cloud-init broke | show the last 30 lines of `/var/log/courseware-setup.log`, explain, ask the participant before `sudo courseware-setup` (it reruns all steps; safe) |
| ufw not active / extra ports | host firewall off or opened | do not change it yourself; explain and ask. The Hetzner firewall still protects the server |
| ssh-passwords / ssh-root | SSH accepts passwords | ask, then restore `/etc/ssh/sshd_config.d/01-courseware.conf` from `~/courseware/server/cloud-init.yaml`, `sudo sshd -t`, `sudo systemctl restart ssh` |
| updates | automatic security updates off | `sudo systemctl enable --now unattended-upgrades` after asking |
| memory | less than 4 GB | the course needs a CX23 (4 GB) or larger; a bigger type can be chosen at Hetzner (Rescale) |
| tool not installed | a tool from the setup is missing | rerun the setup (above) or install just that tool after asking |
| github / git-identity | not logged in | skill `github-login` |
| coolify / coolify-local | Coolify is down | `sudo docker ps -a --filter name=coolify` and the logs of the failing container; ask before restarting anything |
| coolify-token | the API does not accept the stored token | skill `coolify`, section "Without a token" |
| proxy | Traefik is not running, so no app is reachable | skill `coolify`: `POST /servers/<uuid>/proxy/restart` |
| docker-guard | Coolify's ports are not blocked on the server | `sudo systemctl restart courseware-docker-guard`, then check again. The Hetzner firewall still protects the server meanwhile |
| coolify-signup open | anyone reaching the dashboard can make an account | the dashboard is not public, so no emergency; tell the instructor (setup step "Coolify-sleutel" did not finish) |
| domain / dns | domain unknown, or DNS does not point here yet | ask for the domain and fill in "Mijn werkplek"; for DNS, the participant checks the two A records (`@`, `*`) at their registrar. New records can take half an hour |

## The one thing the script cannot see

The Hetzner Cloud firewall sits outside the server. Ask the participant to open `http://<server-ip>:8000` on their laptop: it must not load. Two things keep it closed: the Hetzner firewall and the `docker-guard` rule on the server (Docker publishes container ports past ufw, so ufw alone would not). If it loads anyway, both are missing: tell the instructor.
