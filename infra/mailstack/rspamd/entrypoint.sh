#!/bin/sh
# DKIM keys live in /data/kitomail/dkim on the host, shared with the platform worker, which writes
# <domain>/<selector>.private as uid/gid 1000 (files 0640, folders 0750). rspamd joins that group so it
# can read new keys without anyone changing their owner. Started as root only for the group setup.
set -eu

KEYS=/var/lib/rspamd/dkim
KEYS_GID=${DKIM_KEYS_GID:-1000}

if ! getent group "$KEYS_GID" >/dev/null; then
    groupadd -g "$KEYS_GID" dkimkeys
fi
usermod -aG "$(getent group "$KEYS_GID" | cut -d: -f1)" _rspamd

exec /usr/bin/rspamd -f -u _rspamd -g _rspamd
