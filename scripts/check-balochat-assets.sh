#!/bin/sh
set -eu

for host in balochat.ir www.balochat.ir; do
    page=$(curl -fsS --max-time 15 "https://$host/")
    for ext in js css; do
        asset=$(echo "$page" | sed -n "s|.*[\"']\(/assets/[^ \"']*\.$ext\)[\"'].*|\1|p" | head -1)
        test -n "$asset"
        mime=$(curl -fsS --max-time 20 -o /dev/null -w '%{content_type}' "https://$host$asset")
        case "$ext:$mime" in
            js:*javascript*|css:text/css*) ;;
            *) echo "Unexpected asset type on $host$asset: $mime" >&2; exit 1 ;;
        esac
    done
    echo "$host: entry JavaScript and stylesheet loaded"
done
