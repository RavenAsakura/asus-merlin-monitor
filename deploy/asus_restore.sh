#!/bin/sh
# Restores a backup made by asus_backup.sh. Runs ON THE ROUTER (BusyBox ash). See RESTORE.txt for the full procedure
# after a USB disk failure.
#
#   asus_restore.sh --list                          list the backups in this folder
#   asus_restore.sh --check ARCHIVE                 verify checksum and contents, show what it holds
#   asus_restore.sh ARCHIVE --root DIR              test: extract into DIR only (services and router untouched)
#   asus_restore.sh ARCHIVE [--system SYSTEM_ARCHIVE] [--with-jffs] --yes
#                                                   restore on this router: stops the Entware services, puts back
#                                                   /opt (programs from the weekly image, then configuration and
#                                                   data from the nightly backup), imports the Pi-hole Teleporter
#                                                   archive and starts the services again.
# Router settings (nvram) are NEVER restored automatically: the archive holds meta/nvram.cfg, the same file as
# Administration > Restore/Save/Upload Setting, to be loaded from the web UI only on a router that lost them.
set -u
PATH=/bin:/sbin:/usr/bin:/usr/sbin:/opt/bin:/opt/sbin
umask 077
HERE=$(cd "$(dirname "$0")" && pwd)

die() { echo "[restore] ERROR: $*" >&2; exit 1; }
log() { echo "[restore] $*"; }

verify() {   # archive
    [ -f "$1" ] || die "$1 not found"
    if [ -f "$1.sha256" ]; then
        (cd "$(dirname "$1")" && sha256sum -c "$(basename "$1").sha256" >/dev/null 2>&1) || die "checksum mismatch: $1"
        log "checksum OK: $(basename "$1")"
    else
        log "WARNING: no checksum file for $(basename "$1")"
    fi
    gzip -t "$1" || die "corrupt gzip: $1"
}

ARCHIVE=""; SYSTEM=""; ROOT=""; JFFS=0; YES=0; MODE=restore
while [ $# -gt 0 ]; do
    case $1 in
        --list) MODE=list ;;
        --check) MODE=check; shift; ARCHIVE=${1:-} ;;
        --system) shift; SYSTEM=${1:-} ;;
        --root) shift; ROOT=${1:-} ;;
        --with-jffs) JFFS=1 ;;
        --yes) YES=1 ;;
        -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
        *) ARCHIVE=$1 ;;
    esac
    shift
done

case $MODE in
    list)
        for d in daily system; do
            echo "== $d"
            ls -1 "$HERE/$d"/asus-"$d"-*.tar.gz 2>/dev/null | sort -r | while read -r f; do
                printf '  %s  %s KB\n' "$(basename "$f")" $(($(wc -c < "$f") / 1024))
            done
        done
        exit 0 ;;
    check)
        verify "$ARCHIVE"
        tmp=/tmp/asus-restore-check-$$; mkdir -p "$tmp"
        tar -xzf "$ARCHIVE" -C "$tmp" meta/info.txt 2>/dev/null && cat "$tmp/meta/info.txt"
        rm -rf "$tmp"
        echo "files: $(tar -tzf "$ARCHIVE" | wc -l)"
        tar -tzf "$ARCHIVE" | awk -F/ '{print $1"/"$2"/"$3}' | sort -u | head -40
        exit 0 ;;
esac

[ -n "$ARCHIVE" ] || die "no archive given (see --help)"
verify "$ARCHIVE"
[ -z "$SYSTEM" ] || verify "$SYSTEM"

[ -z "$ROOT" ] || mkdir -p "$ROOT" || die "cannot create $ROOT"
# Work folder on the USB disk (the archive is unpacked there), not in RAM.
# (no mktemp: it comes from Entware, which a new USB disk does not have yet)
TMP="${ROOT:-$HERE}/.restore-$$"
rm -rf "$TMP"; mkdir -p "$TMP" || die "cannot create $TMP"
trap 'rm -rf "$TMP"' EXIT INT TERM
tar -xzf "$ARCHIVE" -C "$TMP" || die "extract failed"
[ -f "$TMP/meta/info.txt" ] || die "not an asus_backup.sh daily archive (no meta/info.txt)"
info() { sed -n "s/^$1=//p" "$TMP/meta/info.txt" | head -1; }
created=$(info created); model=$(info model); firmware=$(info firmware); usb_label=$(info usb_label)
log "backup from ${created:-?}, model ${model:-?}, firmware ${firmware:-?}"

if [ -n "$ROOT" ]; then
    # Test mode: everything goes under ROOT (ROOT/entware = what /opt would hold), nothing else is touched.
    mkdir -p "$ROOT/entware"
    [ -z "$SYSTEM" ] || tar -xzf "$SYSTEM" -C "$ROOT/entware" || die "system image extract failed"
    cp -a "$TMP/root/opt/." "$ROOT/entware/" || die "copy failed"
    [ -d "$TMP/root/jffs" ] && mkdir -p "$ROOT/jffs" && cp -a "$TMP/root/jffs/." "$ROOT/jffs/"
    mkdir -p "$ROOT/pihole-teleporter" && cp -a "$TMP/pihole/." "$ROOT/pihole-teleporter/"
    cp "$TMP/meta/info.txt" "$TMP/meta/opkg-installed.txt" "$ROOT/" 2>/dev/null
    log "test restore done in $ROOT (services and router untouched)"
    exit 0
fi

this_model=$(nvram get productid)
[ "$this_model" = "${model:-}" ] || die "backup is from '${model:-?}', this router is '$this_model'"
[ "$YES" = 1 ] || die "this overwrites /opt on this router: add --yes to confirm (or test with --root DIR)"
# Entware folder: the running one, or <USB>/entware on a new disk formatted with the same label.
if [ -d /opt/bin ]; then
    ENT=$(readlink -f /opt); RUNNING=1
else
    [ -n "${usb_label:-}" ] && [ -d "/tmp/mnt/$usb_label" ] || die "USB disk '/tmp/mnt/${usb_label:-?}' not mounted (format the new disk with that label, see RESTORE.txt)"
    ENT=/tmp/mnt/$usb_label/entware; RUNNING=0
    [ -n "$SYSTEM" ] || die "Entware is not installed: give the weekly image with --system"
fi
log "Entware folder: $ENT"

if [ "$RUNNING" = 1 ]; then
    log "stopping Entware services"
    /opt/etc/init.d/rc.unslung stop >/dev/null 2>&1
    cru d asus_exporter 2>/dev/null
fi

mkdir -p "$ENT"
if [ -n "$SYSTEM" ]; then
    log "restoring programs from $(basename "$SYSTEM")"
    tar -xzf "$SYSTEM" -C "$ENT" || die "system image extract failed"
    hist="${SYSTEM%.tar.gz}.pihole-FTL.db.gz"
    if [ -f "$hist" ]; then
        log "restoring Pi-hole query history"
        gzip -dc "$hist" > "$ENT/etc/pihole/pihole-FTL.db" && rm -f "$ENT/etc/pihole/pihole-FTL.db-wal" "$ENT/etc/pihole/pihole-FTL.db-shm"
    fi
fi

log "restoring configuration and data"
cp -a "$TMP/root/opt/." "$ENT/" || die "copy to $ENT failed"
rm -f "$ENT/var/lib/grafana/grafana.db-wal" "$ENT/var/lib/grafana/grafana.db-shm"
[ -L /tmp/opt ] || ln -nsf "$ENT" /tmp/opt
if [ "$JFFS" = 1 ] && [ -d "$TMP/root/jffs" ]; then
    log "restoring /jffs (scripts, addons, settings files)"
    cp -a "$TMP/root/jffs/." /jffs/ || die "copy to /jffs failed"
fi

log "starting Entware services"
/opt/etc/init.d/rc.unslung start >/dev/null 2>&1

tp=$(ls "$TMP/pihole"/*.zip 2>/dev/null | head -1)
if [ -n "$tp" ] && which pihole-FTL >/dev/null 2>&1; then
    log "importing Pi-hole Teleporter archive"
    pihole-FTL --teleporter "$tp" || log "WARNING: Teleporter import failed (import it from Pi-hole > Settings > Teleporter)"
    # /bin/bash is BusyBox on this router: the pihole script needs GNU bash (/opt/bin/bash).
    /opt/bin/bash /opt/bin/pihole -g >/dev/null 2>&1 || log "WARNING: gravity update failed (run: /opt/bin/bash /opt/bin/pihole -g)"
fi

log "done. Router settings were NOT changed; if the router itself was reset, load meta/nvram.cfg from"
log "Administration > Restore/Save/Upload Setting (copy: tar -xzf $(basename "$ARCHIVE") meta/nvram.cfg)."
