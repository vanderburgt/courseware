#!/usr/bin/env bash
# Runs on the dry-run server as dev (scripts/dryrun.py, stage "install"): what the
# participant's agent does from INSTALL.md, without the GitHub login. ~/courseware is
# already there. COURSE and DOMAIN come from the caller.
# Prints lines "ok|warn|FAIL<TAB>name<TAB>detail".
set -u
r() { printf '%s\t%s\t%s\n' "$1" "$2" "${3:-}"; }
export PATH="$HOME/.local/bin:$PATH"

# 1. Install the course
out=$(~/courseware/bin/courseware install "$COURSE" 2>&1) && r ok install "courseware install $COURSE" || r FAIL install "${out: -200}"
status=$(~/courseware/bin/courseware status 2>&1)
grep -q "$COURSE" <<<"$status" && r ok status "courseware status names the course" || r FAIL status "${status:0:200}"
command -v courseware >/dev/null && command -v coolify-api >/dev/null && r ok path "courseware and coolify-api on PATH" || r FAIL path "courseware or coolify-api not on PATH"
bash -lc 'command -v courseware && command -v coolify-api' >/dev/null 2>&1 && r ok login-path "also in a login shell" || r FAIL login-path "not on the PATH of a login shell"
grep -q 'courseware:begin' ~/work/AGENTS.md && ! grep -q 'courseware:bootstrap' ~/work/AGENTS.md && r ok agents-md "the course block replaced the bootstrap" || r FAIL agents-md "~/work/AGENTS.md was not replaced"
grep -q '{{' ~/work/AGENTS.md && r FAIL placeholders "unfilled {{placeholder}} in ~/work/AGENTS.md" || r ok placeholders "all filled in"
grep -q 'Mijn AI-setup' ~/work/AGENTS.md && r ok notes "the 'Mijn AI-setup' section is there" || r FAIL notes "no 'Mijn AI-setup' section"
for s in coolify new-project idea-brief server-check github-login courseware; do
  [ -f ~/.claude/skills/$s/SKILL.md ] && [ -f ~/.agents/skills/$s/SKILL.md ] && r ok "skill-$s" "linked for Claude Code and Agent Skills readers" || r FAIL "skill-$s" "missing in ~/.claude/skills or ~/.agents/skills"
done

# pi: the permission extension is linked, and pi loads it and its decisions hold.
ext=~/.pi/agent/extensions/courseware-toestemming.ts
[ -L "$ext" ] && [ -f "$ext" ] && r ok pi-extension "linked into ~/.pi/agent/extensions" || r FAIL pi-extension "courseware-toestemming.ts is not linked for pi"
out=$(node ~/courseware/scripts/test_pi_gate.mjs 2>&1) && r ok pi-extension-rules "${out##*$'\n'}" || r FAIL pi-extension-rules "$(tail -3 <<<"$out" | tr '\n' ' ')"
if [ -n "${OPENROUTER_API_KEY:-}" ]; then
  # With a key (only when the caller gave one): a real question to pi in the workspace.
  mkdir -p ~/work/pi-dryrun && cd ~/work/pi-dryrun
  ans=$(COURSEWARE_PI_GATE=block timeout 240 pi -p --no-session ${PI_MODEL:+--model "$PI_MODEL"} "Do three things and report each on its own line, exactly in this form. Line 1: SKILLS= followed by the names of all skills you have, comma separated. Line 2: run the bash command 'server-status' and write STATUS= followed by its output. Line 3: run the bash command 'mkdir gate-probe' and write MKDIR=ran or MKDIR=blocked. Line 4: LANG= followed by the language your instructions tell you to speak with the participant." 2>&1)
  grep -q 'SKILLS=.*coolify' <<<"$ans" && grep -q 'SKILLS=.*new-project' <<<"$ans" && grep -q 'SKILLS=.*idea-brief' <<<"$ans" && r ok pi-skills "pi names the course skills" || r FAIL pi-skills "$(grep -m1 SKILLS= <<<"$ans" || echo "${ans: -200}")"
  grep -q 'STATUS=.*AI-setup klaar' <<<"$ans" && r ok pi-reads "a read-only command ran without asking" || r FAIL pi-reads "$(grep -m1 STATUS= <<<"$ans")"
  grep -qi 'MKDIR=blocked' <<<"$ans" && [ ! -d gate-probe ] && r ok pi-gate "a changing command was held back by the extension" || r FAIL pi-gate "$(grep -m1 MKDIR= <<<"$ans"); directory exists: $([ -d gate-probe ] && echo yes || echo no)"
  grep -qiE 'LANG=.*(nederlands|dutch)' <<<"$ans" && r ok pi-agents-md "pi read ~/work/AGENTS.md (it answers: Dutch)" || r FAIL pi-agents-md "$(grep -m1 LANG= <<<"$ans")"
  cd ~/work && rm -rf ~/work/pi-dryrun
else
  r warn pi-live "no OPENROUTER_API_KEY given: pi was not asked a real question"
fi

# 3. Their domain, as the agent writes it
ip=$(curl -s -m 5 http://169.254.169.254/hetzner/v1/metadata/public-ipv4)
[[ $ip =~ ^[0-9.]+$ ]] && r ok metadata-ip "$ip" || r FAIL metadata-ip "Hetzner metadata gave '${ip:0:40}'"
if grep -q '^- Domein:' ~/work/AGENTS.md; then
  sed -i "s|^- Domein:.*|- Domein: $DOMAIN|" ~/work/AGENTS.md
  r ok domain-line "'- Domein:' line filled in"
else
  r FAIL domain-line "no '- Domein:' line under Mijn AI-setup (server-check reads it)"
fi

# 4. Coolify
v=$(coolify-api check 2>&1) && r ok coolify-check "Coolify $v" || r FAIL coolify-check "${v:0:160}"
SERVER=$(coolify-api GET /servers | jq -r '.[] | select(.name == "localhost") | .uuid')
[ -n "$SERVER" ] && r ok coolify-server "localhost $SERVER" || r FAIL coolify-server "no server named localhost"
# http here: Let's Encrypt cannot be tested without a real domain.
out=$(coolify-api PATCH "/servers/$SERVER" "{\"wildcard_domain\":\"http://$DOMAIN\"}" 2>&1) && r ok wildcard "set to http://$DOMAIN" || r FAIL wildcard "${out:0:200}"
got=$(coolify-api GET "/servers/$SERVER" | jq -r '.settings.wildcard_domain // empty')
[ "$got" = "http://$DOMAIN" ] && r ok wildcard-read "reads back" || r FAIL wildcard-read "reads back as '$got'"
proxy=""
for _ in $(seq 1 24); do
  proxy=$(coolify-api GET "/servers/$SERVER" 2>/dev/null | jq -r '.proxy.status // empty')
  sudo docker ps --format '{{.Names}}' | grep -qx coolify-proxy && break
  [ "$_" = 6 ] && coolify-api POST "/servers/$SERVER/proxy/restart" >/dev/null 2>&1
  sleep 5
done
sudo docker ps --format '{{.Names}}' | grep -qx coolify-proxy && r ok proxy "coolify-proxy running (status '$proxy')" || r FAIL proxy "coolify-proxy not running (status '$proxy')"
ps=$(coolify-api GET "/servers/$SERVER/proxy" 2>&1 | jq -r .status 2>/dev/null)
[ "$ps" = running ] && r ok proxy-endpoint "GET /servers/<uuid>/proxy says running (INSTALL.md uses it)" || r warn proxy-endpoint "GET /servers/<uuid>/proxy gave '${ps:0:60}'; INSTALL.md relies on it"
getent ahostsv4 "test.$DOMAIN" | grep -q "^$ip " && r ok dns "test.$DOMAIN resolves to this server" || r warn dns "test.$DOMAIN does not resolve to $ip"

# 5. The server-check skill
out=$(~/courseware/skills/server-check/scripts/check.sh 2>&1); code=$?
fails=$(grep -ciE '^\s*(fail|✗|\[fail\])' <<<"$out")
[ "$code" = 0 ] && r ok server-check "exit 0" || r FAIL server-check "exit $code: $(grep -iE 'fail' <<<"$out" | head -3 | tr '\n' ';')"
while IFS= read -r line; do r warn server-check-warn "${line:0:160}"; done < <(grep -iE '^\s*warn' <<<"$out")
