---
name: coolify
description: Put the participant's apps online with their own Coolify on this server - create an app from a GitHub repository, give it an address under their domain, deploy, read build logs, add environment variables, persistent storage and a password. Use when the participant wants to publish, deploy or put online a project, check why a deployment failed, or protect an app.
---

# Coolify

Coolify runs on this server and turns a GitHub repository into a running app behind HTTPS. You talk to it with `coolify-api` (on PATH; a thin curl wrapper around the Coolify API, `coolify-api help`).

## Before the first use

```bash
coolify-api check
```

- Prints a version: ready.
- "no token stored": the participant has to create a token and store it. Never ask for the token in the chat. Tell them:
  1. In Coolify (their `https://coolify.<domain>`): Settings > Advanced (or Configuration) > enable API Access, if it is off.
  2. Keys & Tokens > API tokens > name `agent`, permissions `read`, `write`, `deploy` and `read:sensitive` (needed for logs) > Create, and copy the token.
  3. In a terminal on the server (a second `ssh dev@<ip>` window): `coolify-api login`, then paste the address and the token.

## Facts you need once per session

```bash
coolify-api GET /servers  | jq -r '.[] | "\(.uuid)  \(.name)  \(.ip)"'     # the server is "localhost"
coolify-api GET /projects | jq -r '.[] | "\(.uuid)  \(.name)"'
coolify-api GET /github-apps | jq -r '.[] | "\(.uuid)  \(.name)"'         # empty: no GitHub App connected yet
```

Read the participant's domain from "Mijn werkplek" in `~/work/AGENTS.md`. Create one project for their tools if none exists, after asking for a name:

```bash
coolify-api POST /projects '{"name":"tools","description":"Mijn onderzoekstools"}'
```

## Put a repository online

1. The project has a `Dockerfile` that serves the app on one port (prefer this: you can test it on the server with `sudo docker build` and `sudo docker run --rm -p 127.0.0.1:8080:<port>`). A plain HTML site can use build pack `static` without a Dockerfile.
2. The code is pushed to GitHub (`git push`).
3. Create the app. Private repository, through the GitHub App connected in Coolify:

```bash
coolify-api POST /applications/private-github-app "$(jq -n \
  --arg p "$PROJECT" --arg s "$SERVER" --arg g "$GITHUB_APP" \
  --arg repo "owner/name" --arg d "https://name.example.nl" \
  '{project_uuid:$p, server_uuid:$s, environment_name:"production", github_app_uuid:$g,
    git_repository:$repo, git_branch:"main", build_pack:"dockerfile", ports_exposes:"8000",
    name:"name", domains:$d, instant_deploy:true}')"
```

   A public repository needs no GitHub App: `POST /applications/public` with `git_repository` as the full `https://github.com/owner/name` URL and the same other fields. With a GitHub App, Coolify also redeploys on every push to `main`.

4. Follow the deployment and check the result:

```bash
coolify-api deploy <app-uuid>                 # prints deployment_uuid (instant_deploy already started one)
coolify-api GET /deployments/applications/<app-uuid> | jq -r '.deployments[0] | "\(.deployment_uuid) \(.status)"'
coolify-api wait <deployment-uuid>
coolify-api deploy-log <deployment-uuid> 80   # when it failed: read, fix, commit, push, deploy again
curl -sI https://name.example.nl | head -1
```

The first HTTPS request can take a minute while Let's Encrypt issues the certificate. A certificate error after that usually means DNS: `getent hosts name.example.nl` must give this server's IP (the wildcard `*` record at the registrar).

## Running apps

```bash
coolify-api GET /applications | jq -r '.[] | "\(.uuid)  \(.name)  \(.fqdn)  \(.status)"'
coolify-api GET "/applications/<uuid>/logs?lines=100"     # runtime logs (needs read:sensitive)
coolify-api POST /applications/<uuid>/restart
```

## Settings an app usually needs

- **Secrets and settings** as environment variables, never in Git:
  `coolify-api POST /applications/<uuid>/envs '{"key":"API_KEY","value":"...","is_preview":false}'`, then redeploy. Let the participant enter secret values in the Coolify UI (app > Environment Variables) rather than through you.
- **Data that must survive a redeploy** (SQLite file, downloads, scraped data): the container's own disk is wiped on every deploy. Add a persistent storage in the UI (app > Persistent Storage > Add, mount path such as `/data`) or with `coolify-api POST /applications/<uuid>/storages '{"type":"persistent","name":"data","mount_path":"/data"}'`, and have the app write there.
- **A password in front of the app** (default for tools with research data):
  ```bash
  coolify-api PATCH /applications/<uuid> "$(jq -n --arg u "$USER" --arg p "$PASS" \
    '{is_http_basic_auth_enabled:true, http_basic_auth_username:$u, http_basic_auth_password:$p}')"
  coolify-api POST /applications/<uuid>/restart
  ```
  Let the participant choose the password and type it into Coolify's UI themselves (app > Configuration > HTTP Basic Authentication) if they prefer to keep it out of the chat.

## Boundaries

- Ask before deleting an app, project, storage or database, and before making an app public without a password.
- Never touch Coolify's own containers, `/data/coolify` or the proxy configuration.
- No `docker run` for things that should stay online: everything long-running goes through Coolify, so it survives reboots and shows up in the dashboard.
- Coolify 4.7+ also has an MCP server (`/mcp`, enabled with a root token). This skill uses the plain API so it works in every agent.
