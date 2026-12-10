#!/bin/sh
set -eu

# Render config templates with real values from the environment (DB creds, hostname)
# so nothing sensitive lives baked into the image or in git.
# Only substitute our own placeholders — main.cf also contains Postfix's native
# $variable syntax (e.g. $mydomain, $smtpd_milters), which must NOT be touched here.
export POLICY_SERVICE="${POLICY_SERVICE:-inet:kitomail-policy:10040}"
VARS='${MAIL_HOSTNAME} ${DB_HOST} ${DB_PORT} ${DB_USER} ${DB_PASSWORD} ${DB_NAME} ${POLICY_SERVICE}'
envsubst "$VARS" < /etc/postfix/main.cf.template > /etc/postfix/main.cf
for f in /etc/postfix/pgsql/*.template; do
    out="${f%.template}"
    envsubst "$VARS" < "$f" > "$out"
done

postconf -M > /dev/null   # sanity-check master.cf parses
newaliases || true

exec /usr/sbin/postfix start-fg
