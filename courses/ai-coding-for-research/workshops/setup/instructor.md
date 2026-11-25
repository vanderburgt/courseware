# Setup workshop: instructor notes

Not published on the site (only `site/` is). Note that it is still readable to anyone who can read this repository.

The participant page is `site/index.html`. Participants do the [prep](../prep/) at home first: accounts at Hetzner, TransIP, GitHub and Claude Pro.

## A week before

- [ ] **Dry run on a fresh Hetzner project** with the current `server/cloud-init.yaml`, following the participant page word for word, through step 10. Note the cloud-init duration (`/var/log/courseware-setup.log`), the Coolify version and anything in the Coolify or Hetzner UI that moved. Update the page where labels changed.
- [ ] CX33 orderable in Nuremberg and Falkenstein? Hetzner's cost-optimised types sell out now and then. Pick the fallback type to name on the day.
- [ ] Repository public (participants clone it without being collaborators): `gh repo edit vanderburgt/courseware --visibility public --accept-visibility-change-consequences`. Keeping it private means inviting every participant's GitHub account and logging in to GitHub before the clone in step 7.
- [ ] Course site deployed and the link sent with the practical information.
- [ ] Mail participants: bring a laptop with a working terminal (Mac Terminal, Windows PowerShell; type `ssh` and see a usage message), Hetzner verification done, domain registered, Claude Pro active.
- [ ] Ask who has not finished Hetzner verification or the domain. They follow the fallbacks below.

## On the day

Timing for three hours with a break:

| Time | Step | Notes |
|---|---|---|
| 0:00 | Overview, step 1 | Windows: `ssh-keygen` missing means the OpenSSH client feature is off (Settings › Apps › Optional features). |
| 0:15 | Steps 2–3 | Check every firewall has 80 and 443 before servers are created. Watch for the Coolify *app* chosen instead of Ubuntu 24.04: it works with this cloud-init too, but logging in as root later triggers Hetzner's own Coolify setup. |
| 0:35 | Step 4 | DNS while cloud-init runs. TransIP parking records (A and AAAA for `@`, `*`, `www`) must go. |
| 0:45 | Steps 5–6 | `server-status` must say ready before `claude`. |
| 1:00 | Step 7 | The agent drives the GitHub device login; codes expire after 15 minutes. |
| 1:15 | Break | Lets DNS settle before Coolify. |
| 1:30 | Step 8 | The longest step. Walk through 8c–8e together on the projector. |
| 2:10 | Step 9 | First app online. |
| 2:40 | Step 10 | server-check, port-8000 test, costs, next session. |

Per participant, keep track of: IP, domain, step reached, problems. A quick sheet with a column per step works.

### What tends to go wrong

- **Permission denied (publickey)** right after creation: user `dev` is created by cloud-init a minute or two after boot. If it persists, the SSH key was not selected at creation: delete the server and create it again with the key selected (new IP, so redo the DNS records).
- **Setup failed**: `less /var/log/courseware-setup.log`, fix the cause (usually a download hiccup), `sudo courseware-setup` reruns all steps.
- **Shared venue IP**: all participants come from one IP. Nothing in the setup bans IPs (no fail2ban on purpose), so a participant with typos cannot lock out the room.
- **Let's Encrypt fails**: DNS not propagated, or an AAAA record still points elsewhere. `dig +short coolify.<domain> A` and `AAAA` on the server.
- **Coolify UI labels** move between versions (Settings › General vs Configuration, where API Access lives). Fix the page after the dry run.
- **Claude Pro limits**: heavy use during the day can hit the five-hour usage window. Have participants keep prompts focused; step 9 is light.

### Fallbacks

- **No domain yet**: skip 8c–8d. Coolify gives apps an address on `sslip.io` (`http://<random>.<ip>.sslip.io`). The dashboard stays reachable through the tunnel. Add the domain later: DNS, then 8c–8d.
- **Hetzner verification pending**: pair with another participant for the day, or give them a server in an instructor project for the day. Later they create their own server with the same cloud-init; their code is on GitHub, so nothing has to be moved but the Coolify apps, which the agent recreates.
- **Laptop without a terminal that works** (locked-down work laptop): Hetzner's web console (server › Console) gives a terminal in the browser; copy-paste is limited, so pair them up.

## Security model, for questions in the room

- Hetzner Cloud Firewall in front: only 22, 80, 443 and ICMP reach the server. This is the real gate, because Docker publishes container ports past ufw.
- ufw on the server as a second layer for host services.
- SSH: keys only. Root keeps key login because Coolify manages its own host over SSH as root (`PermitRootLogin prohibit-password`). Participants log in as `dev`.
- `dev` has passwordless sudo, so the agent can install packages without getting stuck on a password prompt. The agent still asks permission for each command, and the workspace AGENTS.md tells it to give a reason for sudo and to keep away from Coolify, firewall and SSH settings.
- The Coolify dashboard (8000, 6001, 6002) is never open to the internet: the admin account is registered through an SSH tunnel, then the dashboard moves to `https://coolify.<domain>` behind Traefik. This avoids the known risk that the first visitor of a fresh Coolify claims the admin account.
- Unattended security upgrades daily, automatic reboot at 04:00 when needed.
- Tokens never go through the chat: `coolify-api login` reads the token in the terminal and stores it with mode 600.

## After the course

- Participants keep everything; the monthly cost is theirs (server, backups, domain, Claude). Tell them how to delete the server.
- Ask for the per-step problems to improve the page.
