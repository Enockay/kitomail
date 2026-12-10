#!/bin/sh
# Start as root only to give rspamd ownership of the DKIM keys (the volume may hold keys
# written by another user), then run rspamd as its own unprivileged user.
set -eu

KEYS=/var/lib/rspamd/dkim
mkdir -p "$KEYS"
chown -R _rspamd:_rspamd "$KEYS"
find "$KEYS" -type f -name '*.private' -exec chmod 600 {} +
find "$KEYS" -type d -exec chmod 700 {} +

exec /usr/bin/rspamd -f -u _rspamd -g _rspamd
