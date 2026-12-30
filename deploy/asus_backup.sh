#!/bin/sh
# Nightly backup of the router and the monitoring stack to the USB disk. Runs ON THE ROUTER (BusyBox ash), from the
# firmware crond (cru job registered by /opt/etc/init.d/S99asus_exporter) every night at 00:00.
#
#   daily  (every night)       configuration and data needed to rebuild everything, small (tens of MB):
#                              /opt/etc (without Pi-hole's big databases), /opt/var/lib (without Prometheus),
#                              a consistent copy of grafana.db (sqlite .backup), the Pi-hole Teleporter archive,
#                              the monitoring scripts and project files, /jffs (without syslog), the router settings
#                              (nvram save = the same file as Administration > Restore/Save/Upload Setting) and
#                              metadata (firmware, installed Entware packages, cru jobs).
#   system (Sunday, or --system)  the Entware tree (/opt) with the same program versions, Prometheus history (closed
#                              blocks) and a consistent copy of Pi-hole's query history (pihole-FTL.db).
#
# Archives contain passwords (router settings, Grafana, Pi-hole): the backup folder is readable by root only.
# Restore: asus_restore.sh (copied next to the backups, see RESTORE.txt there).
#
# Usage: asus_backup.sh [--system] [--no-daily]
set -u
PATH=/bin:/sbin:/usr/bin:/usr/sbin:/opt/bin:/opt/sbin
umask 077

DEST=${ASUS_BACKUP_DIR:-/tmp/mnt/asus/asus-backups}
KEEP_DAILY=${ASUS_BACKUP_KEEP_DAILY:-14}
KEEP_SYSTEM=${ASUS_BACKUP_KEEP_SYSTEM:-2}
MIN_FREE_MB=${ASUS_BACKUP_MIN_FREE_MB:-3072}
TEXTFILE_DIR=/opt/var/lib/node_exporter/textfile
PROJECT=/opt/share/asus-monitor
LOCK=/tmp/asus_backup.lock

DO_DAILY=1
DO_SYSTEM=0
[ "$(date +%u)" = 7 ] && DO_SYSTEM=1
for a in "$@"; do
    case $a in
        --system) DO_SYSTEM=1 ;;
        --no-daily) DO_DAILY=0 ;;
        *) echo "usage: $0 [--system] [--no-daily]" >&2; exit 2 ;;
    esac
done

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [backup] $*"; }

# Write only to a mounted USB drive: /tmp is RAM on the router, so a missing drive or one with another label (not
# mounted at /tmp/mnt/asus) stops the backup instead of filling the memory.
PARENT=$(dirname "$DEST")
USB_MNT=$(awk -v p="$PARENT" '$1 ~ "^/dev/" && $2 ~ "^/tmp/mnt/" && (p == $2 || index(p, $2 "/") == 1) { print $2; exit }' \
    "${ASUS_BACKUP_MOUNTS:-/proc/mounts}")
if [ -z "$USB_MNT" ] || [ ! -d "$PARENT" ]; then
    log "ERROR: $PARENT is not on a mounted USB drive (the drive labelled asus, at /tmp/mnt/asus); nothing written"
    exit 1
fi

# Lowest CPU and disk priority (inherited by tar/gzip/sqlite3): the weekly image takes ~10 minutes and must not
# slow down DNS, Wi-Fi or the monitoring while it runs.
renice 19 -p $$ >/dev/null 2>&1
ionice -c 3 -p $$ >/dev/null 2>&1

# One run at a time (a weekly image can take a few minutes).
if ! mkdir "$LOCK" 2>/dev/null; then
    if [ -f "$LOCK/pid" ] && kill -0 "$(cat "$LOCK/pid")" 2>/dev/null; then
        log "another backup is running (pid $(cat "$LOCK/pid")), exiting"
        exit 1
    fi
    rm -rf "$LOCK"; mkdir "$LOCK"
fi
echo $$ > "$LOCK/pid"
WORK=""
cleanup() { [ -n "$WORK" ] && rm -rf "$WORK"; rm -rf "$LOCK"; }
trap cleanup EXIT INT TERM

mkdir -p "$DEST/daily" "$DEST/system"
chmod 700 "$DEST" "$DEST/daily" "$DEST/system"

# Node exporter textfile metrics, one file per kind (the collector's own file is not touched).
# The last success time is kept in $DEST/.state-<kind> so a failed night still reports the previous success.
write_metrics() {   # kind status size duration
    kind=$1; status=$2; size=$3; dur=$4
    st="$DEST/.state-$kind"
    last_ok=0; last_size=0
    [ -f "$st" ] && read -r last_ok last_size < "$st"
    if [ "$status" = 1 ]; then last_ok=$(date +%s); last_size=$size; echo "$last_ok $last_size" > "$st"; fi
    count=$(ls -1 "$DEST/$kind"/asus-"$kind"-*.tar.gz 2>/dev/null | wc -l)
    total=$(du -sk "$DEST/$kind" 2>/dev/null | awk '{print $1 * 1024}')
    [ -d "$TEXTFILE_DIR" ] || return 0
    f="$TEXTFILE_DIR/asus_backup_$kind.prom"
    {
        echo "# HELP asus_router_backup_last_success_timestamp_seconds Last successful backup (asus_backup.sh), by kind."
        echo "# TYPE asus_router_backup_last_success_timestamp_seconds gauge"
        echo "asus_router_backup_last_success_timestamp_seconds{kind=\"$kind\"} $last_ok"
        echo "# HELP asus_router_backup_last_status 1 if the last backup run succeeded, 0 if it failed."
        echo "# TYPE asus_router_backup_last_status gauge"
        echo "asus_router_backup_last_status{kind=\"$kind\"} $status"
        echo "# HELP asus_router_backup_last_size_bytes Size of the last successful backup archive."
        echo "# TYPE asus_router_backup_last_size_bytes gauge"
        echo "asus_router_backup_last_size_bytes{kind=\"$kind\"} $last_size"
        echo "# HELP asus_router_backup_last_duration_seconds Duration of the last backup run."
        echo "# TYPE asus_router_backup_last_duration_seconds gauge"
        echo "asus_router_backup_last_duration_seconds{kind=\"$kind\"} $dur"
        echo "# HELP asus_router_backup_archives Backup archives kept on the USB disk."
        echo "# TYPE asus_router_backup_archives gauge"
        echo "asus_router_backup_archives{kind=\"$kind\"} $count"
        echo "# HELP asus_router_backup_kept_bytes Disk space used by the kept backup archives."
        echo "# TYPE asus_router_backup_kept_bytes gauge"
        echo "asus_router_backup_kept_bytes{kind=\"$kind\"} ${total:-0}"
    } > "$f.tmp" && chmod 644 "$f.tmp" && mv -f "$f.tmp" "$f"
}

free_mb() { df -m "$DEST" 2>/dev/null | awk 'NR==2 {print $4}'; }

rotate() {   # kind keep
    ls -1 "$DEST/$1"/asus-"$1"-*.tar.gz 2>/dev/null | sort -r | tail -n +$(($2 + 1)) | while read -r old; do
        rm -f "$old" "$old.sha256" "${old%.tar.gz}.pihole-FTL.db.gz" "${old%.tar.gz}.pihole-FTL.db.gz.sha256"
        log "removed old $(basename "$old")"
    done
}

sqlite_copy() {   # src dst: consistent copy of a live SQLite database. Grafana/Pi-hole can hold a write lock for a
    # moment ("database is locked"): wait up to 20 s per try, 6 tries.
    n=0
    while [ $n -lt 6 ]; do
        rm -f "$2"
        sqlite3 -cmd ".timeout 20000" "$1" ".backup '$2'" 2>>"${WORK:-/tmp}/sqlite.err" && return 0
        n=$((n + 1)); sleep 10
    done
    return 1
}

finish_archive() {   # tmpfile final -> verified archive with checksum
    gzip -t "$1" && tar -tzf "$1" >/dev/null || return 1
    mv -f "$1" "$2"
    (cd "$(dirname "$2")" && sha256sum "$(basename "$2")" > "$(basename "$2").sha256")
}

# Pi-hole's databases are excluded from the file copies: gravity.db is rebuilt from the lists (pihole -g) and the
# Teleporter archive holds the lists, groups, clients and settings; pihole-FTL.db (query history) goes weekly.
EXCLUDES="opt/etc/pihole/gravity.db
opt/etc/pihole/gravity.db-*
opt/etc/pihole/gravity_old.db
opt/etc/pihole/pihole-FTL.db
opt/etc/pihole/pihole-FTL.db-*
opt/etc/pihole/listsCache
opt/etc/pihole/gravity_backups
opt/var/lib/prometheus
opt/var/lib/grafana/grafana.db
opt/var/lib/grafana/grafana.db-*
opt/var/lib/node_exporter/textfile
opt/share/asus-monitor/backup
jffs/syslog.log
jffs/syslog.log-1"

daily() {
    t0=$(date +%s)
    TS=$(date +%Y%m%d-%H%M%S)
    WORK="$DEST/.work-$TS"
    mkdir -p "$WORK/root" "$WORK/pihole" "$WORK/meta"
    echo "$EXCLUDES" > "$WORK/exclude"

    # 1. Files (paths relative to /, /opt resolves through its symlink)
    set --
    for p in opt/etc opt/var/lib opt/share/asus-monitor jffs; do [ -e "/$p" ] && set -- "$@" "$p"; done
    for f in /opt/bin/asus_*; do [ -f "$f" ] && set -- "$@" "${f#/}"; done
    tar -cf - -X "$WORK/exclude" -C / "$@" 2>"$WORK/tar.err" | tar -xf - -C "$WORK/root" || {
        log "ERROR: copying files failed: $(head -c 300 "$WORK/tar.err")"; return 1; }
    rm -f "$WORK/tar.err" "$WORK/exclude"

    # 2. Consistent copy of Grafana's database while Grafana runs
    if [ -f /opt/var/lib/grafana/grafana.db ]; then
        sqlite_copy /opt/var/lib/grafana/grafana.db "$WORK/root/opt/var/lib/grafana/grafana.db" || {
            log "ERROR: grafana.db backup failed: $(tail -c 200 "$WORK/sqlite.err" 2>/dev/null)"; return 1; }
    fi

    # 3. Pi-hole Teleporter (settings, adlists, allow/deny lists, groups, clients)
    if which pihole-FTL >/dev/null 2>&1 && [ -f /opt/etc/pihole/pihole.toml ]; then
        (cd "$WORK/pihole" && pihole-FTL --teleporter >"$WORK/pihole/teleporter.out" 2>&1) || {
            log "ERROR: Pi-hole teleporter failed: $(head -c 300 "$WORK/pihole/teleporter.out")"; return 1; }
        ls "$WORK/pihole"/*.zip >/dev/null 2>&1 || { log "ERROR: no Teleporter archive created"; return 1; }
        rm -f "$WORK/pihole/teleporter.out"
    fi

    # 4. Router settings (binary, firmware format) and metadata
    nvram save "$WORK/meta/nvram.cfg" >/dev/null 2>&1 || { log "ERROR: nvram save failed"; return 1; }
    {
        echo "created=$(date '+%Y-%m-%d %H:%M:%S %z')"
        echo "model=$(nvram get productid)"
        echo "odmpid=$(nvram get odmpid)"
        echo "firmware=$(nvram get firmver).$(nvram get buildno)_$(nvram get extendno)"
        echo "kernel=$(uname -r)"
        echo "usb_label=$(blkid 2>/dev/null | sed -n 's#^\(/dev/sd[a-z][0-9]*\):.*LABEL="\([^"]*\)".*#\2#p' | head -1)"
        echo "opt_target=$(readlink -f /opt)"
        echo "entware_release=$(cat /opt/etc/entware_release 2>/dev/null | tr '\n' ' ')"
    } > "$WORK/meta/info.txt"
    opkg list-installed > "$WORK/meta/opkg-installed.txt" 2>/dev/null || true
    cru l > "$WORK/meta/cru.txt" 2>/dev/null || true
    df -h > "$WORK/meta/df.txt" 2>/dev/null || true
    ls /opt/etc/init.d > "$WORK/meta/init.d.txt" 2>/dev/null || true
    for f in asus_restore.sh asus_backup.sh; do
        [ -f "$PROJECT/deploy/$f" ] && cp "$PROJECT/deploy/$f" "$WORK/meta/"
    done

    # 5. Archive, verify, checksum
    out="$DEST/daily/asus-daily-$TS.tar.gz"
    tar -czf "$out.tmp" -C "$WORK" root pihole meta || { log "ERROR: tar failed"; rm -f "$out.tmp"; return 1; }
    finish_archive "$out.tmp" "$out" || { log "ERROR: archive verification failed"; rm -f "$out.tmp"; return 1; }
    rm -rf "$WORK"; WORK=""
    rotate daily "$KEEP_DAILY"
    size=$(wc -c < "$out")
    write_metrics daily 1 "$size" $(($(date +%s) - t0))
    log "daily OK: $(basename "$out") $((size / 1024)) KB in $(($(date +%s) - t0)) s"
}

system_image() {
    t0=$(date +%s)
    TS=$(date +%Y%m%d-%H%M%S)
    WORK="$DEST/.work-$TS"
    mkdir -p "$WORK"
    # Paths are relative to the Entware folder (<USB>/entware), so the image can be unpacked straight onto a new USB
    # disk, where amtm's post-mount script starts Entware from <USB>/entware.
    # Prometheus: closed blocks only (the WAL and the head chunks change while it runs; at most ~2 h are lost).
    # Pi-hole and Grafana databases: consistent copies (pihole-FTL.db next to the archive, grafana.db is daily).
    printf '%s\n' "var/lib/prometheus/wal" "var/lib/prometheus/chunks_head" "var/lib/prometheus/lock" \
        "var/lib/prometheus/queries.active" "etc/pihole/gravity.db-*" "etc/pihole/gravity_old.db" \
        "etc/pihole/pihole-FTL.db" "etc/pihole/pihole-FTL.db-*" "etc/pihole/listsCache" \
        "var/lib/grafana/grafana.db" "var/lib/grafana/grafana.db-*" "var/log" "tmp" "var/run" \
        "var/lib/node_exporter/textfile" > "$WORK/exclude"
    out="$DEST/system/asus-system-$TS.tar.gz"
    ENT=$(readlink -f /opt)
    set --
    for e in "$ENT"/* "$ENT"/.[!.]*; do [ -e "$e" ] && set -- "$@" "${e#$ENT/}"; done
    tar -czf "$out.tmp" -X "$WORK/exclude" -C "$ENT" "$@" 2>"$WORK/tar.err" || {
        log "ERROR: system image failed: $(head -c 300 "$WORK/tar.err")"; rm -f "$out.tmp"; return 1; }
    finish_archive "$out.tmp" "$out" || { log "ERROR: system image verification failed"; rm -f "$out.tmp"; return 1; }
    if [ -f /opt/etc/pihole/pihole-FTL.db ]; then
        db="${out%.tar.gz}.pihole-FTL.db"
        if sqlite_copy /opt/etc/pihole/pihole-FTL.db "$db" && gzip -f "$db"; then
            (cd "$DEST/system" && sha256sum "$(basename "$db").gz" > "$(basename "$db").gz.sha256")
        else
            rm -f "$db" "$db.gz"; log "WARNING: pihole-FTL.db (query history) not copied"
        fi
    fi
    rm -rf "$WORK"; WORK=""
    rotate system "$KEEP_SYSTEM"
    size=$(wc -c < "$out")
    write_metrics system 1 "$size" $(($(date +%s) - t0))
    log "system OK: $(basename "$out") $((size / 1048576)) MB in $(($(date +%s) - t0)) s"
}

# Restore helper and instructions next to the backups (they must survive without the project folder).
for f in asus_restore.sh RESTORE.txt; do
    [ -f "$PROJECT/deploy/$f" ] && cp "$PROJECT/deploy/$f" "$DEST/$f"
done
rm -rf "$DEST"/.work-* 2>/dev/null

rc=0
fm=$(free_mb)
if [ "${fm:-0}" -lt "$MIN_FREE_MB" ]; then
    log "ERROR: only ${fm:-?} MB free on $DEST (need $MIN_FREE_MB MB), no backup"
    [ "$DO_DAILY" = 1 ] && write_metrics daily 0 0 0
    [ "$DO_SYSTEM" = 1 ] && write_metrics system 0 0 0
    exit 1
fi
if [ "$DO_DAILY" = 1 ]; then
    t=$(date +%s)
    daily || { rc=1; write_metrics daily 0 0 $(($(date +%s) - t)); }
    [ -n "$WORK" ] && rm -rf "$WORK"; WORK=""
fi
if [ "$DO_SYSTEM" = 1 ]; then
    t=$(date +%s)
    system_image || { rc=1; write_metrics system 0 0 $(($(date +%s) - t)); }
fi
exit $rc
