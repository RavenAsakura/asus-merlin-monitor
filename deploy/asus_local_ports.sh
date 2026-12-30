#!/bin/sh
# Ports used only inside the router whose program cannot be told to listen on 127.0.0.1 only: connections from any
# other interface (LAN, guest, WAN) are dropped. Today: 9618 (pihole-exporter-nbx3, scraped by Prometheus at
# 127.0.0.1:9618; the binary only accepts EXPORTER_PORT and always listens on 0.0.0.0).
# Lives in /jffs/scripts and is called from /jffs/scripts/firewall-start (Merlin runs it after every firewall
# reload). Safe to run again.   asus_local_ports.sh [--remove]
PORTS=${ASUS_LOCAL_PORTS:-9618}
for p in $PORTS; do
    while iptables -D INPUT ! -i lo -p tcp --dport "$p" -j DROP 2>/dev/null; do :; done
    [ "${1:-}" = "--remove" ] || iptables -I INPUT 1 ! -i lo -p tcp --dport "$p" -j DROP
done
[ "${1:-}" = "--remove" ] && logger -t asus_local_ports "local-only ports rule removed ($PORTS)" \
                          || logger -t asus_local_ports "ports $PORTS reachable from the router itself only"
