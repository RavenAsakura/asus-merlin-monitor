#!/bin/sh
# Daily check for Entware package updates (BusyBox ash, runs on the router from cru, see S99asus_exporter).
# Only LISTS the updates: nothing is installed. Downloads the package index (opkg update, ~1 MB) and writes
# node_exporter textfile metrics:
#   asus_router_entware_upgradable_packages          number of packages with a newer version
#   asus_router_entware_upgradable{package,installed,available}   one series per package (max 150)
#   asus_router_entware_check_timestamp_seconds / asus_router_entware_check_success
# Update by hand after reading the changes: opkg upgrade <package> (or amtm > ep).
PATH=/opt/bin:/opt/sbin:/bin:/sbin:/usr/bin:/usr/sbin
OUT=${ASUS_TEXTFILE_DIR:-/opt/var/lib/node_exporter/textfile}/asus_entware.prom
TMP=$OUT.$$
LOCK=/tmp/asus_entware_check.lock
mkdir "$LOCK" 2>/dev/null || exit 0
trap 'rm -rf "$LOCK" "$TMP" "$TMP.list"' EXIT INT TERM

ok=0
if nice -n 19 opkg update >/dev/null 2>&1 && nice -n 19 opkg list-upgradable > "$TMP.list" 2>/dev/null; then
    ok=1
fi
{
    echo "# HELP asus_router_entware_check_success 1 when the last Entware update check could read the package index."
    echo "# TYPE asus_router_entware_check_success gauge"
    echo "asus_router_entware_check_success $ok"
    echo "# HELP asus_router_entware_check_timestamp_seconds Unix time of the last Entware update check."
    echo "# TYPE asus_router_entware_check_timestamp_seconds gauge"
    echo "asus_router_entware_check_timestamp_seconds $(date +%s)"
    if [ "$ok" = 1 ]; then
        echo "# HELP asus_router_entware_upgradable_packages Installed Entware packages with a newer version."
        echo "# TYPE asus_router_entware_upgradable_packages gauge"
        echo "asus_router_entware_upgradable_packages $(grep -c ' - ' "$TMP.list")"
        echo "# HELP asus_router_entware_upgradable One Entware package with a newer version (value always 1)."
        echo "# TYPE asus_router_entware_upgradable gauge"
        # "name - installed - available"; label values limited to safe characters
        sed -n 's/^\([A-Za-z0-9._+-]*\) - \([A-Za-z0-9._:~+-]*\) - \([A-Za-z0-9._:~+-]*\)$/asus_router_entware_upgradable{package="\1",installed="\2",available="\3"} 1/p' "$TMP.list" | head -150
    fi
} > "$TMP" && mv "$TMP" "$OUT"
