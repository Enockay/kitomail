#!/bin/sh
# Nightly KitoMail backup: the database (platform and mail schemas), every mailbox, DKIM keys and webmail
# contacts. Keeps 7 days in /var/backups/kitomail. Run from cron as root. Then, when /opt/kitomail/offsite.env
# exists, offsite-backup.sh sends an encrypted copy to Backblaze B2 (see docs/server-ops.md).
# Each step is recorded for the admin dashboard (backup-report.sh).
set -eu

HERE=$(dirname "$0")
. "$HERE/backup-report.sh"

DEST="${BACKUPS_DIR:-/var/backups/kitomail}"
DAY=$(date +%Y-%m-%d)

mkdir -p "$DEST"
chmod 700 "$DEST"
umask 077

trap 'report local failed "${STEP:-Backup} stopped with an error. See /var/log/kitomail-backup.log."' EXIT

# The folder of a compose volume. Coolify names them <resource id>_<volume>, without compose labels.
volume_dir() {
    name=$(docker volume ls -q | grep -E "_$1\$" | head -1)
    if [ -z "$name" ]; then echo "No Docker volume ending in _$1" >&2; return 1; fi
    docker volume inspect -f '{{.Mountpoint}}' "$name"
}

STEP="Saving the database"; report local running "$STEP"
docker exec "$DB_CONTAINER" pg_dump -U "$DB_USER" -Fc "$DB_NAME" > "$DEST/db-$DAY.dump.part"
mv "$DEST/db-$DAY.dump.part" "$DEST/db-$DAY.dump"

STEP="Saving the mailboxes"; report local running "$STEP"
MAIL="${MAIL_DIR:-$(volume_dir mail-data)}"
WEBMAIL="${WEBMAIL_DIR:-$(volume_dir webmail-db || true)}"
tar -czf "$DEST/mail-$DAY.tar.gz.part" -C "$MAIL" .
mv "$DEST/mail-$DAY.tar.gz.part" "$DEST/mail-$DAY.tar.gz"

STEP="Saving DKIM keys and webmail contacts"; report local running "$STEP"
tar -czf "$DEST/dkim-$DAY.tar.gz" -C "$(dirname "${DKIM_DIR:-/data/kitomail/dkim}")" dkim
if [ -n "$WEBMAIL" ]; then tar -czf "$DEST/webmail-$DAY.tar.gz" -C "$WEBMAIL" .; fi

find "$DEST" -maxdepth 1 -type f -name '*-20*' -mtime +7 -delete
SIZE=$(du -sh "$DEST" | cut -f1)
report local ok "Database, mailboxes, DKIM keys and webmail contacts saved on the server (7 days kept)." "$DAY" "$SIZE"
report_local_copies
trap - EXIT
echo "$(date -Iseconds) backup done: $SIZE in $DEST"

if [ -f "${OFFSITE_ENV:-/opt/kitomail/offsite.env}" ]; then
    sh "$HERE/offsite-backup.sh"
else
    report offsite not_set_up "Off-site copies are not set up yet: /opt/kitomail/offsite.env is missing."
fi
