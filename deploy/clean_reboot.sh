#!/bin/sh
# Controlled reboot: stop Entware, unmount the USB SSD, send it SCSI STOP (NVMe clean shutdown via the bridge), reboot.
# Aborts (and restarts everything) if the SSD cannot be unmounted. Uses firmware binaries only.
MNT=/tmp/mnt/asus
LOG=/tmp/clean_reboot.log
exec >"$LOG" 2>&1
log() { echo "$(date '+%T') $*"; }
holders() {
  for p in /proc/[0-9]*; do
    pid=${p#/proc/}; [ "$pid" = "$$" ] && continue
    if (readlink $p/cwd; readlink $p/exe; ls -l $p/fd 2>/dev/null | sed 's/.*-> //') 2>/dev/null | grep -qE "^$MNT|^/tmp/opt"; then echo "$pid"; fi
  done
}
log "before: $(/opt/sbin/smartctl -A -d sntrealtek /dev/sda | grep -E 'Power Cycles|Unsafe' | tr -s ' ' | tr '\n' ' ')"
log "stopping Entware services"
/opt/etc/init.d/rc.unslung stop
/jffs/addons/amtm/routerdate save
sync
swapoff "$MNT/myswap.swp" && log "swap off"
ok=0
for i in 1 2 3 4 5 6; do
  sync
  H=$(holders)
  if [ -n "$H" ]; then
    log "try $i holders: $(for p in $H; do printf '%s(%s) ' $p "$(cat /proc/$p/comm 2>/dev/null)"; done)"
    kill $H 2>/dev/null; sleep 3; H=$(holders); [ -n "$H" ] && kill -9 $H 2>/dev/null; sleep 1
  fi
  if umount "$MNT"; then ok=1; log "unmounted on try $i"; break; fi
  sleep 2
done
if [ "$ok" != 1 ]; then
  log "ABORT: could not unmount, restarting services, no reboot"
  swapon "$MNT/myswap.swp"
  /opt/etc/init.d/rc.unslung start
  exit 1
fi
grep -q " $MNT " /proc/mounts && { log "ABORT: still mounted"; exit 1; }
sdparm --command=sync /dev/sda && log "cache flushed"
sdparm --command=stop /dev/sda && log "SSD stopped (clean shutdown sent)"
sleep 3
cp "$LOG" /jffs/clean_reboot.log
log "rebooting"
cp "$LOG" /jffs/clean_reboot.log
sync
reboot
