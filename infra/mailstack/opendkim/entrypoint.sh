#!/bin/sh
set -eu

: "${DKIM_DOMAIN:?DKIM_DOMAIN env var required}"
: "${DKIM_SELECTOR:?DKIM_SELECTOR env var required}"

KEY_DIR="/etc/opendkim/keys/${DKIM_DOMAIN}"
mkdir -p "${KEY_DIR}"

if [ ! -f "${KEY_DIR}/${DKIM_SELECTOR}.private" ]; then
    echo "Generating DKIM keypair for ${DKIM_DOMAIN} (selector: ${DKIM_SELECTOR})"
    opendkim-genkey -b 2048 -d "${DKIM_DOMAIN}" -s "${DKIM_SELECTOR}" -D "${KEY_DIR}"
fi
chown -R opendkim:opendkim /etc/opendkim/keys
chmod 600 "${KEY_DIR}/${DKIM_SELECTOR}.private"

envsubst '${DKIM_DOMAIN} ${DKIM_SELECTOR}' < /etc/opendkim/opendkim.conf.template > /etc/opendkim/opendkim.conf
envsubst '${DKIM_DOMAIN} ${DKIM_SELECTOR}' < /etc/opendkim/KeyTable.template > /etc/opendkim/KeyTable
envsubst '${DKIM_DOMAIN} ${DKIM_SELECTOR}' < /etc/opendkim/SigningTable.template > /etc/opendkim/SigningTable

echo "== DKIM public key (add this as a TXT record) =="
cat "${KEY_DIR}/${DKIM_SELECTOR}.txt"
echo "================================================="

exec /usr/sbin/opendkim -f -x /etc/opendkim/opendkim.conf
