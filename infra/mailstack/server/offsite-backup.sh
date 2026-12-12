#!/bin/sh
# Off-site copy of KitoMail's backups, encrypted with restic, to Backblaze B2. backup.sh runs this after the
# nightly local backup when /opt/kitomail/offsite.env exists. Restic runs from its Docker image, so nothing is
# installed on the server. Only changed data is uploaded, and the password never leaves this server: B2 sees
# encrypted blobs only.
#
# /opt/kitomail/offsite.env (chmod 600):
#   RESTIC_REPOSITORY=b2:<bucket>:kitomail
#   RESTIC_PASSWORD=<long random value; also keep it in a password manager, without it nothing can be restored>
#   B2_ACCOUNT_ID=<keyID of a B2 application key limited to the bucket>
#   B2_ACCOUNT_KEY=<applicationKey>
#
# Keeps 14 daily, 8 weekly and 12 monthly snapshots. On Sundays it also prunes and checks a sample of the data.
set -eu

. "$(dirname "$0")/backup-report.sh"

ENV_FILE="${OFFSITE_ENV:-/opt/kitomail/offsite.env}"
BACKUPS="${BACKUPS_DIR:-/var/backups/kitomail}"
CACHE="${RESTIC_CACHE:-/var/cache/kitomail-restic}"
RESTIC_IMAGE="${RESTIC_IMAGE:-restic/restic:0.17.3}"
STATUS="$BACKUPS/offsite-status"
DAY=$(date +%Y-%m-%d)

volume_dir() {
    name=$(docker volume ls -q | grep -E "_$1\$" | head -1)
    if [ -z "$name" ]; then echo "No Docker volume ending in _$1" >&2; return 1; fi
    docker volume inspect -f '{{.Mountpoint}}' "$name"
}

MAIL="${MAIL_DIR:-$(volume_dir mail-data)}"
WEBMAIL="${WEBMAIL_DIR:-$(volume_dir webmail-db || true)}"
DKIM="${DKIM_DIR:-/data/kitomail/dkim}"
DB_DUMP="$BACKUPS/db-$DAY.dump"
[ -f "$DB_DUMP" ] || { report offsite failed "No database backup for today; the local backup must run first."; exit 1; }

mkdir -p "$CACHE"
fail() {
    echo "$(date -Iseconds) failed: $1" > "$STATUS"
    report offsite failed "$1"
    echo "$(date -Iseconds) off-site backup FAILED: $1" >&2
    exit 1
}

# Each source is mounted read-only under /src, so snapshots have the same paths whichever server makes them.
restic() {
    set -- docker run --rm --env-file "$ENV_FILE" -v "$CACHE:/root/.cache/restic" \
        -v "$MAIL:/src/mail:ro" -v "$DKIM:/src/dkim:ro" -v "$DB_DUMP:/src/database/kitodatabase.dump:ro" \
        ${WEBMAIL:+-v "$WEBMAIL:/src/webmail:ro"} ${RESTIC_EXTRA_MOUNT:+-v "$RESTIC_EXTRA_MOUNT"} \
        "$RESTIC_IMAGE" "$@"
    "$@"
}

report offsite running "Connecting to Backblaze B2"
# Exit code 10 means there is no repository yet (first run); anything else is a key, password or network problem.
rc=0; restic cat config >/dev/null 2>&1 || rc=$?
if [ "$rc" = 10 ]; then
    report offsite running "Creating the encrypted backup store (first run)"
    echo "$(date -Iseconds) creating the restic repository"
    restic init || fail "Could not create the backup store. Check the B2 key and bucket name in offsite.env."
elif [ "$rc" != 0 ]; then
    fail "Could not open the backup store: wrong RESTIC_PASSWORD or B2 key, or Backblaze cannot be reached."
fi

report offsite running "Uploading changes (encrypted)"
restic backup --host kitomail --tag nightly /src || fail "Uploading to Backblaze B2 failed. See /var/log/kitomail-backup.log."
report offsite running "Removing restore points older than the keep rules"
restic forget --tag nightly --keep-daily 14 --keep-weekly 8 --keep-monthly 12 \
    || fail "Could not tidy old restore points. See /var/log/kitomail-backup.log."

if [ "$(date +%u)" = 7 ] || [ "${FORCE_CHECK:-}" = 1 ]; then
    report offsite running "Weekly check: making sure the stored backups can be read back"
    restic prune || fail "Weekly clean-up failed. See /var/log/kitomail-backup.log."
    restic check --read-data-subset=5% || fail "The weekly check found a problem with the stored backups."
fi

snapshots=$(restic snapshots --json)
report_restore_points "$snapshots"
latest=$(echo "$snapshots" | tr ',' '\n' | grep '"short_id"' | tail -1 | cut -d'"' -f4)
count=$(echo "$snapshots" | tr ',' '\n' | grep -c '"short_id"' || true)
echo "$(date -Iseconds) ok $latest" > "$STATUS"
report offsite ok "Encrypted copy in Backblaze B2. $count restore points kept (14 daily, 8 weekly, 12 monthly)." \
    "$latest" "$count restore points"
echo "$(date -Iseconds) off-site backup done: snapshot $latest ($count restore points)"
