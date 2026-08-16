FROM debian:12-slim

RUN apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        opendkim opendkim-tools gettext-base openssl \
    && rm -rf /var/lib/apt/lists/*

COPY opendkim.conf.template /etc/opendkim/opendkim.conf.template
COPY KeyTable.template /etc/opendkim/KeyTable.template
COPY SigningTable.template /etc/opendkim/SigningTable.template
COPY TrustedHosts /etc/opendkim/TrustedHosts
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8891

ENTRYPOINT ["/entrypoint.sh"]
