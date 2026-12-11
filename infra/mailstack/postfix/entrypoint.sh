#!/bin/sh
set -eu

# Render config templates with real values from the environment (DB creds, hostname)
# so nothing sensitive lives baked into the image or in git.
# Only substitute our own placeholders — main.cf also contains Postfix's native
# $variable syntax (e.g. $mydomain, $smtpd_milters), which must NOT be touched here.
export POLICY_SERVICE="${POLICY_SERVICE:-inet:kitomail-policy:10040}"
# Email API delivery reports: mail to the bounce domain goes to the platform's bounce receiver.
export BOUNCE_DOMAIN="${BOUNCE_DOMAIN:-bounces.${MAIL_HOSTNAME#*.}}"
export BOUNCE_RECEIVER="${BOUNCE_RECEIVER:-[kitomail-bounces]:2525}"
VARS='${MAIL_HOSTNAME} ${DB_HOST} ${DB_PORT} ${DB_USER} ${DB_PASSWORD} ${DB_NAME} ${POLICY_SERVICE} ${BOUNCE_DOMAIN} ${BOUNCE_RECEIVER}'
envsubst "$VARS" < /etc/postfix/main.cf.template > /etc/postfix/main.cf
for f in /etc/postfix/pgsql/*.template; do
    out="${f%.template}"
    envsubst "$VARS" < "$f" > "$out"
done

# Only addresses the platform can have sent from are accepted for the bounce domain, so random addresses
# are refused during the SMTP conversation instead of bounced later (no backscatter).
domain_re=$(printf '%s' "$BOUNCE_DOMAIN" | sed 's/\./\\./g')
cat > /etc/postfix/bounce-recipients.regexp <<EOF
/^b\+[0-9a-f]{32}\.[0-9a-f]{12}@${domain_re}\$/ OK
/^(postmaster|abuse|fbl)@${domain_re}\$/ OK
EOF

postconf -M > /dev/null   # sanity-check master.cf parses
newaliases || true

exec /usr/sbin/postfix start-fg
