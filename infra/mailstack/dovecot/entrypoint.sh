#!/bin/sh
set -eu

envsubst '${DB_HOST} ${DB_PORT} ${DB_NAME} ${DB_USER} ${DB_PASSWORD}' \
    < /etc/dovecot/dovecot-sql.conf.ext.template > /etc/dovecot/dovecot-sql.conf.ext
chmod 600 /etc/dovecot/dovecot-sql.conf.ext
chown vmail:vmail /etc/dovecot/dovecot-sql.conf.ext

# Master user for the dashboard's inbox reader. No password means nobody can sign in as master.
: > /etc/dovecot/master-users
if [ -n "${IMAP_MASTER_PASSWORD:-}" ]; then
    hash=$(doveadm pw -s SHA512-CRYPT -p "$IMAP_MASTER_PASSWORD")
    printf '%s:%s\n' "${IMAP_MASTER_USER:-kitomail-api}" "$hash" > /etc/dovecot/master-users
fi
chmod 600 /etc/dovecot/master-users
chown dovecot:dovecot /etc/dovecot/master-users

exec /usr/sbin/dovecot -F
