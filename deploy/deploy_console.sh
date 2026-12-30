#!/bin/sh
# Deploys ONLY the "Console" Grafana folder (tools/build_console.py output). Run on the workstation:
#   ./deploy/deploy_console.sh [user@host] [port]     defaults: ROUTER and SSH_PORT from config.env
# It never touches the ASUS dashboards, their provider, deploy.sh or install.sh. On the router it writes:
#   /opt/share/asus-console/dashboards/console-*.json         (the 11 dashboards)
#   <grafana provisioning>/dashboards/asus_console.yaml      (own provider, folder "Console", UI saves disabled)
#   /opt/etc/prometheus/prometheus.yml                     (only the jobs of deploy/console/prometheus-scrape.yml,
#                                                           appended when missing; promtool check, backup, SIGHUP)
# and restarts Grafana only when something changed (provisioning files are read at start-up). If Grafana does not
# come back healthy, the provider is removed again and Grafana restarted, so the rest of Grafana keeps working.
#   ./deploy/deploy_console.sh --remove   takes the Console folder away (provider + files), same restart logic.
set -eu
MODE=deploy
if [ "${1:-}" = "--remove" ]; then MODE=remove; shift; fi
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
if [ -f config.env ]; then . ./config.env; fi
TARGET=${1:-${ROUTER:-admin@192.168.50.1}}
PORT=${2:-${SSH_PORT:-22}}
SSH="ssh -p $PORT -o BatchMode=yes $TARGET"

if [ "$MODE" = deploy ]; then
    python3 tools/build_console.py
    for f in grafana/console/dashboards/console-*.json; do python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$f"; done
    tar czf - -C grafana/console dashboards -C "$ROOT/deploy/console" prometheus-scrape.yml | $SSH 'rm -rf /opt/share/asus-console/incoming && mkdir -p /opt/share/asus-console/incoming && tar xzf - -C /opt/share/asus-console/incoming'
fi

$SSH MODE="$MODE" /bin/sh -s <<'REMOTE'
set -eu
log() { echo "console: $*"; }
# Same provisioning dir Grafana uses (grafana.ini overrides defaults.ini; Entware default /opt/etc/grafana/provisioning).
PROV=$(sed -n 's/^[[:space:]]*provisioning[[:space:]]*=[[:space:]]*//p' /opt/etc/grafana/grafana.ini 2>/dev/null | tail -1)
[ -n "$PROV" ] || PROV=$(sed -n 's/^[[:space:]]*provisioning[[:space:]]*=[[:space:]]*//p' /opt/share/grafana/conf/defaults.ini 2>/dev/null | tail -1)
[ -n "$PROV" ] || PROV=/opt/etc/grafana/provisioning
case "$PROV" in /*) ;; *) PROV=/opt/share/grafana/$PROV ;; esac
PFILE=$PROV/dashboards/asus_console.yaml
DIR=/opt/share/asus-console/dashboards
CHANGED=0
if [ "$MODE" = remove ]; then
    [ -f "$PFILE" ] && { rm -f "$PFILE"; CHANGED=1; log "provider removed"; }
    [ -d /opt/share/asus-console ] && { rm -rf /opt/share/asus-console; CHANGED=1; log "files removed"; }
else
    mkdir -p "$DIR"
    for f in /opt/share/asus-console/incoming/dashboards/console-*.json; do
        b=$(basename "$f")
        if ! cmp -s "$f" "$DIR/$b"; then cp "$f" "$DIR/$b"; chmod 644 "$DIR/$b"; CHANGED=1; log "$b updated"; fi
    done
    for f in "$DIR"/console-*.json; do
        [ -e "$f" ] || continue
        [ -f "/opt/share/asus-console/incoming/dashboards/$(basename "$f")" ] || { rm -f "$f"; CHANGED=1; log "$(basename "$f") removed"; }
    done
    CONTENT="apiVersion: 1
providers:
  - name: asus-console
    orgId: 1
    folder: Console
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 3600
    options:
      path: $DIR
      foldersFromFilesStructure: false"
    if [ ! -f "$PFILE" ] || [ "$(cat "$PFILE")" != "$CONTENT" ]; then printf '%s\n' "$CONTENT" > "$PFILE"; CHANGED=1; log "provider $PFILE"; fi
fi
# Prometheus scrape jobs of the console pages (node_live: WAN every 5 s, node_rt: Traffic Monitor every 2 s). Only these
# jobs are ever added or removed; the rest of prometheus.yml is left as it is. A config promtool rejects is never
# installed, and if Prometheus does not show the expected targets after the reload the previous file is put back.
PY=/opt/etc/prometheus/prometheus.yml
JOBS="node_live node_rt"
SNIP=/opt/share/asus-console/incoming/prometheus-scrape.yml
prom_targets() { wget -qO- 'http://127.0.0.1:9090/api/v1/targets?state=active' 2>/dev/null; }
prom_apply() {    # $1 = candidate file, $2 = "present" or "absent" (expected state of the console jobs afterwards)
    if ! /opt/bin/promtool check config "$1" >/dev/null 2>&1; then rm -f "$1"; log "WARNING: promtool rejected the new prometheus.yml, left unchanged"; return 1; fi
    bak=/opt/share/asus-monitor/backup/prometheus.yml.before-console-$(date +%Y%m%d-%H%M%S)
    mkdir -p /opt/share/asus-monitor/backup
    cp "$PY" "$bak" && cat "$1" > "$PY" && rm -f "$1"
    kill -HUP $(pidof prometheus) 2>/dev/null || true
    sleep 4
    t=$(prom_targets); ok=1
    for j in $JOBS; do
        case "$t" in *"\"job\":\"$j\""*) [ "$2" = present ] || ok=0 ;; *) [ "$2" = absent ] || ok=0 ;; esac
    done
    if [ "$ok" = 1 ]; then log "prometheus.yml updated (backup $bak)"; return 0; fi
    cat "$bak" > "$PY"; kill -HUP $(pidof prometheus) 2>/dev/null || true
    log "WARNING: Prometheus did not take the new jobs, previous prometheus.yml restored"; return 1
}
if [ -f "$PY" ]; then
    if [ "$MODE" = deploy ] && [ -f "$SNIP" ]; then
        missing=""
        for j in $JOBS; do grep -q "^  - job_name: $j\$" "$PY" || missing="$missing $j"; done
        if [ -n "$missing" ]; then
            cp "$PY" "$PY.console-new"
            for j in $missing; do
                # The job's paragraph (its comment lines + the job, up to the next blank line) from the snippet.
                awk -v j="$j" 'function flush() { if (index("\n" buf, "\n  - job_name: " j "\n")) printf "\n%s", buf; buf = "" }
                    /^[[:space:]]*$/ { flush(); next } { buf = buf $0 "\n" } END { flush() }' "$SNIP" >> "$PY.console-new"
            done
            log "prometheus jobs missing:$missing"
            prom_apply "$PY.console-new" present || true
        fi
    elif [ "$MODE" = remove ] && grep -qE "^  - job_name: (node_live|node_rt)\$" "$PY"; then
        # Drop each console job with the comment/blank lines right above it; everything else is copied as it is.
        awk -v jobs=" $JOBS " '
            /^  - job_name: / { n = $0; sub(/^  - job_name: /, "", n)
                if (index(jobs, " " n " ")) { injob = 1; pend = ""; next }
                injob = 0; printf "%s%s\n", pend, $0; pend = ""; next }
            injob && /^    / { pend = ""; next }
            /^[[:space:]]*$/ || /^  #/ { pend = pend $0 "\n"; next }
            { injob = 0; printf "%s%s\n", pend, $0; pend = "" }
            END { printf "%s", pend }' "$PY" > "$PY.console-new"
        prom_apply "$PY.console-new" absent || true
    fi
fi
rm -rf /opt/share/asus-console/incoming
[ "$CHANGED" = 1 ] || { log "nothing changed"; exit 0; }
health() {
    i=0
    while [ $i -lt 45 ]; do
        if wget -q --no-check-certificate -O- https://127.0.0.1:3000/api/health 2>/dev/null | grep -q '"database": *"ok"'; then return 0; fi
        if wget -q -O- http://127.0.0.1:3000/api/health 2>/dev/null | grep -q '"database": *"ok"'; then return 0; fi
        sleep 2; i=$((i + 1))
    done
    return 1
}
log "restarting Grafana"
/opt/etc/init.d/S80grafana restart >/dev/null 2>&1 || true
if health; then log "Grafana healthy"; exit 0; fi
if [ "$MODE" = deploy ]; then
    log "Grafana not healthy: removing the Console provider and restarting again"
    rm -f "$PFILE"
    /opt/etc/init.d/S80grafana restart >/dev/null 2>&1 || true
    health && log "Grafana healthy without the Console folder" || log "WARNING: Grafana still not healthy"
fi
exit 1
REMOTE
