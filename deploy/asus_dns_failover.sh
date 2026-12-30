#!/bin/sh
# DNS failover for Pi-hole (asus-monitor).
#
# Addresses come from the router and from /jffs/asus-monitor.env (written by deploy/deploy.sh from config.env):
#   router LAN address = nvram lan_ipaddr, PIHOLE_IP = Pi-hole's own address on br0, GUEST_IF / GUEST_IP = guest
#   network bridge and the router's address on it (optional). The comments below use the example network
#   10.0.0.0/24: router 10.0.0.2, Pi-hole 10.0.0.3, guest network br57 with the router at 192.168.52.1.
#
# DNSFilter (global mode, custom server 10.0.0.3) sends every DNS query of the LAN (br0) and the guest network (br57)
# to Pi-hole, which runs from the USB disk. When Pi-hole stops (USB disk removed or broken, Entware not started,
# pihole-FTL crashed) nobody answers on 10.0.0.3 and every device loses name resolution.
#
# Checks (cron, every minute): a free one every minute (pihole-FTL process running and 10.0.0.3 on br0: catches the
# USB disk removed, Pi-hole stopped or the address lost, with no DNS query and nothing written) and a real DNS query
# every 3 minutes (480 a day). The query asks Pi-hole for a new random name (chk<random>.example.com), so the answer
# cannot come from Pi-hole's cache: it must travel Pi-hole -> stubby -> Quad9 and back. Any real answer (name found,
# NODATA or NXDOMAIN) means the whole chain works; no answer within 5 s, SERVFAIL or REFUSED is a failure. A cached
# name (dns.google until 2026-12-13) missed the outage of 2026-12-13, when Pi-hole ran but stubby got no replies.
# The query is built by hand and sent over TCP with BusyBox nc (the firmware has no dig and its nslookup cannot tell
# NXDOMAIN from "no answer"). After a failed query, and while the failover is on, it runs every minute.
# Every command that could hang (pidof, ip, the query) has a time limit, and a run stuck for more than 3 minutes no
# longer blocks the next ones (2026-12-13: the checks stopped silently for 1 h 40 min, probably a hung run holding
# the lock).
# After 2 failed checks in a row it puts 4 rules at the top of the DNSFILTER chain that send DNS to the router's own dnsmasq instead (br0 -> 10.0.0.2, br57 -> 192.168.52.1; both
# forward to 8.8.8.8 from /tmp/resolv.dnsmasq and do not need the USB disk). After 2 good checks in a row the rules
# are removed and DNS goes back to Pi-hole. Only the rules this script adds are touched (they carry -p udp / -p tcp,
# the firmware's DNSFILTER rules do not). Nothing is written to /jffs at run time.
#
# Lives in /jffs/scripts so it also works without the USB disk. The cron job is registered from
# /jffs/scripts/services-start at boot; /jffs/scripts/firewall-start runs "reapply" (a firewall reload rebuilds
# DNSFILTER and drops the rules). State: /tmp/asus_dns_failover.state.
#
# Usage: asus_dns_failover.sh check | status | probe | on | off | reapply | remove
#   probe     send one real DNS query and print the result (changes nothing)
#   on / off  force the failover (on: before unplugging the USB disk; check turns it off once Pi-hole answers)
#   remove    remove the rules and the cron job (uninstall: then delete the lines in services-start/firewall-start)
PATH=/sbin:/bin:/usr/sbin:/usr/bin
[ -f /jffs/asus-monitor.env ] && . /jffs/asus-monitor.env
LAN_IP=$(nvram get lan_ipaddr)
LAN_PREFIX=$(nvram get lan_netmask | awk -F. '{n = 0; for (i = 1; i <= 4; i++) { x = $i; while (x > 0) { n += x % 2; x = int(x / 2) } } print n}')
PIHOLE=${ASUS_DNS_FAILOVER_PIHOLE:-${PIHOLE_IP:-}}   # ASUS_DNS_FAILOVER_PIHOLE: override only to test the failover
if [ -z "$PIHOLE" ] || [ -z "$LAN_IP" ]; then
    echo "asus_dns_failover: PIHOLE_IP is not set in /jffs/asus-monitor.env (or nvram lan_ipaddr is empty)" >&2
    exit 64
fi
GUEST_IF=${GUEST_IF:-br57}
PROBE_SERVER=${ASUS_DNS_FAILOVER_PROBE_SERVER:-$PIHOLE}          # override only to test the query
PROBE_DOMAIN=${ASUS_DNS_FAILOVER_PROBE_DOMAIN:-example.com}      # random names under it (dnssec-failed.org = SERVFAIL test)
FAILS_ON=2
OKS_OFF=2
PROBE_WAIT=5            # seconds to wait for the answer
PROBE_EVERY_MIN=3       # real DNS query every N minutes while Pi-hole looks healthy
STUCK_AFTER=180         # a run holding the lock longer than this is considered hung
RULES="br0:$LAN_IP${GUEST_IP:+ $GUEST_IF:$GUEST_IP}"   # interface:router address that answers DNS in failover
RUN=${ASUS_DNS_FAILOVER_RUN:-/tmp}                               # override only to test (state and locks)
# ASUS_DNS_FAILOVER_DRYRUN=1: test the decisions without touching the firewall (rules/conntrack are skipped).
STATE=$RUN/asus_dns_failover.state
LOCK=$RUN/asus_dns_failover.lock
JOB=asus_dns_failover
TAG=asus_dns_failover${ASUS_DNS_FAILOVER_DRYRUN:+_TEST}   # dry runs are logged apart

# Pi-hole's address (10.0.0.3) is added by S64extra-ip on the USB disk and removed when Entware stops. Without it a
# LAN device that asks 10.0.0.3 directly gets no ARP answer and never reaches the DNAT rules: keep it on br0 while the
# failover is on (it stays afterwards; Pi-hole uses the same address).
# Runs a command with a time limit (seconds): its exit status, or 124 after killing it.
run_t() {
    t=$(( $1 * 5 )); shift
    "$@" &
    rp=$!
    while kill -0 "$rp" 2>/dev/null; do
        if [ "$t" -le 0 ]; then
            kill -9 "$rp" 2>/dev/null
            return 124
        fi
        usleep 200000
        t=$((t - 1))
    done
    wait "$rp"
}

has_pihole_addr() {
    ip -4 addr show br0 2>/dev/null | grep -q " $PIHOLE/"
}

pihole_addr() {
    [ -n "${ASUS_DNS_FAILOVER_PIHOLE:-}" ] && return 0
    run_t 5 has_pihole_addr && return 0
    ip addr add "$PIHOLE/${LAN_PREFIX:-24}" dev br0 label br0:pihole 2>/dev/null \
        && logger -t "$TAG" "added $PIHOLE to br0 so devices that use it directly still get answers"
}

rules_add() {
    [ -n "${ASUS_DNS_FAILOVER_DRYRUN:-}" ] && return 0     # test: state machine only, firewall untouched
    pihole_addr
    for r in $RULES; do
        for p in udp tcp; do
            iptables -t nat -C DNSFILTER -i "${r%%:*}" -p $p -j DNAT --to-destination "${r#*:}" 2>/dev/null \
                || iptables -t nat -I DNSFILTER 1 -i "${r%%:*}" -p $p -j DNAT --to-destination "${r#*:}"
        done
    done
}

rules_del() {
    [ -n "${ASUS_DNS_FAILOVER_DRYRUN:-}" ] && return 0
    for r in $RULES; do
        for p in udp tcp; do
            while iptables -t nat -D DNSFILTER -i "${r%%:*}" -p $p -j DNAT --to-destination "${r#*:}" 2>/dev/null; do :; done
        done
    done
}

rules_present() {
    [ -n "${ASUS_DNS_FAILOVER_DRYRUN:-}" ] && return 0
    iptables -t nat -C DNSFILTER -i br0 -p udp -j DNAT --to-destination "$LAN_IP" 2>/dev/null
}

# DNS lookups already tracked by conntrack keep their old destination: forget them so devices switch at once.
flush_dns_flows() {
    [ -n "${ASUS_DNS_FAILOVER_DRYRUN:-}" ] && return 0
    conntrack -D -p udp --dport 53 >/dev/null 2>&1
    conntrack -D -p tcp --dport 53 >/dev/null 2>&1
}

# 0 when pihole-FTL runs and its address is on br0 (no query, nothing written); 1 when one of them is missing;
# 2 when the check itself did not finish in time (unknown: the caller sends a real query instead).
alive() {
    [ -z "${ASUS_DNS_FAILOVER_PIHOLE:-}" ] || return 1      # test override: behave as if Pi-hole were gone
    run_t 5 pidof pihole-FTL >/dev/null 2>&1
    case $? in 0) ;; 124) return 2 ;; *) return 1 ;; esac
    run_t 5 has_pihole_addr
    case $? in 0) return 0 ;; 124) return 2 ;; *) return 1 ;; esac
}

oct() { printf '\\%03o' "$1"; }

# Sends one DNS query (type A, recursion desired, id 0x1234) for a new random name over TCP and prints the reply's
# first 6 bytes in hex: length (2), id (2), flags (2). Empty when nothing came back.
query_raw() {
    l=${#PROBE_LABEL}
    d=""
    for part in $(echo "$PROBE_DOMAIN" | tr '.' ' '); do d="$d$(oct ${#part})$part"; done
    msg="\\022\\064\\001\\000\\000\\001\\000\\000\\000\\000\\000\\000$(oct "$l")$PROBE_LABEL$d\\000\\000\\001\\000\\001"
    size=$(( 12 + 1 + l + ${#PROBE_DOMAIN} + 1 + 1 + 4 ))
    { printf "$(oct $((size / 256)))$(oct $((size % 256)))$msg"; sleep "$PROBE_WAIT"; } \
        | nc -w 3 "$PROBE_SERVER" 53 2>/dev/null | head -c 6 | hexdump -v -e '1/1 "%02x"'
}

# 0 when Pi-hole answered the random name through its upstream (NOERROR or NXDOMAIN); 1 otherwise. Sets PROBE_WHY.
probe() {
    # Written to a file, not read with $(...): after a time-out a leftover nc would keep $(...) waiting.
    reply=$RUN/asus_dns_failover.reply
    : > "$reply"
    u=$(cat /proc/sys/kernel/random/uuid 2>/dev/null) || u=$(date +%s)
    PROBE_LABEL="chk$(echo "$u" | tr -d '-' | cut -c1-12)"
    run_t $((PROBE_WAIT + 5)) query_raw > "$reply"
    out=$(cat "$reply" 2>/dev/null)
    case "$out" in
        ????1234*) ;;
        "") PROBE_WHY="no answer in ${PROBE_WAIT} s"; return 1 ;;
        *) PROBE_WHY="unexpected reply $out"; return 1 ;;
    esac
    rcode=$(( 0x${out#????????} & 15 ))
    case $rcode in
        0|3) PROBE_WHY="rcode $rcode"; return 0 ;;
        2) PROBE_WHY="SERVFAIL"; return 1 ;;
        5) PROBE_WHY="REFUSED"; return 1 ;;
        *) PROBE_WHY="rcode $rcode"; return 1 ;;
    esac
}

read_state() {
    active=0 fails=0 oks=0 since=0 last=0
    [ -f "$STATE" ] && read -r active fails oks since last < "$STATE"
    : "${active:=0}" "${fails:=0}" "${oks:=0}" "${since:=0}" "${last:=0}"
}

write_state() {
    echo "$active $fails $oks $since $(date +%s)" > "$STATE.tmp" && mv -f "$STATE.tmp" "$STATE"
}

turn_on() {
    rules_add
    flush_dns_flows
    active=1
    since=$(date +%s)
    logger -t "$TAG" "Pi-hole ($PIHOLE) not answering: DNS failover ON ($RULES, upstream 8.8.8.8). $1"
}

turn_off() {
    rules_del
    flush_dns_flows
    active=0
    since=$(date +%s)
    logger -t "$TAG" "Pi-hole ($PIHOLE) answering again: DNS failover OFF, DNS back to Pi-hole. $1"
}

# One run at a time. A run that keeps the lock for more than STUCK_AFTER seconds is hung (it would block every later
# check, as on 2026-12-13): then the checks go on under a second lock, so at most one extra run exists at a time.
exec 9> "$LOCK"
if flock -n 9; then
    date +%s > "$LOCK.started"
    rm -f "$LOCK.stuck"
else
    started=$(cat "$LOCK.started" 2>/dev/null || echo 0)
    [ $(( $(date +%s) - started )) -lt "$STUCK_AFTER" ] && exit 0
    exec 8> "$LOCK.2"
    flock -n 8 || exit 0
    [ -f "$LOCK.stuck" ] || { : > "$LOCK.stuck"; logger -t "$TAG" "previous check hung since $(date -d @"$started" +%H:%M 2>/dev/null || echo "$started"); checking anyway"; }
fi
read_state

case "${1:-check}" in
    check)
        minute=$(( $(date +%s) / 60 ))
        dead=0 why=""
        alive; a=$?
        if [ "$a" = 1 ]; then
            ok=1; dead=1; why="pihole-FTL or $PIHOLE missing"   # failed, no need to ask
        elif [ "$a" = 2 ] || [ "$active" = 1 ] || [ "$fails" -gt 0 ] || [ $((minute % PROBE_EVERY_MIN)) -eq 0 ]; then
            probe; ok=$?; why="query: $PROBE_WHY"
            [ "$a" = 2 ] && why="$why, process check timed out"
        else
            ok=0                                       # alive, and no DNS query due this minute
        fi
        if [ "$ok" = 0 ]; then
            oks=$((oks + 1)); fails=0
        else
            fails=$((fails + 1)); oks=0
            # Pi-hole not running (boot before the USB disk mounts, disk unplugged, crash): certain, switch at
            # once instead of waiting for a second check (boot left the LAN ~3 min without DNS).
            [ "$dead" = 1 ] && [ "$fails" -lt "$FAILS_ON" ] && fails=$FAILS_ON
        fi
        if [ "$active" = 0 ] && [ "$fails" -ge "$FAILS_ON" ]; then
            turn_on "($fails failed checks; $why)"
        elif [ "$active" = 1 ] && [ "$oks" -ge "$OKS_OFF" ]; then
            turn_off "($oks good checks)"
        elif [ "$active" = 0 ] && [ "$ok" != 0 ]; then
            logger -t "$TAG" "check failed ($why), failover after $FAILS_ON in a row"
        elif [ "$active" = 1 ]; then
            pihole_addr
            rules_present || { rules_add; flush_dns_flows; logger -t "$TAG" "failover rules restored after a firewall reload"; }
        fi
        write_state
        ;;
    on)
        fails=$FAILS_ON; oks=0
        [ "$active" = 1 ] && rules_add || turn_on "(forced)"
        write_state
        ;;
    off)
        fails=0; oks=$OKS_OFF
        turn_off "(forced)"
        write_state
        ;;
    reapply)
        [ "$active" = 1 ] && rules_add && flush_dns_flows
        ;;
    remove)
        rules_del
        flush_dns_flows
        cru d "$JOB" 2>/dev/null
        rm -f "$STATE"
        logger -t "$TAG" "DNS failover removed"
        ;;
    probe)
        probe; rc=$?
        echo "server=$PROBE_SERVER name=$PROBE_LABEL.$PROBE_DOMAIN result=$([ $rc = 0 ] && echo ok || echo FAIL) ($PROBE_WHY)"
        exit $rc
        ;;
    status)
        echo "active=$active fails=$fails oks=$oks since=$since last_check=$last"
        iptables -t nat -S DNSFILTER
        cru l | grep "#$JOB#"
        ;;
    *)
        echo "usage: $0 check|status|probe|on|off|reapply|remove" >&2
        exit 2
        ;;
esac
