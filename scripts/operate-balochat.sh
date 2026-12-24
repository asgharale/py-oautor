#!/bin/sh
set -eu
umask 077
cd /opt/pyoautor
base=/var/backups/pyoautor
. /etc/pyoautor/app.env
export PGHOST="${POSTGRES_HOST:-127.0.0.1}" PGPORT="${POSTGRES_PORT:-5432}"
export PGUSER="${POSTGRES_USER:-pyoautor}" PGDATABASE="${POSTGRES_DB:-pyoautor}" PGPASSWORD="$POSTGRES_PASSWORD"

case "${1:-}" in
backup)
    install -d -m 700 "$base"
    exec 9>"$base/.lock"
    flock -x 9
    tmp=$(mktemp -d "$base/.pending.XXXXXXXX")
    trap 'rm -f "$tmp/database.dump" "$tmp/app.env" "$tmp/revision" "$tmp/SHA256SUMS"; rmdir "$tmp" 2>/dev/null || true' EXIT
    pg_dump --format=custom --file="$tmp/database.dump"
    pg_restore --list "$tmp/database.dump" >/dev/null
    install -m 600 /etc/pyoautor/app.env "$tmp/app.env"
    git rev-parse HEAD >"$tmp/revision"
    (cd "$tmp" && sha256sum database.dump app.env revision >SHA256SUMS)
    dest="$base/backup-$(date -u +%Y%m%dT%H%M%SZ)"
    mv -T "$tmp" "$dest"
    trap - EXIT
    find "$base" -maxdepth 1 -type d -name 'backup-????????T??????Z' -mtime +6 -exec rm -rf -- {} +
    echo "Backup completed: $dest"
    ;;
restore-test)
    dir=${2:?supply backup directory}
    (cd "$dir" && sha256sum --check SHA256SUMS)
    scratch=pyoautor_drill_$(date +%s)_$$
    # Use the local postgres administrator only for the disposable database.
    runuser -u postgres -- createdb -h /var/run/postgresql -U postgres -T template0 "$scratch"
    trap 'runuser -u postgres -- dropdb -h /var/run/postgresql -U postgres "$scratch"' EXIT
    runuser -u postgres -- pg_restore -h /var/run/postgresql -U postgres --no-owner --no-acl --exit-on-error --single-transaction -d "$scratch" <"$dir/database.dump"
    result=$(runuser -u postgres -- psql -XAt -h /var/run/postgresql -U postgres -d "$scratch" -v ON_ERROR_STOP=1 -c "
        SELECT jsonb_array_length(l.problems) FROM courses_lesson l
        JOIN courses_course c ON c.id=l.course_id
        WHERE c.slug='elementary-algebra' AND l.source_id='2WuEiR1X-8H3f-DqjgOgrf33'
        AND EXISTS (SELECT 1 FROM courses_enrollment e JOIN auth_user u ON u.id=e.student_id
                    WHERE e.course_id=c.id AND u.is_active AND NOT u.is_staff);")
    test "${result:-0}" -gt 0
    echo "Restored Persian lesson with $result problems and an active student enrollment."
    ;;
monitor)
    systemctl is-active --quiet pyoautor
    psql -XAt -v ON_ERROR_STOP=1 -c 'SELECT 1 FROM courses_lesson LIMIT 1' | grep -qx 1
    test -n "$(find "$base" -maxdepth 2 -name SHA256SUMS -mmin -1560 -print -quit)"
    sh scripts/check-balochat-routes.sh
    sh scripts/check-balochat-assets.sh
    ;;
*) echo "Usage: $0 backup | restore-test DIRECTORY | monitor" >&2; exit 2 ;;
esac
