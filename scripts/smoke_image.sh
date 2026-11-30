#!/usr/bin/env bash
# Start the built site image the way Coolify runs it (SITE_KEY, DOCENT_KEY, a volume at /data)
# and check the key, the feedback service, that it runs as nginx and that feedback survives a
# new container. Used by CI (.github/workflows/check.yml); needs docker, curl and python3.
#   docker build -t courseware-site . && scripts/smoke_image.sh courseware-site
set -euo pipefail
image=${1:?usage: smoke_image.sh <image>}
name=courseware-smoke-$$
vol=courseware-smoke-$$
port=${PORT:-18080}
key=smoke-sleutel
docent=smoke-docent-sleutel
base=http://127.0.0.1:$port

cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$vol" >/dev/null 2>&1 || true; }
trap cleanup EXIT
fail() { echo "FAIL: $*"; docker logs "$name" 2>&1 | tail -30; exit 1; }
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
start() {
  docker run -d --name "$name" -p "127.0.0.1:$port:80" -e SITE_KEY=$key -e DOCENT_KEY=$docent -v "$vol:/data" "$image" >/dev/null
  for _ in $(seq 50); do
    [ "$(code -b toegang=$key $base/feedback/api/health)" = 200 ] && return 0
    sleep 0.2
  done
  fail "the container did not come up"
}

start
[ "$(code $base/ai-coding-voor-onderzoek/prep/)" = 401 ] || fail "a page without the key"
[ "$(code -b toegang=$key $base/ai-coding-voor-onderzoek/prep/)" = 200 ] || fail "a page with the key"
# Read the whole page first: grep -q stops at the match, and with pipefail curl's broken pipe would fail the test.
page=$(curl -s -b toegang=$key $base/ai-coding-voor-onderzoek/prep/)
grep -q '/feedback/static/feedback.js' <<<"$page" || fail "no feedback script on the page"
[ "$(code -b toegang=$key $base/feedback/static/feedback.js)" = 200 ] || fail "the feedback script"
[ "$(code $base/feedback/api/health)" = 401 ] || fail "the feedback service without the key"

id=$(python3 -c 'import uuid; print(uuid.uuid4())')
browser=$(python3 -c 'import uuid; print(uuid.uuid4())')
body="{\"id\":\"$id\",\"browser\":\"$browser\",\"page\":\"/ai-coding-voor-onderzoek/prep/\",\"kind\":\"section\",\"anchor\":\"h1\",\"choice\":\"goed\"}"
[ "$(code -b toegang=$key -H 'Content-Type: application/json' -d "$body" $base/feedback/api/items)" = 201 ] || fail "sending feedback"
docker exec "$name" ps -o user,args | grep 'server.py' | grep -v grep | grep -q '^nginx' || fail "the feedback service does not run as nginx"

# A new container on the same volume, as after a redeploy: the feedback is still there.
docker rm -f "$name" >/dev/null
start
cookie=$(curl -s -D - -o /dev/null -b toegang=$key -H 'Content-Type: application/json' -d "{\"key\":\"$docent\"}" \
  $base/feedback/api/login | tr -d '\r' | sed -n 's/^[Ss]et-[Cc]ookie: \(docent=[^;]*\).*/\1/p')
[ -n "$cookie" ] || fail "instructor login"
curl -s -b "toegang=$key; $cookie" $base/feedback/api/items | python3 -c "
import json, sys
d = json.load(sys.stdin)
assert [i['id'] for i in d['items']] == ['$id'], d
assert d['persistent'] is True, 'the volume at /data is not seen as persistent'
" || fail "feedback after a new container"
echo "image ok: key, feedback service as nginx, data kept on the volume"
