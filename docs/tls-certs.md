# Deploying the mail stack on Coolify (and its TLS certificate)

The mail stack (`docker-compose.yml`: Postfix, Dovecot, rspamd, OpenDKIM) runs as a Docker
Compose resource in Coolify, built from this repository. Mail host: `mail.kitomailer.com`.

## One-time server steps (before the first deploy)

1. **Database.** Postfix and Dovecot read `domains`, `mailboxes` and `aliases` from their own
   database, `kitomail_mail`, in the KitoMail Postgres instance. They do not share the platform's
   database because the platform has tables with the same names. Create it with a read-only role:

   ```sh
   # on the server, from a checkout of this repo; /root/kitomail-mail.env holds the same
   # DB_NAME, DB_USER and DB_PASSWORD as the mail stack's Coolify variables (chmod 600)
   sh infra/mailstack/server/setup-db.sh <kitomail-postgres-container> /root/kitomail-mail.env
   ```

   The platform database needs its two roles as well (API and workers):

   ```sh
   KITO_APP_PASSWORD=... KITO_WORKER_PASSWORD=... sh infra/postgres/setup-roles.sh <kitomail-postgres-container>
   ```

2. **Certificate.** Coolify's Traefik owns ports 80 and 443, so it issues the certificate:

   ```sh
   cp infra/mailstack/server/traefik-mail-cert.yaml /data/coolify/proxy/dynamic/kitomail-mail-cert.yaml
   # wait a minute for Let's Encrypt, then copy it where the mail containers read it
   sh infra/mailstack/server/extract-cert.sh      # writes /data/kitomail/certs/
   ```

   Renewal: Traefik renews about 30 days before expiry. A daily cron entry copies the new
   certificate and restarts Postfix and Dovecot when it changed:

   ```
   15 4 * * * sh /opt/kitomail/extract-cert.sh >> /var/log/kitomail-cert.log 2>&1
   ```

   (Copy `extract-cert.sh` to `/opt/kitomail/` so the cron entry does not depend on a checkout.)

## Coolify resource

- Type: Docker Compose, from this GitHub repository, compose file `docker-compose.yml`.
- No domain is assigned to any service: mail ports (25, 465, 587, 143, 993) are published directly.
- Environment variables: `DB_HOST` (the KitoMail Postgres container name; the stack joins the
  `coolify` network to reach it), `DB_PASSWORD`, and optionally
  `MAIL_HOSTNAME`, `DB_NAME`, `DB_USER`, `DB_PORT`, `DKIM_DOMAIN`, `DKIM_SELECTOR` (defaults are in
  the compose file).

## After the first deploy

The OpenDKIM container generates the DKIM key on first start and prints the public record in its
logs. Publish it as `kito1._domainkey.kitomailer.com` TXT. The key lives in the `dkim-keys` volume;
back that volume up, since losing it means publishing a new key.
