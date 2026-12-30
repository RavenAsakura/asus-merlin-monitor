#!/bin/sh
# Guest network isolation from the ROUTER itself (BusyBox ash, Asuswrt-Merlin).
#
# The firmware already blocks guest <-> LAN traffic (SDN_IA) and guest -> 10.0.0.2, but its SDN_FI chain accepts
# every other new connection from the guest bridge to the router: 192.168.52.1, 10.0.0.3 (Pi-hole) and the WAN
# address, i.e. Prometheus 9090, SSH 22, Grafana 3000, Pi-hole 8080, the speed test 9620, exporters, ASUS services.
# This chain lets guests reach the router only for DNS, DHCP, NTP, ping and IGMP; other new connections are dropped.
#
# Lives in /jffs/scripts (firewall-start runs before the USB disk is mounted at boot) and is called from
# /jffs/scripts/firewall-start, which Merlin runs after every firewall reload. Safe to run again: it rebuilds the
# chain and keeps a single jump at the top of INPUT.
#   asus_guest_firewall.sh          apply
#   asus_guest_firewall.sh --remove take it out (until the next firewall reload)
[ -f /jffs/asus-monitor.env ] && . /jffs/asus-monitor.env   # GUEST_IF (written by deploy/deploy.sh from config.env)
IF=${GUEST_IF:-br57}
CH=ASUS_GUEST_IN

while iptables -D INPUT -i "$IF" -j "$CH" 2>/dev/null; do :; done
if [ "${1:-}" = "--remove" ]; then
    iptables -F "$CH" 2>/dev/null; iptables -X "$CH" 2>/dev/null
    logger -t asus_guest_firewall "guest network $IF: router access rule removed"
    exit 0
fi

iptables -N "$CH" 2>/dev/null || iptables -F "$CH"
iptables -A "$CH" -m state --state RELATED,ESTABLISHED -j RETURN
iptables -A "$CH" -p udp -m multiport --dports 53,67,68,123 -j RETURN
iptables -A "$CH" -p tcp --dport 53 -j RETURN
iptables -A "$CH" -p icmp -j RETURN
iptables -A "$CH" -p igmp -j RETURN
iptables -A "$CH" -j DROP
iptables -I INPUT 1 -i "$IF" -j "$CH"
logger -t asus_guest_firewall "guest network $IF: router reachable only for DNS, DHCP, NTP, ping"
