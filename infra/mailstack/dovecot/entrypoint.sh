#!/bin/sh
set -eu

envsubst '${DB_HOST} ${DB_PORT} ${DB_NAME} ${DB_USER} ${DB_PASSWORD}' \
    < /etc/dovecot/dovecot-sql.conf.ext.template > /etc/dovecot/dovecot-sql.conf.ext
chmod 600 /etc/dovecot/dovecot-sql.conf.ext
chown vmail:vmail /etc/dovecot/dovecot-sql.conf.ext

exec /usr/sbin/dovecot -F
