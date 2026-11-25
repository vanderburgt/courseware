#!/bin/sh
# Access key for the course site. The nginx image runs this at start (/docker-entrypoint.d).
#
# SITE_KEY, a Coolify environment variable, unlocks the site: open
# https://<site>/?toegang=<key> once, or type the key on the page everyone else
# gets. The browser keeps it in a cookie for a year. Allowed: a-z, 0-9 and -,
# at least 8 characters; typing it is case-insensitive. Without a valid
# SITE_KEY nobody gets in. Change the key to lock everyone out again.
set -eu
out=${SITE_KEY_CONF:-/etc/nginx/site-key.conf}
key=$(printf '%s' "${SITE_KEY:-}" | tr 'A-Z' 'a-z')

valid=no
case $key in
  '' | *[!a-z0-9-]*) ;;
  *) [ "${#key}" -ge 8 ] && valid=yes ;;
esac

if [ "$valid" = yes ]; then
  cat >"$out" <<EOF
map \$arg_toegang \$toegang_nieuw { "~*^(%20|[+])*${key}(%20|[+])*\$" "${key}"; default ""; }
map \$cookie_toegang \$toegang_ok { "${key}" 1; default 0; }
EOF
  echo "$0: SITE_KEY set, the site opens with that key"
else
  cat >"$out" <<'EOF'
map $arg_toegang $toegang_nieuw { default ""; }
map $cookie_toegang $toegang_ok { default 0; }
EOF
  echo "$0: SITE_KEY missing or invalid (a-z, 0-9 and -, 8 or more): nobody can open the site" >&2
fi
