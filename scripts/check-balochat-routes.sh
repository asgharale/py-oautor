#!/bin/sh
set -eu

site=/etc/nginx/sites-available/balochat.ir
snippet=/etc/nginx/snippets/copylover-balochat.conf
test "$(readlink -f /etc/nginx/sites-enabled/balochat.ir)" = "$site"
test -r "$snippet"
grep -Fq "include $snippet;" "$site"
title_pattern="${1:-Royesh|PyOAutor}"

for host in balochat.ir www.balochat.ir; do
    app=$(curl -fsS --max-time 12 -H "Host: $host" http://127.0.0.1/)
    printf '%s' "$app" | grep -Eq "<title>($title_pattern)</title>"
    curl -fsS --max-time 12 -H "Host: $host" http://127.0.0.1/api/session/ >/dev/null
    app=$(curl -fsS --max-time 12 "https://$host/")
    printf '%s' "$app" | grep -Eq "<title>($title_pattern)</title>"
    copylover=$(curl -fsSL --max-time 12 -o /dev/null -w '%{url_effective}' "https://$host/copylover")
    case "$copylover" in
        "https://$host/copylover/admin/login/"*) ;;
        *) echo "Unexpected Copylover destination on $host" >&2; exit 1 ;;
    esac
    curl -fsS --max-time 12 "https://$host/copylover/static/admin/css/base.css" >/dev/null
    echo "$host: Royesh and Copylover are reachable"
done
