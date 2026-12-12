#!/bin/sh
# Restore KitoMail's off-site backup into a folder, to look at or copy back by hand (see docs/server-ops.md).
# Works on any machine with Docker and the offsite.env values, so a new server can be rebuilt from B2.
#   offsite-restore.sh                  list snapshots
#   offsite-restore.sh latest /root/restore
#   offsite-restore.sh 1a2b3c4d /root/restore
set -eu

ENV_FILE="${OFFSITE_ENV:-/opt/kitomail/offsite.env}"
RESTIC_IMAGE="${RESTIC_IMAGE:-restic/restic:0.17.3}"

if [ $# -eq 0 ]; then
    exec docker run --rm --env-file "$ENV_FILE" "$RESTIC_IMAGE" snapshots
fi
SNAPSHOT=$1
TARGET=${2:?give a folder to restore into}
mkdir -p "$TARGET"
docker run --rm --env-file "$ENV_FILE" -v "$TARGET:/restore" "$RESTIC_IMAGE" restore "$SNAPSHOT" --target /restore
echo "Restored $SNAPSHOT into $TARGET/src: database/kitodatabase.dump, mail/, dkim/, webmail/"
