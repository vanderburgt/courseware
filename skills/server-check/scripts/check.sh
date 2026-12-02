#!/usr/bin/env bash
# Check a courseware server: setup finished, security basics, tools, accounts, Coolify.
# One line per check: OK / WARN / FAIL, a name, details. Exit 1 when anything FAILs.
# Read-only: changes nothing. Uses `sudo -n` for the checks that need root.
set -uo pipefail

fails=0
ok()   { printf 'OK    %-22s %s\n' "$1" "${2:-}"; }
warn() { printf 'WARN  %-22s %s\n' "$1" "${2:-}"; }
fail() { printf 'FAIL  %-22s %s\n' "$1" "${2:-}"; fails=$((fails + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }
SUDO=""; sudo -n true 2>/dev/null && SUDO="sudo -n"

# --- setup
. /etc/os-release 2>/dev/null
[ "${VERSION_ID:-}" = "24.04" ] && ok os "$PRETTY_NAME" || warn os "${PRETTY_NAME:-unknown}; the course setup is tested on Ubuntu 24.04"
if [ -f /var/lib/courseware/ready ]; then ok setup "finished $(cat /var/lib/courseware/ready)"
elif [ -f /var/lib/courseware/failed ]; then fail setup "failed at: $(cat /var/lib/courseware/failed); log: /var/log/courseware-setup.log"
elif [ -f /var/lib/courseware/step ]; then warn setup "still running: $(cat /var/lib/courseware/step)"
else fail setup "no courseware setup found (/var/lib/courseware)"; fi
ip=$(curl -s -m 3 http://169.254.169.254/hetzner/v1/metadata/public-ipv4 2>/dev/null)
[ -n "$ip" ] && ok public-ip "$ip" || warn public-ip "Hetzner metadata not reachable"
[ "$(id -u)" != 0 ] && ok user "$(id -un)" || warn user "running as root; the course works as user dev"
[ -n "$SUDO" ] && ok sudo "passwordless" || warn sudo "not available without a password; root checks are skipped"

# --- security basics
if [ -n "$SUDO" ]; then
  ufw=$($SUDO ufw status 2>/dev/null)
  if grep -q "Status: active" <<<"$ufw"; then
    extra=$(grep -E 'ALLOW' <<<"$ufw" | awk '{print $1}' | grep -vE '^(22|80|443)(/tcp)?$' | sort -u | tr '\n' ' ')
    [ -z "$extra" ] && ok ufw "active, allows 22 80 443" || warn ufw "active, also allows: $extra"
  else fail ufw "not active"; fi
  sshd=$($SUDO sshd -T 2>/dev/null)
  pa=$(awk '$1=="passwordauthentication"{print $2}' <<<"$sshd")
  prl=$(awk '$1=="permitrootlogin"{print $2}' <<<"$sshd")
  [ "$pa" = no ] && ok ssh-passwords "off" || fail ssh-passwords "password login is '$pa'"
  case $prl in
    prohibit-password|without-password) ok ssh-root "keys only (Coolify needs this)";;
    no) warn ssh-root "root login off: Coolify cannot manage this server";;
    *) fail ssh-root "root may log in with a password ('$prl')";;
  esac
else
  warn ufw "skipped (no sudo)"; warn ssh "skipped (no sudo)"
fi
systemctl is-active --quiet unattended-upgrades && ok updates "unattended-upgrades active" || fail updates "unattended-upgrades not active"
[ "$(apt-config dump APT::Periodic::Unattended-Upgrade 2>/dev/null | grep -o '"[0-9]*"')" = '"1"' ] || warn updates "APT::Periodic::Unattended-Upgrade is not 1"
[ -f /var/run/reboot-required ] && warn reboot "a reboot is pending (automatic at 04:00)" || ok reboot "none pending"

# --- resources
mem=$(free -m | awk '/^Mem:/{print $2}'); swap=$(free -m | awk '/^Swap:/{print $2}')
[ "${mem:-0}" -ge 3500 ] && ok memory "${mem} MB, swap ${swap} MB" || warn memory "${mem} MB, swap ${swap} MB; the course needs 4 GB"
avail=$(df -Pm / | awk 'NR==2{print $4}')
[ "${avail:-0}" -ge 10000 ] && ok disk "$((avail / 1024)) GB free" || warn disk "$((avail / 1024)) GB free on /"

# --- tools
for t in git gh node python3 uv claude jq; do
  if have "$t"; then ok "$t" "$("$t" --version 2>/dev/null | head -1)"; else fail "$t" "not installed"; fi
done

# --- accounts
if gh auth status >/dev/null 2>&1; then ok github "logged in as $(gh api user -q .login 2>/dev/null)"
else warn github "not logged in (skill github-login)"; fi
gn=$(git config --global user.name); ge=$(git config --global user.email)
[ -n "$gn" ] && [ -n "$ge" ] && ok git-identity "$gn <$ge>" || warn git-identity "not set (skill github-login)"

# --- coolify
if [ -n "$SUDO" ]; then
  running=$($SUDO docker ps --format '{{.Names}}' 2>/dev/null | grep -c '^coolify')
  [ "${running:-0}" -ge 4 ] && ok coolify "$running coolify containers running" || fail coolify "only ${running:-0} coolify containers running"
  $SUDO docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^coolify-proxy$' && ok proxy "coolify-proxy running" || warn proxy "coolify-proxy not running (skill coolify: proxy/restart)"
  if $SUDO iptables -S DOCKER-USER 2>/dev/null | grep -q -- '-j DROP' && $SUDO ip6tables -S DOCKER-USER 2>/dev/null | grep -q -- '-j DROP'; then ok docker-guard "only 80 and 443 reach containers (IPv4 and IPv6)"
  else fail docker-guard "Coolify's ports are not blocked on the server (sudo systemctl restart courseware-docker-guard)"; fi
  signup=$(timeout 30 $SUDO docker exec coolify php artisan tinker --execute='echo "SIGNUP=" . (App\Models\InstanceSettings::find(0)->is_registration_enabled ? "open" : "closed") . PHP_EOL;' 2>/dev/null | sed -n 's/^SIGNUP=//p')
  case $signup in
    closed) ok coolify-signup "closed";;
    open) fail coolify-signup "anyone who reaches the dashboard can make an account";;
    *) warn coolify-signup "could not check";;
  esac
fi
code=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://localhost:8000/api/health)
[ "$code" = 200 ] && ok coolify-local "http://localhost:8000 answers" || fail coolify-local "http://localhost:8000/api/health gave $code"
if have coolify-api && v=$(coolify-api check 2>/dev/null); then ok coolify-token "API works (Coolify $v)"
else warn coolify-token "the agent cannot use the Coolify API (skill coolify, 'Without a token')"; fi

# --- domain
domain=$(sed -n 's/^- Domein: *\([^ ]*\).*/\1/p' ~/work/AGENTS.md 2>/dev/null | head -1)
if [ -z "$domain" ]; then warn domain "not filled in under Mijn AI-setup in ~/work/AGENTS.md"
else
  got=$(getent ahostsv4 "test.$domain" 2>/dev/null | awk 'NR==1{print $1}')
  if [ -n "$ip" ] && [ "$got" = "$ip" ]; then ok dns "*.$domain points to this server"
  else warn dns "test.$domain gives '${got:-nothing}', expected $ip (DNS records at the registrar, or not yet propagated)"; fi
fi

echo
echo "Not checkable from inside the server: the Hetzner firewall. From the laptop,"
echo "http://${ip:-SERVER-IP}:8000 must NOT load. If it loads, the firewall is missing or open."
[ "$fails" -eq 0 ]
