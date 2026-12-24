#!/bin/sh
set -eu

cd /opt/pyoautor
test "$(git rev-parse --short=7 HEAD)" = "${1:?expected seven-character revision required}"
test -z "$(git status --porcelain --untracked-files=no)"
sh scripts/check-balochat-routes.sh

(cd frontend && npm ci --no-audit --no-fund && npm run build)
set -a
. /etc/pyoautor/app.env
set +a
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py check

cp -a frontend/dist/assets/. /var/www/pyoautor/assets/
systemctl restart pyoautor
curl -fsS --retry 5 --retry-connrefused -o /dev/null -H 'Host: balochat.ir' http://127.0.0.1:8127/api/session/
install -m 644 frontend/dist/index.html /var/www/pyoautor/index.html.next
mv /var/www/pyoautor/index.html.next /var/www/pyoautor/index.html
systemctl is-active pyoautor
sh scripts/check-balochat-routes.sh
