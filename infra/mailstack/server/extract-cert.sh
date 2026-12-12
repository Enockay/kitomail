#!/bin/sh
# Copy the mail host certificate out of Traefik's acme.json into the mail stack's certs folder,
# and restart Postfix and Dovecot when it changed. Run from cron daily (Traefik renews ~30 days early).
#
# Usage: sh extract-cert.sh [hostname] [acme.json] [certs dir]
set -eu

HOST="${1:-mail.kitomailer.com}"
ACME="${2:-/data/coolify/proxy/acme.json}"
OUT="${3:-/data/kitomail/certs}"

mkdir -p "$OUT"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

python3 - "$ACME" "$HOST" "$TMP" <<'PY'
import base64, json, sys
acme, host, tmp = sys.argv[1:]
for resolver in json.load(open(acme)).values():
    for c in resolver.get("Certificates") or []:
        if c["domain"]["main"] == host:
            open(f"{tmp}/fullchain.pem", "wb").write(base64.b64decode(c["certificate"]))
            open(f"{tmp}/privkey.pem", "wb").write(base64.b64decode(c["key"]))
            sys.exit(0)
sys.exit(f"No certificate for {host} in {acme} yet")
PY

if cmp -s "$TMP/fullchain.pem" "$OUT/fullchain.pem" 2>/dev/null; then
    echo "Certificate unchanged."
    exit 0
fi

install -m 644 "$TMP/fullchain.pem" "$OUT/fullchain.pem"
install -m 600 "$TMP/privkey.pem" "$OUT/privkey.pem"
echo "Certificate updated for $HOST."

# Restart the Coolify-managed mail containers so they load the new certificate.
for svc in postfix dovecot; do
    ids=$(docker ps -q --filter "label=com.docker.compose.service=$svc")
    [ -n "$ids" ] && docker restart $ids >/dev/null && echo "Restarted $svc."
done
exit 0
