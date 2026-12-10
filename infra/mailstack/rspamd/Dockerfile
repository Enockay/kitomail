FROM rspamd/rspamd:latest

# The entrypoint fixes DKIM key ownership as root, then drops to _rspamd.
USER root

COPY local.d/ /etc/rspamd/local.d/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 11332 11334

ENTRYPOINT ["/entrypoint.sh"]
