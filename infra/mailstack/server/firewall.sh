#!/bin/sh
# Docker-published ports skip ufw, so block them in Docker's own DOCKER-USER chain.
# Port 5237 is Coolify's public proxy for Kitodatabase: nothing outside the server should reach it.
# Run at boot (kitomail-firewall.service) and safe to run again.
set -eu
IFACE="${IFACE:-eth0}"
for port in 5237; do
    for ipt in iptables ip6tables; do
        $ipt -C DOCKER-USER -i "$IFACE" -p tcp -m conntrack --ctorigdstport "$port" -j DROP 2>/dev/null ||
            $ipt -I DOCKER-USER -i "$IFACE" -p tcp -m conntrack --ctorigdstport "$port" -j DROP
    done
done
echo "Blocked from outside: 5237"
