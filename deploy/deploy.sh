#!/bin/sh
# Run on the workstation: checks the router's requirements, regenerates the dashboards, runs the tests, ships the
# project to the router (USB/Entware) and executes the installer there.
#   ./deploy/deploy.sh [user@host] [port]     defaults: ROUTER and SSH_PORT from config.env
#   ./deploy/deploy.sh --check [user@host] [port]   only the requirements check (read-only)
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
CHECK=0
if [ "${1:-}" = "--check" ]; then CHECK=1; shift; fi
if [ -f config.env ]; then . ./config.env; fi
TARGET=${1:-${ROUTER:-admin@192.168.50.1}}
PORT=${2:-${SSH_PORT:-22}}

echo "deploy: requirements on $TARGET (port $PORT)"
if ! ssh -p "$PORT" -o BatchMode=yes -o ConnectTimeout=10 "$TARGET" /bin/sh -s < deploy/preflight.sh; then
    echo "deploy: stopped, nothing was changed on the router" >&2
    exit 1
fi
[ "$CHECK" = 0 ] || exit 0

# Never overwrite a layout the user saved in Grafana: Grafana re-reads the provisioned file when it restarts and keeps
# only the version history. Newest user-saved version must already be ported into grafana/layout.json
# (tools/port_layout.py records it in grafana/.layout_version). ASUS_DEPLOY_FORCE=1 skips the check.
if [ "${ASUS_DEPLOY_FORCE:-0}" != 1 ]; then
    saved=$(ssh -p "$PORT" -o BatchMode=yes "$TARGET" "sqlite3 -readonly /opt/var/lib/grafana/grafana.db \"select max(v.version) from dashboard_version v join dashboard d on d.id=v.dashboard_id where d.uid='asus-rt-be92u-overview' and v.created_by > 0;\"" 2>/dev/null) \
        || { echo "deploy: cannot read Grafana's version history (ssh/sqlite3); set ASUS_DEPLOY_FORCE=1 to skip" >&2; exit 1; }
    ported=$(cat grafana/.layout_version 2>/dev/null || echo 0)
    if [ -n "$saved" ] && [ "$saved" -gt "$ported" ]; then
        echo "deploy: dashboard version $saved was saved in Grafana and is not in layout.json yet (ported: $ported)." >&2
        echo "        Run: python3 tools/port_layout.py --version $saved   (then deploy again)" >&2
        exit 1
    fi
fi

# Same rule for the summary and the section dashboards: a browser save must be adopted in tools/build_summary.py or
# tools/build_sections.py first (no layout.json: they are small, ported by hand), then its version recorded in
# grafana/.summary_version (summary) or grafana/.adopted/<uid> (sections).
if [ "${ASUS_DEPLOY_FORCE:-0}" != 1 ]; then
    saves=$(ssh -p "$PORT" -o BatchMode=yes "$TARGET" "sqlite3 -readonly /opt/var/lib/grafana/grafana.db \"select d.uid, max(v.version) from dashboard_version v join dashboard d on d.id=v.dashboard_id where d.uid in ('asus-home-summary','asus-net-topology','asus-net-wireless','asus-net-traffic','asus-net-pihole','asus-net-router','asus-net-storage','asus-net-device') and v.created_by > 0 group by d.uid;\"" 2>/dev/null) \
        || { echo "deploy: cannot read Grafana's version history (ssh/sqlite3); set ASUS_DEPLOY_FORCE=1 to skip" >&2; exit 1; }
    for line in $saves; do
        uid=${line%%|*}; ssaved=${line##*|}
        if [ "$uid" = asus-home-summary ]; then vf=grafana/.summary_version; else vf=grafana/.adopted/$uid; fi
        sported=$(cat "$vf" 2>/dev/null || echo 0)
        if [ "$ssaved" -gt "$sported" ]; then
            echo "deploy: $uid version $ssaved was saved in Grafana and is not adopted in the builder yet (adopted: $sported)." >&2
            echo "        Compare it with the generated one, adopt the changes, then: echo $ssaved > $vf" >&2
            exit 1
        fi
    done
fi

python3 tools/build_dashboard.py
python3 tools/build_summary.py
python3 tools/build_sections.py
python3 -m unittest discover -s tests
tar czf - collector grafana deploy | ssh -p "$PORT" -o BatchMode=yes "$TARGET" \
    'mkdir -p /opt/share/asus-monitor && tar xzf - -C /opt/share/asus-monitor && sh /opt/share/asus-monitor/deploy/install.sh'

# Network settings of the optional scripts (DNS failover, guest firewall), on JFFS so they work without the USB disk.
# Only plain addresses and interface names are written: the router sources the file as shell.
if [ -n "${PIHOLE_IP:-}" ]; then
    ip_ok() { echo "$1" | grep -qE '^([0-9]{1,3}\.){3}[0-9]{1,3}$'; }
    ip_ok "$PIHOLE_IP" || { echo "deploy: PIHOLE_IP is not an IPv4 address: $PIHOLE_IP" >&2; exit 1; }
    [ -z "${GUEST_IP:-}" ] || ip_ok "$GUEST_IP" || { echo "deploy: GUEST_IP is not an IPv4 address: $GUEST_IP" >&2; exit 1; }
    echo "${GUEST_IF:-br57}" | grep -qE '^[A-Za-z0-9._-]{1,15}$' || { echo "deploy: GUEST_IF is not an interface name" >&2; exit 1; }
    printf '# Written by deploy/deploy.sh from config.env\nPIHOLE_IP=%s\nGUEST_IF=%s\nGUEST_IP=%s\n' \
        "$PIHOLE_IP" "${GUEST_IF:-br57}" "${GUEST_IP:-}" |
        ssh -p "$PORT" -o BatchMode=yes "$TARGET" 'umask 022; cat > /jffs/asus-monitor.env.new && mv -f /jffs/asus-monitor.env.new /jffs/asus-monitor.env'
    echo "deploy: /jffs/asus-monitor.env written (PIHOLE_IP=$PIHOLE_IP GUEST_IF=${GUEST_IF:-br57} GUEST_IP=${GUEST_IP:-})"
fi
