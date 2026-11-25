---
name: server-check
description: Check the participant's course server - setup finished, firewall, SSH, automatic updates, memory and disk, tools, GitHub and Coolify - and explain the result in plain language. Use after the setup, when something on the server seems broken, or when the participant asks whether their server is safe or set up correctly.
---

# Server check

Run the read-only check and explain the outcome:

```bash
~/courseware/skills/server-check/scripts/check.sh
```

Each line is `OK`, `WARN` or `FAIL` with a short detail. Tell the participant in their language, without jargon, what is fine and what needs attention. Group the OK lines in one sentence; spend the words on WARN and FAIL.

## What to do with a WARN or FAIL

| Line | Meaning | What to do |
|---|---|---|
| setup still running | cloud-init is busy (about 10 minutes after boot) | wait; `server-status` shows the step |
| setup failed | a step of the cloud-init broke | show the last 30 lines of `/var/log/courseware-setup.log`, explain, ask the participant before `sudo courseware-setup` (it reruns all steps; safe) |
| ufw not active / extra ports | host firewall off or opened | do not change it yourself; explain and ask. The Hetzner firewall still protects the server |
| ssh-passwords / ssh-root | SSH accepts passwords | ask, then restore `/etc/ssh/sshd_config.d/01-courseware.conf` from `~/courseware/server/cloud-init.yaml`, `sudo sshd -t`, `sudo systemctl restart ssh` |
| updates | automatic security updates off | `sudo systemctl enable --now unattended-upgrades` after asking |
| memory | less than ~4 GB | fine for following the course; builds may be slow. A bigger server type can be chosen at Hetzner (Rescale) |
| tool not installed | a tool from the setup is missing | rerun the setup (above) or install just that tool after asking |
| github / git-identity | not logged in | skill `github-login` |
| coolify-token | no API token stored | the participant runs `coolify-api login` in a terminal on the server; never ask for the token in chat |
| coolify / coolify-api | Coolify is down | `sudo docker ps -a --filter name=coolify` and the logs of the failing container; ask before restarting anything. Reinstall: `curl -fsSL https://cdn.coollabs.io/coolify/install.sh \| sudo bash` |
| proxy | Traefik is not running, so no app is reachable | Coolify: Servers > localhost > Proxy > Start |

## The one thing the script cannot see

The Hetzner Cloud firewall sits outside the server. Ask the participant to open `http://<server-ip>:8000` on their laptop: it must not load. If it loads, the firewall is not attached to the server or port 8000 is open in it. Then anyone could reach the Coolify login. Have them fix it in the Hetzner console (Firewalls > the firewall > Rules: only 22, 80, 443 and ICMP inbound; Resources: this server).

Docker publishes container ports past ufw, so ufw alone does not protect Coolify's ports. The Hetzner firewall does.
