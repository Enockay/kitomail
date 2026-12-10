# Server operations (194.163.164.189)

Everything below lives in `/opt/kitomail/`, copied from `infra/mailstack/server/`. Copy again after changing a script.

| What | How | Log |
|---|---|---|
| Mail certificate | cron 04:15 runs `extract-cert.sh`: copies the renewed cert from Traefik, restarts Postfix and Dovecot when it changed | `/var/log/kitomail-cert.log` |
| Backups | cron 02:30 runs `backup.sh`: database (`pg_dump -Fc`), mailboxes, DKIM keys, webmail data into `/var/backups/kitomail`, 7 days kept | `/var/log/kitomail-backup.log` |
| Kitodatabase port 5237 | `kitomail-firewall.service` runs `firewall.sh` at boot: drops outside traffic to 5237 in Docker's `DOCKER-USER` chain | `systemctl status kitomail-firewall` |
| Password guessing | fail2ban jails `sshd`, `kitomail-dovecot`, `kitomail-postfix` (files in `infra/mailstack/server/fail2ban/`); mail bans go in `DOCKER-USER` | `fail2ban-client status <jail>` |
| New mail containers after a redeploy | cron every 5 min runs `fail2ban-refresh.sh`, which reloads the mail jails when Docker log files change | `/var/log/kitomail-f2b.log` |

Why not ufw: every app here publishes its ports through Docker, which goes around ufw. The only port the host
itself listens on is SSH (22), which the `sshd` fail2ban jail covers. Blocking goes in `DOCKER-USER` instead.

## Restore

```sh
# Database (into an empty database)
docker exec -i tpekl4rkwdq5jpsh8j7os3ad pg_restore -U Kito -d Kitodatabase --clean --if-exists < /var/backups/kitomail/db-DATE.dump
# Mailboxes: stop dovecot, then unpack into the mail-data volume
tar -xzf /var/backups/kitomail/mail-DATE.tar.gz -C /var/lib/docker/volumes/<resource>_mail-data/_data
# DKIM keys
tar -xzf /var/backups/kitomail/dkim-DATE.tar.gz -C /data/kitomail
```

Still to do: copy `/var/backups/kitomail` off the server every night (object storage or another machine).
A backup on the same disk does not survive losing the server.

## Unban an address

```sh
fail2ban-client set kitomail-dovecot unbanip 1.2.3.4   # or kitomail-postfix, sshd
```
