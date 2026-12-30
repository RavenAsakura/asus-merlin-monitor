#!/bin/sh
# Guest network (br57) isolated from the router and the main network, keeping DNS, DHCP and Internet.
#   Main network: already isolated by the firmware (FORWARD only lets br57 out to the WAN, SDN_FF; the rest is DROP).
#   Router itself (192.168.52.1, 10.0.0.3, 10.0.0.2, WAN IP): new connections from guests are allowed only for
#     DNS (udp/tcp 53; DNSFILTER redirects guest DNS to Pi-hole at 10.0.0.3, or to 192.168.52.1 in DNS failover),
#     DHCP (67/68), NTP (123), ping (icmp) and IGMP (multicast membership). Everything else is dropped: SSH, Grafana,
#     Pi-hole web, the speed test, exporters and the ASUS services. Unicast drops are logged (prefix GUEST-BLOCK,
#     at most 6 a minute) so a guest device that needs something legitimate shows up in the syslog.
#   Internet (FORWARD) is not touched.
# Own chain, entered first from INPUT for new guest connections. Lives in /jffs/scripts, called from
# /jffs/scripts/firewall-start (Merlin runs it after every firewall reload). Safe to run again.
#   asus_guest_block.sh [--remove]      (2026-12-14, requested by the user)
PATH=/sbin:/bin:/usr/sbin:/usr/bin
[ -f /jffs/asus-monitor.env ] && . /jffs/asus-monitor.env   # GUEST_IF (written by deploy/deploy.sh from config.env)
IF=${ASUS_GUEST_IF:-${GUEST_IF:-br57}}
C=ASUS_GUEST_BLOCK

while iptables -D INPUT -i "$IF" -m state --state NEW -j "$C" 2>/dev/null; do :; done
iptables -F "$C" 2>/dev/null && iptables -X "$C" 2>/dev/null
if [ "${1:-}" = "--remove" ]; then
    logger -t asus_guest_block "guest block removed"
    exit 0
fi
iptables -N "$C"
iptables -A "$C" -p udp --dport 53 -j RETURN
iptables -A "$C" -p tcp --dport 53 -j RETURN
iptables -A "$C" -p udp -m multiport --dports 67,68,123 -j RETURN
iptables -A "$C" -p icmp -j RETURN
iptables -A "$C" -p igmp -j RETURN
iptables -A "$C" -m addrtype ! --dst-type UNICAST -j DROP 2>/dev/null   # mDNS/SSDP noise: dropped, not logged
iptables -A "$C" -m limit --limit 6/min --limit-burst 10 -j LOG --log-prefix "GUEST-BLOCK " --log-level 6
iptables -A "$C" -j DROP
iptables -I INPUT 1 -i "$IF" -m state --state NEW -j "$C"
logger -t asus_guest_block "guests ($IF): router reachable for DNS, DHCP, NTP, ping only; main network isolated"
