---
name: coolify
description: Put the participant's apps online with their own Coolify on this server - connect a private GitHub repository, give the app an address under their domain, deploy after each push, read build logs, add environment variables, persistent storage and a password, or open the Coolify dashboard for them. Use when the participant wants to publish, deploy or put online a project, check why a deployment failed, protect an app, or see Coolify.
---

# Coolify

Coolify runs on this server and turns a GitHub repository into a running app behind HTTPS at `https://<name>.<domain>`. You talk to it with `coolify-api` (on PATH; a thin wrapper around the Coolify API, `coolify-api help`).

How this server is set up, and why it matters for you:

- Coolify's dashboard and API are **not reachable from the internet**. The Hetzner firewall and a host rule (`courseware-docker-guard`) let only ports 80 and 443 through, to Traefik, which serves the apps. You reach the API at `http://localhost:8000`.
- The server setup created the admin account, switched sign-up off, switched the API on and stored a token for you in `~/.config/coolify/env`. The participant never needs to handle it. `coolify-api` reads that file; you never need to open it.
- Because GitHub cannot reach Coolify, there are **no webhooks**: after every push you start the deployment yourself.
- Private repositories are connected with a **read-only deploy key** per repository, not a GitHub App.

## Check the connection

```bash
coolify-api check        # prints the Coolify version
```

If it says no token is stored (a server set up some other way), see "Without a token" at the end.

## Facts you need once per session

```bash
coolify-api GET /servers  | jq -r '.[] | "\(.uuid)  \(.name)  \(.settings.wildcard_domain // "-")"'   # "localhost"
coolify-api GET /projects | jq -r '.[] | "\(.uuid)  \(.name)"'
```

The participant's domain is under "Mijn AI-setup" in `~/work/AGENTS.md`. The localhost server's wildcard domain should be `https://<domain>`; set it if it is missing:

```bash
coolify-api PATCH /servers/<server-uuid> '{"wildcard_domain":"https://<domain>"}'
coolify-api GET /servers/<server-uuid>/proxy | jq -r .status      # must be "running"
coolify-api POST /servers/<server-uuid>/proxy/restart              # when it is not
```

Create one project for their tools if none exists, after asking for a name:

```bash
coolify-api POST /projects '{"name":"tools","description":"Mijn onderzoekstools"}'
```

## Put a repository online

1. The project has a `Dockerfile` that serves the app on one port (preferred: you can test it here with `sudo docker build` and `sudo docker run --rm -p 127.0.0.1:8080:<port>`). A plain HTML site may use build pack `static` instead.
2. The code is committed and pushed to GitHub.
3. Connect the repository with a read-only deploy key, then create the app:

```bash
KEY=$(coolify-api deploy-key owner/name)     # key stored in Coolify, public half added to the repo on GitHub
coolify-api POST /applications/private-deploy-key "$(jq -n \
  --arg p "$PROJECT" --arg s "$SERVER" --arg k "$KEY" \
  --arg repo "git@github.com:owner/name.git" --arg d "https://name.example.nl" \
  '{project_uuid:$p, server_uuid:$s, environment_name:"production", private_key_uuid:$k,
    git_repository:$repo, git_branch:"main", build_pack:"dockerfile", ports_exposes:"8000",
    name:"name", domains:$d, instant_deploy:true}')"
```

   A GitHub deploy key works for one repository only, so each project gets its own. Keys that `gh` adds are tied to the participant's GitHub login: if they ever log `gh` out on GitHub's side, the keys disappear and deployments fail to fetch; run `deploy-key` again and update the app's `private_key_uuid`.

4. Follow the deployment and check the result:

```bash
coolify-api GET /deployments/applications/<app-uuid> | jq -r '.deployments[0] | "\(.deployment_uuid) \(.status)"'
coolify-api wait <deployment-uuid>
coolify-api deploy-log <deployment-uuid> 80   # when it failed: read, fix, commit, push, deploy again
curl -sI https://name.example.nl | head -1
```

The first HTTPS request can take a minute while Let's Encrypt issues the certificate. A certificate error after that usually means DNS: `getent hosts name.example.nl` must give this server's IP (the `*` record at the registrar).

## After every change

```bash
git push && coolify-api deploy <app-uuid>     # prints the deployment_uuid; then: coolify-api wait <deployment-uuid>
```

Tell the participant when the new version is online.

## Running apps

```bash
coolify-api GET /applications | jq -r '.[] | "\(.uuid)  \(.name)  \(.fqdn)  \(.status)"'
coolify-api GET "/applications/<uuid>/logs?lines=100"     # what the app printed while running
coolify-api POST /applications/<uuid>/restart
```

## Settings an app usually needs

- **Secrets and settings** as environment variables, never in Git:
  `coolify-api POST /applications/<uuid>/envs '{"key":"API_KEY","value":"...","is_preview":false}'`, then deploy again. If the participant has to supply a secret, let them type it in the dashboard (app > Environment Variables) rather than in the chat.
- **Data that must survive a deploy** (SQLite file, downloads, scraped data): the container's own disk is wiped on every deploy. Add persistent storage, mount path such as `/data`, and have the app write there:
  `coolify-api POST /applications/<uuid>/storages '{"type":"persistent","name":"data","mount_path":"/data"}'`
- **A password in front of the app** (the default for tools with research data):
  ```bash
  coolify-api PATCH /applications/<uuid> "$(jq -n --arg u "$USER" --arg p "$PASS" \
    '{is_http_basic_auth_enabled:true, http_basic_auth_username:$u, http_basic_auth_password:$p}')"
  coolify-api POST /applications/<uuid>/restart
  ```
  Ask the participant for a username and let them choose the password; they need to remember it.

## The dashboard, when the participant wants to see it

Do not run `coolify-api admin` yourself: it prints the admin password, which would then pass through the chat. Tell the participant:

1. open a second terminal on the laptop and log in with a tunnel: `ssh -L 8000:localhost:8000 dev@<ip>`;
2. type `coolify-api admin` there: it shows the login;
3. open `http://localhost:8000` in the browser and log in. The tunnel stays open as long as that terminal is logged in.

## Boundaries

- Ask before deleting an app, project, storage or database, and before making an app public without a password.
- Never give Coolify itself a public domain (Settings > Domain) and never open ports 8000, 6001 or 6002: the dashboard stays off the internet.
- Never touch Coolify's own containers, `/data/coolify` or the proxy configuration.
- No `docker run` for things that should stay online: everything long-running goes through Coolify, so it survives reboots and shows up in the dashboard.

## Without a token

On a server not set up by the course cloud-init: open the dashboard through the tunnel, enable Settings > Advanced > API Access, create a token under Keys & Tokens > API Tokens (permission `root`), and have the participant store it themselves in a terminal with `coolify-api login` (address `http://localhost:8000`). Never ask for a token in the chat.
