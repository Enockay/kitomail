# TLS certificates for the mail stack

Postfix (STARTTLS on 587/465) and Dovecot (IMAPS 993) both read their cert/key from
`infra/mailstack/certs/fullchain.pem` and `infra/mailstack/certs/privkey.pem`
(mounted read-only into both containers — see `docker-compose.yml`). That directory
is gitignored; certs never go into the repo.

Decision: reuse the cert Coolify's Traefik already issues, rather than running a
second Let's Encrypt client. Steps:

1. In Coolify, create a minimal resource (or add a domain to an existing one) for
   `mail.kynetraai.com` so Traefik requests and renews a Let's Encrypt cert for it via
   the HTTP-01 challenge it already owns on port 80.
2. On the server, find where Coolify stores that cert. Typical location is under
   `/data/coolify/proxy/certs/` or inside the Traefik container's ACME storage
   (`acme.json`) — check `docker inspect <traefik-container>` for the mounted certs
   volume, since the exact path varies by Coolify version.
3. Copy (or symlink) the resulting `fullchain.pem` / `privkey.pem` into
   `infra/mailstack/certs/` on the server before the mail stack's first deploy.
4. Let's Encrypt certs renew ~every 60 days. Until this handoff is automated, that
   copy step needs to be repeated after each Traefik renewal, or the mail containers
   restarted to pick up an updated volume mount if it's shared directly.

Open item: once we know exactly where your Coolify version stores the ACME cert on
disk, this can become a one-line bind mount straight from Traefik's cert path instead
of a manual copy — worth revisiting once we can see the server.
