#!/bin/sh
# Daily rotation of the Pi-hole/dnsmasq query log (runs ON THE ROUTER via cru).
# copytruncate: pihole-FTL keeps its file descriptor (opened with O_APPEND), so the
# file is compressed and then emptied in place, never moved. Bytes written while
# gzip runs are appended to the archive just before truncating, so the loss window
# is the few milliseconds between that tail and the truncate.
#
# Usage: pihole_logrotate.sh [ARCHIVE]
#   no argument: rotate into pihole.log.1.gz .. pihole.log.$KEEP.gz next to the log
#   ARCHIVE:     write this one archive instead (used once for the initial cleanup)
PATH=/bin:/sbin:/usr/bin:/usr/sbin:/opt/bin:/opt/sbin
LOG=${PIHOLE_LOG:-/opt/var/log/pihole/pihole.log}
KEEP=${PIHOLE_LOG_KEEP:-7}
LOCK=/opt/var/run/pihole_logrotate.lock

# pihole-exporter logs one "Scrape completed" line a minute and is never rotated (6 MB since September): above 1 MB
# keep its last 2000 lines (~35 days). It writes with O_APPEND, so trimming the file in place is safe.
EXP_LOG=${PIHOLE_EXPORTER_LOG:-/opt/var/log/pihole-exporter-nbx3.log}
if [ -f "$EXP_LOG" ] && [ "$(wc -c < "$EXP_LOG")" -gt "${PIHOLE_EXPORTER_LOG_MAX:-1048576}" ]; then
    before=$(wc -c < "$EXP_LOG")
    tail -n 2000 "$EXP_LOG" > "$EXP_LOG.tmp" && cat "$EXP_LOG.tmp" > "$EXP_LOG"
    rm -f "$EXP_LOG.tmp"
    echo "pihole_logrotate: $EXP_LOG $before -> $(wc -c < "$EXP_LOG") bytes"
fi

[ -s "$LOG" ] || exit 0
mkdir "$LOCK" 2>/dev/null || { echo "pihole_logrotate: already running" >&2; exit 1; }
trap 'rmdir "$LOCK"' EXIT

if [ -n "$1" ]; then
    OUT=$1
else
    OUT=$LOG.1.gz
    i=$KEEP
    rm -f "$LOG.$KEEP.gz"
    while [ "$i" -gt 1 ]; do
        p=$((i - 1))
        [ -f "$LOG.$p.gz" ] && mv "$LOG.$p.gz" "$LOG.$i.gz"
        i=$p
    done
fi
TMP=$OUT.tmp

SIZE=$(wc -c < "$LOG")
head -c "$SIZE" "$LOG" | nice -n 19 gzip -6 > "$TMP" || { rm -f "$TMP"; exit 1; }
# A gzip file may hold several members; zcat reads them as one stream.
tail -c +$((SIZE + 1)) "$LOG" | gzip -1 >> "$TMP" && : > "$LOG" || { rm -f "$TMP"; exit 1; }
chmod 640 "$TMP"
mv "$TMP" "$OUT"
echo "pihole_logrotate: $SIZE bytes -> $OUT ($(wc -c < "$OUT") bytes)"
