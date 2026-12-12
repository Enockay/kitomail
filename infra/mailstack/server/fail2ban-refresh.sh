#!/bin/sh
# fail2ban reads the Docker log files that existed when it started. A redeploy makes new containers with new
# log files, so reload the mail jails when the set of log files changes. Run from cron every 5 minutes.
STATE=/var/lib/kitomail-f2b-logs
NOW=$(ls /var/lib/docker/containers/*/*-json.log 2>/dev/null | md5sum)
[ "$NOW" = "$(cat "$STATE" 2>/dev/null)" ] && exit 0
fail2ban-client reload kitomail-dovecot >/dev/null && fail2ban-client reload kitomail-postfix >/dev/null && echo "$NOW" > "$STATE"
