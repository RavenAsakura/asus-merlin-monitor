#!/bin/sh
# Daily Pi-hole block list update (pihole -g) and its dashboard metrics. Runs on the router from cru (every day 03:30,
# see S99asus_exporter).
#
# Pi-hole's own schedule (/opt/etc/cron.d/pihole) never runs here: Entware's cron does not execute jobs on this
# router, the entries name a "pihole" user that does not exist, and /bin/bash is BusyBox (the pihole script needs
# GNU bash, /opt/bin/bash). So the script is started with /opt/bin/bash explicitly.
# gravity.sh refuses to run as root: it switches to the "pihole" user, which must exist (see below).
#   asus_pihole_gravity.sh            update the lists, then write the metrics
#   asus_pihole_gravity.sh --metrics  only write the metrics (age of the lists)
# /opt/share/pihole/polyfill: the package's setpriv (no native setpriv here), used by gravity.sh to drop to the
# "pihole" user (created via /jffs/configs/{passwd,group,shadow,gshadow}.add, UID 1000, no password, no shell).
PATH=/opt/bin:/opt/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/opt/share/pihole/polyfill
OUT=${ASUS_TEXTFILE_DIR:-/opt/var/lib/node_exporter/textfile}/asus_pihole.prom
DB=/opt/etc/pihole/gravity.db
LOG=/opt/var/log/pihole/pihole_updateGravity.log
LOCK=/tmp/asus_pihole_gravity.lock
[ -f "$DB" ] && [ -x /opt/bin/bash ] && [ -f /opt/bin/pihole ] || exit 0
mkdir "$LOCK" 2>/dev/null || exit 0
trap 'rm -rf "$LOCK" "$OUT.$$"' EXIT INT TERM

# Previous run result, kept when only the metrics are refreshed.
status=$(sed -n 's/^asus_router_pihole_gravity_last_run_status //p' "$OUT" 2>/dev/null)
ran=$(sed -n 's/^asus_router_pihole_gravity_last_run_timestamp_seconds //p' "$OUT" 2>/dev/null)
if [ "${1:-}" != "--metrics" ]; then
    ran=$(date +%s)
    # gravity.sh runs as "pihole" and must be able to write here: when it cannot, it still exits 0 and swaps in an
    # EMPTY database (seen 2026-12-03, blocking stopped). So: fix the ownership first, keep the current database, and
    # treat a run without domains, or with permission errors, as failed and put the previous database back.
    id pihole >/dev/null 2>&1 && chown -R pihole:pihole /opt/etc/pihole
    PREV=/opt/etc/pihole/gravity.db.asus-prev
    sqlite3 -cmd ".timeout 20000" "$DB" ".backup '$PREV'" 2>/dev/null || rm -f "$PREV"
    nice -n 19 /opt/bin/bash /opt/bin/pihole -g >"$LOG" 2>&1
    rc=$?
    count=$(sqlite3 -readonly "$DB" "select value from info where property='gravity_count';" 2>/dev/null)
    if [ "$rc" = 0 ] && [ "${count:-0}" -gt 1000 ] 2>/dev/null && \
            ! grep -qE "Permission denied|readonly database" "$LOG"; then
        status=1
    else
        status=0
        echo "asus_pihole_gravity: run failed (rc=$rc, domains=${count:-none})" >>"$LOG"
        if [ -f "$PREV" ]; then
            cp -p "$PREV" "$DB" && chown pihole:pihole "$DB" 2>/dev/null
            /opt/bin/bash /opt/bin/pihole reloadlists >/dev/null 2>&1
            echo "asus_pihole_gravity: previous database restored" >>"$LOG"
        fi
    fi
    rm -f "$PREV"
    # Version check shown in the Pi-hole web UI (its daily cron entry does not run either).
    nice -n 19 /opt/bin/bash /opt/bin/pihole updatechecker >/dev/null 2>&1
fi
updated=$(sqlite3 -readonly "$DB" "select value from info where property='updated';" 2>/dev/null)
{
    echo "# HELP asus_router_pihole_gravity_updated_timestamp_seconds Unix time the Pi-hole block lists (gravity) were last rebuilt."
    echo "# TYPE asus_router_pihole_gravity_updated_timestamp_seconds gauge"
    [ -n "$updated" ] && echo "asus_router_pihole_gravity_updated_timestamp_seconds $updated"
    if [ -n "$status" ]; then
        echo "# HELP asus_router_pihole_gravity_last_run_status 1 when the last weekly pihole -g run succeeded."
        echo "# TYPE asus_router_pihole_gravity_last_run_status gauge"
        echo "asus_router_pihole_gravity_last_run_status $status"
        echo "# HELP asus_router_pihole_gravity_last_run_timestamp_seconds Unix time of the last weekly pihole -g run."
        echo "# TYPE asus_router_pihole_gravity_last_run_timestamp_seconds gauge"
        echo "asus_router_pihole_gravity_last_run_timestamp_seconds $ran"
    fi
} > "$OUT.$$" && chmod 644 "$OUT.$$" && mv -f "$OUT.$$" "$OUT"
