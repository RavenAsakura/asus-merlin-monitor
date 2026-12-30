#!/bin/sh
# Clean power-off for the USB SSD, called from /jffs/scripts/services-stop (after Entware is stopped) on every
# graceful reboot or firmware upgrade. Swap off, stop whatever still holds the disk, unmount it, flush its cache and
# send SCSI STOP UNIT, which the USB bridge turns into an NVMe clean shutdown. Never blocks the shutdown: at most
# ~30 s, and if the disk stays busy it is left mounted for the firmware to handle as before.
# Firmware binaries only (/opt lives on this disk).  --dry-run: report what would be done, change nothing.
MNT=/tmp/mnt/asus
DEV=/dev/sda
LOG=/jffs/asus_ssd_safe_stop.log
DRY=0; [ "$1" = "--dry-run" ] && DRY=1
# Appends, so earlier shutdowns stay visible; /jffs is small flash, so the log is cut to its last 150 lines past 200.
if [ $DRY != 1 ]; then
  if [ -f "$LOG" ] && [ "$(wc -l < "$LOG")" -gt 200 ]; then tail -n 150 "$LOG" > "$LOG.tmp" && mv -f "$LOG.tmp" "$LOG"; fi
  exec >>"$LOG" 2>&1
fi
log() { echo "$(date '+%F %T') $*"; }
[ $DRY = 1 ] || log "--- run (uptime $(cut -d' ' -f1 /proc/uptime)s)"
holders() {
  for p in /proc/[0-9]*; do
    pid=${p#/proc/}; [ "$pid" = "$$" ] && continue
    if (readlink $p/cwd; readlink $p/exe; ls -l $p/fd 2>/dev/null | sed 's/.*-> //') 2>/dev/null | grep -qE "^$MNT(/|$)"; then
      echo "$pid"
    fi
  done
}
names() { for p in $1; do printf '%s(%s) ' "$p" "$(cat /proc/$p/comm 2>/dev/null)"; done; }
if ! grep -q " $MNT " /proc/mounts; then log "$MNT not mounted, nothing to do"; exit 0; fi
H=$(holders)
if [ $DRY = 1 ]; then
  log "dry run: mounted; swap on disk: $(grep -c "^$MNT/" /proc/swaps); holders now: $(names "$H")"
  log "dry run: would swapoff, stop holders, umount $MNT, sdparm sync + stop $DEV"
  exit 0
fi
log "start; holders: $(names "$H")"
for s in $(grep "^$MNT/" /proc/swaps | cut -d' ' -f1); do swapoff "$s" && log "swap off $s"; done
ok=0
for i in 1 2 3 4 5; do
  sync
  H=$(holders)
  if [ -n "$H" ]; then
    log "try $i stopping: $(names "$H")"
    kill $H 2>/dev/null; sleep 2
    H=$(holders); [ -n "$H" ] && { kill -9 $H 2>/dev/null; sleep 1; }
  fi
  if umount "$MNT" 2>/dev/null; then ok=1; log "unmounted (try $i)"; break; fi
  sleep 2
done
if [ $ok != 1 ]; then log "still busy, left mounted: $(names "$(holders)")"; exit 0; fi
sdparm --command=sync "$DEV" >/dev/null 2>&1 && log "cache flushed"
sdparm --command=stop "$DEV" >/dev/null 2>&1 && log "stop sent: clean shutdown" || log "stop command failed"
exit 0
