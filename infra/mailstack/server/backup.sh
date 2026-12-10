#!/bin/sh
# Nightly KitoMail backup: the database (platform and mail schemas), every mailbox, DKIM keys and webmail
# contacts. Keeps 7 days in /var/backups/kitomail. Run from cron as root.
# These copies sit on the same server: also copy the folder off the server (see docs/server-ops.md).
set -eu

DEST=/var/backups/kitomail
DB_CONTAINER="${DB_CONTAINER:-tpekl4rkwdq5jpsh8j7os3ad}"
DB_USER="${DB_USER:-Kito}"
DB_NAME="${DB_NAME:-Kitodatabase}"
DAY=$(date +%Y-%m-%d)

mkdir -p "$DEST"
chmod 700 "$DEST"
umask 077

# The folder of a compose volume. Coolify names them <resource id>_<volume>, without compose labels.
volume_dir() {
    name=$(docker volume ls -q | grep -E "_$1\$" | head -1)
    if [ -z "$name" ]; then echo "No Docker volume ending in _$1" >&2; return 1; fi
    docker volume inspect -f '{{.Mountpoint}}' "$name"
}

docker exec "$DB_CONTAINER" pg_dump -U "$DB_USER" -Fc "$DB_NAME" > "$DEST/db-$DAY.dump.part"
mv "$DEST/db-$DAY.dump.part" "$DEST/db-$DAY.dump"

MAIL=$(volume_dir mail-data) || exit 1
WEBMAIL=$(volume_dir webmail-db || true)
tar -czf "$DEST/mail-$DAY.tar.gz.part" -C "$MAIL" .
mv "$DEST/mail-$DAY.tar.gz.part" "$DEST/mail-$DAY.tar.gz"
tar -czf "$DEST/dkim-$DAY.tar.gz" -C /data/kitomail dkim
if [ -n "$WEBMAIL" ]; then tar -czf "$DEST/webmail-$DAY.tar.gz" -C "$WEBMAIL" .; fi

find /var/backups/kitomail -maxdepth 1 -type f -mtime +7 -delete
echo "$(date -Is) backup done: $(du -sh "$DEST" | cut -f1) in $DEST"
