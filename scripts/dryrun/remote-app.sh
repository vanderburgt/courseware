#!/usr/bin/env bash
# Runs on the dry-run server as dev (scripts/dryrun.py, stage "app"): build and deploy a
# small app with Coolify, as step 8 of the setup page does, but from a Dockerfile in the
# request instead of a GitHub repository (no GitHub login on a test server).
# APP_HOST comes from the caller. Prints lines "ok|warn|FAIL<TAB>name<TAB>detail".
set -u
r() { printf '%s\t%s\t%s\n' "$1" "$2" "${3:-}"; }
export PATH="$HOME/.local/bin:$PATH"

SERVER=$(coolify-api GET /servers | jq -r '.[] | select(.name == "localhost") | .uuid')
PROJECT=$(coolify-api GET /projects | jq -r '.[] | select(.name == "dryrun") | .uuid' | head -1)
if [ -z "$PROJECT" ]; then
  PROJECT=$(coolify-api POST /projects '{"name":"dryrun","description":"courseware dry run"}' | jq -r .uuid)
fi
[ -n "$PROJECT" ] && [ "$PROJECT" != null ] && r ok project "$PROJECT" || { r FAIL project "could not create a project"; exit 0; }

APP=$(coolify-api GET /applications | jq -r '.[] | select(.name == "hallo-dryrun") | .uuid' | head -1)
if [ -z "$APP" ]; then
  dockerfile=$(printf 'FROM nginx:alpine\nRUN echo courseware-dryrun-ok > /usr/share/nginx/html/index.html\n' | base64 -w0)
  out=$(coolify-api POST /applications/dockerfile "$(jq -n --arg p "$PROJECT" --arg s "$SERVER" --arg d "http://$APP_HOST" --arg f "$dockerfile" \
    '{project_uuid:$p, server_uuid:$s, environment_name:"production", dockerfile:$f, ports_exposes:"80",
      name:"hallo-dryrun", domains:$d, instant_deploy:true}')" 2>&1)
  APP=$(jq -r '.uuid // empty' <<<"$out" 2>/dev/null)
  [ -n "$APP" ] && r ok app-created "$APP at http://$APP_HOST" || { r FAIL app-created "${out:0:300}"; exit 0; }
else
  out=$(coolify-api deploy "$APP" 2>&1) && r ok app-redeploy "$APP" || r FAIL app-redeploy "${out:0:200}"
fi

DEPLOY=""
for _ in $(seq 1 20); do
  DEPLOY=$(coolify-api GET "/deployments/applications/$APP" 2>/dev/null | jq -r '.deployments[0].deployment_uuid // empty')
  [ -n "$DEPLOY" ] && break
  sleep 3
done
[ -n "$DEPLOY" ] && r ok deployment-listed "GET /deployments/applications/<uuid> gives $DEPLOY (the coolify skill uses it)" || { r FAIL deployment-listed "no deployment found for the app"; exit 0; }
start=$(date +%s)
if status=$(coolify-api wait "$DEPLOY" 2>&1); then r ok deployed "finished in $(( $(date +%s) - start ))s"
else r FAIL deployed "$status; log: $(coolify-api deploy-log "$DEPLOY" 15 2>&1 | tail -5 | tr '\n' '|')"; fi
log=$(coolify-api deploy-log "$DEPLOY" 5 2>&1)
[ -n "$log" ] && r ok deploy-log "readable ($(wc -l <<<"$log") lines asked)" || r FAIL deploy-log "empty"
# From the server itself, through Traefik
for _ in $(seq 1 12); do
  body=$(curl -s -m 5 -H "Host: $APP_HOST" http://127.0.0.1/)
  [ "$body" = courseware-dryrun-ok ] && break
  sleep 5
done
[ "$body" = courseware-dryrun-ok ] && r ok app-via-proxy "Traefik serves the app" || r FAIL app-via-proxy "Traefik gave: ${body:0:80}"
# The app's own port must not be published on the host.
sudo docker ps --format '{{.Names}} {{.Ports}}' | grep -v '^coolify' | grep -q '0.0.0.0' && r warn app-ports "an app container publishes a port on the host" || r ok app-ports "no app port published on the host"
