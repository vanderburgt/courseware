#!/usr/bin/env bash
# Runs on the dry-run server as dev (scripts/dryrun.py, stage "inside"): is everything
# there that server/cloud-init.yaml promises? Prints lines "ok|warn|FAIL<TAB>name<TAB>detail".
set -u
r() { printf '%s\t%s\t%s\n' "$1" "$2" "${3:-}"; }
t() { local name=$1 detail=$2; shift 2; if "$@" >/dev/null 2>&1; then r ok "$name" "$detail"; else r FAIL "$name" "$detail"; fi; }
export PATH="$HOME/.local/bin:$PATH"

# --- state and what the participant sees
t ready "/var/lib/courseware/ready exists" test -f /var/lib/courseware/ready
t no-failed "no failed marker" test ! -e /var/lib/courseware/failed
server-status | grep -q 'AI-setup klaar. Start je agent met: claude' && r ok server-status "says ready" || r FAIL server-status "$(server-status | head -1)"
t motd "login message script" test -x /etc/update-motd.d/90-courseware
[ "$(bash -ic pwd 2>/dev/null)" = "$HOME/work" ] && r ok start-dir "an interactive shell starts in ~/work" || r FAIL start-dir "interactive shell starts in $(bash -ic pwd 2>/dev/null)"
[ "$(date +%Z)" = CET ] || [ "$(date +%Z)" = CEST ] && r ok timezone "$(date +%Z)" || r FAIL timezone "$(date +%Z)"

# --- user and ssh
[ "$(id -un)" = dev ] && sudo -n true 2>/dev/null && r ok user "dev with passwordless sudo" || r FAIL user "$(id -un), sudo -n failed"
keys=$(grep -c '^ssh-' ~/.ssh/authorized_keys 2>/dev/null)
[ "${keys:-0}" -ge 1 ] && ! grep -qi coolify ~/.ssh/authorized_keys && r ok dev-keys "$keys key(s), none of Coolify's" || r FAIL dev-keys "authorized_keys of dev is wrong"
[ "$(stat -c '%a %U' ~/.ssh/authorized_keys)" = "600 dev" ] && r ok dev-keys-mode "600 dev" || r FAIL dev-keys-mode "$(stat -c '%a %U' ~/.ssh/authorized_keys)"
sshd=$(sudo sshd -T 2>/dev/null)
for want in "passwordauthentication no" "kbdinteractiveauthentication no" "permitemptypasswords no" "x11forwarding no"; do
  grep -qx "$want" <<<"$sshd" && r ok "sshd-${want%% *}" "$want" || r FAIL "sshd-${want%% *}" "expected '$want'"
done
grep -qxE 'permitrootlogin (prohibit-password|without-password)' <<<"$sshd" && r ok sshd-root "root: keys only" || r FAIL sshd-root "$(grep permitrootlogin <<<"$sshd")"
sudo passwd -S dev | grep -qE '^dev L' && r ok dev-password "locked" || r FAIL dev-password "$(sudo passwd -S dev)"

# --- firewall on the server
ufw=$(sudo ufw status verbose)
grep -q 'Status: active' <<<"$ufw" && grep -q 'deny (incoming)' <<<"$ufw" && r ok ufw "active, incoming denied" || r FAIL ufw "not active or incoming not denied"
allowed=$(sudo ufw status | awk '/ALLOW/{print $1}' | sed 's/\/tcp//' | sort -un | tr '\n' ' ')
[ "$allowed" = "22 80 443 " ] && r ok ufw-ports "22 80 443" || r FAIL ufw-ports "allows: $allowed"
t guard-service "courseware-docker-guard active and enabled" sh -c 'systemctl is-active -q courseware-docker-guard && systemctl is-enabled -q courseware-docker-guard'
# Docker forwards published ports over IPv4 and IPv6, so both need the rules.
for ipt in iptables ip6tables; do
  rules=$(sudo $ipt -S DOCKER-USER 2>/dev/null)
  grep -q -- '--ctorigdstport 80 -j RETURN' <<<"$rules" && grep -q -- '--ctorigdstport 443 -j RETURN' <<<"$rules" && grep -q -- '-j DROP' <<<"$rules" &&
    r ok "guard-rules-$ipt" "80 and 443 pass, the rest is dropped" || r FAIL "guard-rules-$ipt" "$(tr '\n' ';' <<<"$rules")"
  # Our chain must come first in FORWARD, or published ports pass before it.
  first=$(sudo $ipt -S FORWARD | awk '$1 == "-A" {print $NF; exit}')
  [ "$first" = DOCKER-USER ] && r ok "guard-order-$ipt" "DOCKER-USER is the first FORWARD rule" || r FAIL "guard-order-$ipt" "first FORWARD rule jumps to $first"
done

# --- updates, memory
t updates "unattended-upgrades active" systemctl is-active -q unattended-upgrades
apt-config dump | grep -q 'Unattended-Upgrade::Automatic-Reboot-Time "04:00"' && r ok reboot-time "04:00" || r FAIL reboot-time "not set"
swap=$(free -m | awk '/^Swap:/{print $2}'); mem=$(free -m | awk '/^Mem:/{print $2}')
[ "${swap:-0}" -ge 3900 ] && r ok swap "${swap} MB (memory ${mem} MB)" || r FAIL swap "${swap} MB"
free_gb=$(( $(df -Pm / | awk 'NR==2{print $4}') / 1024 ))
[ "$free_gb" -ge 15 ] && r ok disk "${free_gb} GB free" || r warn disk "${free_gb} GB free"
[ -f /var/run/reboot-required ] && r warn reboot-pending "a reboot is pending (04:00)" || r ok reboot-pending "none"

# --- tools
for tool in git gh node npm python3 uv claude pi jq sqlite3 rg tmux curl unzip make gcc; do
  if command -v "$tool" >/dev/null 2>&1; then r ok "tool-$tool" "$("$tool" --version 2>/dev/null | head -1 | cut -c1-60)"; else r FAIL "tool-$tool" "not on PATH"; fi
done
node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' 2>/dev/null && r ok node-version "$(node --version)" || r FAIL node-version "$(node --version 2>&1)"
timeout 60 claude --version >/dev/null 2>&1 && r ok claude-runs "$(claude --version 2>/dev/null | head -1)" || r FAIL claude-runs "claude --version failed"
timeout 60 pi --version >/dev/null 2>&1 && r ok pi-runs "pi $(pi --version 2>/dev/null | head -1)" || r FAIL pi-runs "pi --version failed"
# Without a key pi must say so, not hang: this is what a participant sees before step 6.
out=$(timeout 60 pi auth check --provider openrouter 2>&1); code=$?
if [ "$out" = ready ]; then r ok pi-auth "an OpenRouter key is stored"
elif [ "$code" = 1 ] && [ "$out" = not_ready ]; then r ok pi-auth "no key yet: 'pi auth check' says not_ready"
else r FAIL pi-auth "pi auth check gave '${out:0:80}' (exit $code)"; fi
bash -lc 'command -v claude && command -v uv' >/dev/null 2>&1 && r ok login-path "claude and uv on the PATH of a login shell" || r FAIL login-path "claude or uv missing in a login shell"
[ "$(git config --system init.defaultBranch)" = main ] && r ok git-branch "main" || r FAIL git-branch "init.defaultBranch is not main"

# --- what the agent finds
if grep -q 'courseware:begin' ~/work/AGENTS.md 2>/dev/null; then r ok agents-md "course installed"
elif grep -q 'courseware:bootstrap' ~/work/AGENTS.md 2>/dev/null; then r ok agents-md "bootstrap instructions"
else r FAIL agents-md "~/work/AGENTS.md is neither the bootstrap nor an installed course"; fi
grep -q '@AGENTS.md' ~/work/CLAUDE.md 2>/dev/null && r ok claude-md "imports AGENTS.md" || r FAIL claude-md "~/work/CLAUDE.md does not import AGENTS.md"
jq -e '.permissions.allow | length > 5' ~/.claude/settings.json >/dev/null 2>&1 && r ok claude-settings "valid, $(jq '.permissions.allow | length' ~/.claude/settings.json) allowed commands" || r FAIL claude-settings "~/.claude/settings.json missing or invalid"
[ "$(stat -c %U ~/work ~/.claude ~/.config | sort -u)" = dev ] && r ok ownership "work, .claude and .config belong to dev" || r FAIL ownership "$(stat -c '%n %U' ~/work ~/.claude ~/.config | tr '\n' ' ')"

# --- Coolify
names=$(sudo docker ps --format '{{.Names}}')
for c in coolify coolify-db coolify-redis; do
  grep -qx "$c" <<<"$names" && r ok "container-$c" "running" || r FAIL "container-$c" "not running"
done
grep -qx coolify-proxy <<<"$names" && r ok container-proxy "coolify-proxy running" || r warn container-proxy "coolify-proxy not running yet (INSTALL.md starts it)"
[ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' http://localhost:8000/api/health)" = 200 ] && r ok coolify-health "localhost:8000 answers" || r FAIL coolify-health "no answer on localhost:8000"
env=$HOME/.config/coolify/env
[ "$(stat -c '%a %U' "$env" 2>/dev/null)" = "600 dev" ] && r ok token-file "600 dev" || r FAIL token-file "$(stat -c '%a %U' "$env" 2>&1)"
[ "$(sudo stat -c '%a %U' /var/lib/courseware/coolify-admin 2>/dev/null)" = "600 root" ] && r ok admin-file "600 root" || r FAIL admin-file "$(sudo stat -c '%a %U' /var/lib/courseware/coolify-admin 2>&1)"
sudo grep -q '^ROOT_USER' /data/coolify/source/.env && r FAIL env-cleaned "the admin password is still in /data/coolify/source/.env" || r ok env-cleaned "no admin password in Coolify's .env"
if [ -f "$env" ]; then
  # shellcheck disable=SC1090
  . "$env"
  version=$(curl -s -m 10 -H @<(printf 'Authorization: Bearer %s\n' "$COOLIFY_TOKEN") "$COOLIFY_URL/api/v1/version")
  [[ $version =~ ^[0-9]+\.[0-9]+ ]] && r ok api-token "works, Coolify $version" || r FAIL api-token "the API answered: ${version:0:80}"
  [ "$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$COOLIFY_URL/api/v1/version")" = 401 ] && r ok api-needs-token "401 without a token" || r FAIL api-needs-token "the API answers without a token"
  servers=$(curl -s -m 10 -H @<(printf 'Authorization: Bearer %s\n' "$COOLIFY_TOKEN") "$COOLIFY_URL/api/v1/servers" | jq -r '.[].name' 2>/dev/null | tr '\n' ' ')
  [ "$servers" = "localhost " ] && r ok api-server "one server: localhost" || r FAIL api-server "servers: ${servers:-none}"
  out=$(timeout 60 sudo docker exec -e P="$COOLIFY_ADMIN_PASSWORD" -e E="$COOLIFY_ADMIN_EMAIL" coolify php artisan tinker --execute='
    $u = App\Models\User::find(0); $s = App\Models\InstanceSettings::find(0);
    echo "PW=" . (Illuminate\Support\Facades\Hash::check(getenv("P"), $u->password) ? "ok" : "bad") . PHP_EOL;
    echo "EMAIL=" . ($u->email === getenv("E") ? "ok" : "bad") . PHP_EOL;
    echo "SIGNUP=" . ($s->is_registration_enabled ? "open" : "closed") . PHP_EOL;
    echo "API=" . ($s->is_api_enabled ? "on" : "off") . PHP_EOL;
    echo "USERS=" . App\Models\User::count() . PHP_EOL;' 2>&1)
  grep -qx 'PW=ok' <<<"$out" && grep -qx 'EMAIL=ok' <<<"$out" && r ok admin-login "the stored e-mail and password are the admin's" || r FAIL admin-login "stored login does not match the admin account"
  grep -qx 'SIGNUP=closed' <<<"$out" && r ok signup "closed" || r FAIL signup "$(grep SIGNUP <<<"$out" || echo "could not check: ${out:0:120}")"
  grep -qx 'API=on' <<<"$out" && r ok api-enabled "on" || r FAIL api-enabled "$(grep '^API' <<<"$out")"
  grep -qx 'USERS=1' <<<"$out" && r ok users "one account" || r FAIL users "$(grep USERS <<<"$out")"
fi
# Coolify's ports must not be bound for the host only by luck: they are published, the guard closes them.
sudo ss -ltnH | awk '{print $4}' | grep -qE '(^|:)8000$' && r ok dashboard-port "8000 is published by Docker (closed from outside by the guard)" || r warn dashboard-port "nothing listens on 8000"
