# Server operations (194.163.164.189)

Everything below lives in `/opt/kitomail/`, copied from `infra/mailstack/server/`. Copy again after changing a script.

| What | How | Log |
|---|---|---|
| Mail certificate | cron 04:15 runs `extract-cert.sh`: copies the renewed cert from Traefik, restarts Postfix and Dovecot when it changed | `/var/log/kitomail-cert.log` |
| Backups | cron 02:30 runs `backup.sh`: database (`pg_dump -Fc`), mailboxes, DKIM keys, webmail data into `/var/backups/kitomail`, 7 days kept. Then `offsite-backup.sh` sends an encrypted restic copy to Backblaze B2 (14 daily, 8 weekly, 12 monthly). Progress shows in the admin Overview (Backups card) | `/var/log/kitomail-backup.log` |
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

## Off-site backups (Backblaze B2)

Set up once:

1. In Backblaze B2 create a **private** bucket (e.g. `kitomail-backups`) and an application key that can only
   use that bucket (Read and Write).
2. On the server create `/opt/kitomail/offsite.env` (`chmod 600`):
   ```
   RESTIC_REPOSITORY=b2:kitomail-backups:kitomail
   RESTIC_PASSWORD=<long random value>
   B2_ACCOUNT_ID=<keyID>
   B2_ACCOUNT_KEY=<applicationKey>
   ```
   Keep `RESTIC_PASSWORD` in a password manager as well. The backups are encrypted with it: without it
   nothing can be restored, and B2 cannot help.
3. Run the first backup by hand: `sh /opt/kitomail/backup.sh >> /var/log/kitomail-backup.log 2>&1`.
   The admin Overview shows each step.

Restore from B2, on this server or a new one with Docker and the same `offsite.env`:

```sh
sh /opt/kitomail/offsite-restore.sh                     # list restore points
sh /opt/kitomail/offsite-restore.sh latest /root/restore
# /root/restore/src holds database/kitodatabase.dump, mail/, dkim/, webmail/; copy them back as above
```

Each Sunday the job also prunes old data and reads back 5% of the stored backups to check them.

## Unban an address

```sh
fail2ban-client set kitomail-dovecot unbanip 1.2.3.4   # or kitomail-postfix, sshd
```
