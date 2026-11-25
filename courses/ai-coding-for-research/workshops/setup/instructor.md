# Setup workshop: instructor notes

Not published on the site (only `site/` is). Anyone who can read this repository can read it.

The participant page is `site/index.html`. Participants do the [prep](../prep/) at home first: accounts at Hetzner, TransIP, GitHub and Claude Pro, their GitHub username mailed to you, the terminal tested.

## Design: participants do as little technical work as possible

Participants have no technical background. They do six hands-on steps (SSH key, Hetzner, server, DNS, login, Claude login); after that the agent does the work and they approve, type one GitHub code and answer one question (their domain).

- The cloud-init installs everything, creates the Coolify admin account (random password), switches Coolify's sign-up off and its API on, and stores an API token for the agent. No participant ever sees the Coolify registration page.
- The cloud-init also leaves a placeholder `~/work/AGENTS.md` that tells the agent how to set up the workspace. The participant types one sentence ("Richt mijn werkplek in voor de cursus AI coding for research."); the agent logs in to GitHub (device code), accepts the repository invitation, clones this repository, runs `INSTALL.md` (course install, git identity, domain into Coolify, server check) and asks for a restart.
- Coolify's dashboard is never on the internet. Participants don't need it; `site/index.html` has an optional "Coolify zelf bekijken" section (SSH tunnel plus `coolify-api admin` for the login).

## A week before

- [ ] **Invite participants** to `vanderburgt/courseware` with the GitHub usernames they mailed. Invitations **expire after seven days**, so invite within the week before the workshop. Pending invitations are accepted by the agent on the day; expired ones need a new invitation (`gh api repos/vanderburgt/courseware/invitations` lists them).
- [ ] **Collaborators on a personal repository always get write access.** A participant's agent could push to the course repository by mistake (the workspace AGENTS.md forbids it). Safer: move the repository to a free GitHub organization and add participants as outside collaborators with the **Read** role. The repository name in `server/cloud-init.yaml` (bootstrap) and `INSTALL.md` then changes with it.
- [ ] **Dry run on a fresh Hetzner project**, following `site/index.html` word for word, through step 9. Check:
  - the cloud-init duration (`/var/log/courseware-setup.log`) and that it ends with `== done`;
  - `coolify-api check` works for `dev`, and `server-check` shows `coolify-signup closed` and `docker-guard` OK;
  - from your laptop, `curl -m 5 http://<ip>:8000` times out, also with port 8000 temporarily opened in the Hetzner firewall (that tests the host rule on its own);
  - the first app comes up on `https://hallo.<domain>`.
- [ ] After the dry run, set `COOLIFY_VERSION` in `server/cloud-init.yaml` to the version you tested. The admin and token step uses Coolify internals (`artisan tinker`), so a new Coolify version needs a new dry run.
- [ ] CX23 orderable in Nuremberg and Falkenstein? Hetzner's cost-optimised types sell out now and then. Decide the fallback (another location, or a type with at least 4 GB).
- [ ] Course site deployed and the link sent with the practical information.
- [ ] Ask who has not finished Hetzner verification, the domain, the invitation or the terminal test. They get the fallbacks below.

## On the day

| Time | Step | Watch for |
|---|---|---|
| 0:00 | Overview, step 1 | Windows: `ssh-keygen` missing means the OpenSSH client is off (Settings › Apps › Optional features). Existing key: answer `n` to overwrite. |
| 0:15 | Steps 2–3 | Firewall with 80 and 443, source Any for every rule (not restricted to the venue's IP), attached at creation; image Ubuntu 24.04 (not the Coolify app); type CX23; SSH key ticked. |
| 0:35 | Step 4 | DNS while the server installs. TransIP parking records (A and AAAA for `@`, `*`, `www`) must go. |
| 0:45 | Steps 5–6 | `server-status` must say ready before `claude`. |
| 1:00 | Step 7 | The agent drives GitHub login, clone, install, Coolify. Codes expire after 15 minutes. |
| 1:15 | Break | Lets DNS settle before the first app. |
| 1:30 | Step 8 | First app online. |
| 1:50 | Step 9 | server-check, the port-8000 test, costs, next session. |

That leaves about an hour of slack in a three-hour slot, which a group of first-timers will use.

Per participant, track: IP, domain, step reached, problems. A sheet with a column per step works.

### What tends to go wrong

- **Permission denied (publickey)** right after creation: user `dev` appears a minute or two after boot. If it persists, the SSH key was not ticked at creation: delete the server and create it again with the key (new IP, so redo the DNS records).
- **Setup failed**: `less /var/log/courseware-setup.log` on the server, fix the cause (usually a download hiccup), then `sudo courseware-setup` reruns every step safely.
- **The agent cannot clone the course**: no access. The agent prints the participant's GitHub username; invite it (`gh api -X PUT repos/vanderburgt/courseware/collaborators/<username> -f permission=pull`); the agent accepts the invitation itself on the next try.
- **Let's Encrypt fails**: DNS not there yet, or an AAAA record still points to TransIP. `getent ahostsv4 test.<domain>` on the server.
- **Shared venue IP**: all participants come from one IP. Nothing in the setup bans IPs (no fail2ban, on purpose), so typos cannot lock out the room.
- **Claude Pro limits**: heavy use can hit the five-hour usage window. Steps 7 and 8 are light.
- **4 GB is enough, not roomy**: Claude Code, Coolify and a Docker build together can push the CX23 into its 4 GB of swap. Slow, not broken. Rescale to a bigger type at Hetzner if a participant's later projects need it.

### Fallbacks

- **No domain yet**: the agent leaves the wildcard domain empty; Coolify then gives apps an address on `sslip.io` (`http://<random>.<ip>.sslip.io`). Add the domain later: DNS records, then ask the agent to connect it.
- **Hetzner verification pending**: pair with another participant for the day, or give them a server in an instructor project for the day. Later they create their own server with the same cloud-init; their code is on GitHub, and the agent recreates the Coolify apps.
- **Laptop without a working terminal** (locked-down work laptop): Hetzner's web console (server › Console) gives a terminal in the browser; copy-paste is limited, so pair them up.
- **Coolify token step failed** (`server-check` warns about `coolify-token` or `coolify-signup`): open the dashboard through the tunnel with the login from `coolify-api admin`, switch off registration (Settings), enable API Access, create a `root` token, and store it with `coolify-api login` in the participant's terminal.

## Security model, for questions in the room

- **Network.** The Hetzner Cloud Firewall lets in only 22, 80, 443 and ICMP. On the server, ufw does the same for host services, and `courseware-docker-guard` (a `DOCKER-USER` rule) lets the internet reach containers only on 80 and 443, because Docker-published ports bypass ufw. So Coolify's own ports (8000, 6001, 6002) are closed twice, even if a participant gets the Hetzner firewall wrong.
- **Coolify.** No public dashboard and no public API. The admin account is created by the setup with a random password, so the "first visitor becomes admin" race does not exist; sign-up is off. The agent uses the API on `http://localhost:8000` with a root token in `~/.config/coolify/env` (mode 600). That adds no privilege: `dev` already has sudo. The participant sees the admin login only in their own terminal (`coolify-api admin`), never in the chat.
- **Deployments.** Coolify pulls private repositories with a read-only deploy key per repository. GitHub cannot reach Coolify, so there are no webhooks; the agent deploys after each push.
- **SSH.** Port 22 is open to any source on purpose: participants work from the venue, home and the office, and cannot maintain an IP allowlist. What protects it is key-only login (no password to guess, so mass brute-forcing gets nowhere) and daily security updates for OpenSSH itself. The step up, for participants who want it later, is Tailscale: SSH only over their private tailnet, port 22 closed in the Hetzner firewall, and the Hetzner web console as the way back in. Keys only. Root keeps key login because Coolify manages its host over SSH as root (`PermitRootLogin prohibit-password`). Participants log in as `dev`. The participant's laptop key has no passphrase, a deliberate simplification: the key is as safe as their laptop login.
- **The agent.** `dev` has passwordless sudo so the agent does not get stuck on password prompts. Claude Code still asks before each command that changes something (read-only setup commands are pre-approved in `~/.claude/settings.json`), and the workspace AGENTS.md tells it to keep away from Coolify internals, firewall and SSH settings.
- **Updates.** Unattended security upgrades daily, automatic reboot at 04:00 when needed. Coolify updates itself.

## After the course

- Participants keep everything; the monthly cost is theirs (server, backups, domain, Claude). Tell them how to delete the server.
- Remove participants from the repository, or let the access run as long as the course material is useful to them.
- Collect the per-step problems to improve the page.
