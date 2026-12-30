#!/bin/sh
# Idempotent installer for the ASUS RT-BE92U monitoring stack.
# Runs ON THE ROUTER (BusyBox ash) from the unpacked project directory:
#   sh /opt/share/asus-monitor/deploy/install.sh
# Everything lives on USB/Entware (/opt -> /tmp/mnt/asus/entware). JFFS untouched.
set -eu

SRC=$(cd "$(dirname "$0")/.." && pwd)
TS=$(date +%Y%m%d-%H%M%S)
BASE=/opt/share/asus-monitor
BK=$BASE/backup/$TS
# node_exporter init script: Entware's package ships S99node_exporter; an older hand-made S68node_exporter wins if present.
NE_INIT=$(ls /opt/etc/init.d/S*node_exporter 2>/dev/null | head -1)
[ -n "$NE_INIT" ] || NE_INIT=/opt/etc/init.d/S99node_exporter
GF_INIT=/opt/etc/init.d/S80grafana
GF_INI=/opt/etc/grafana/grafana.ini
GF_DB=/opt/var/lib/grafana/grafana.db
PROM_INIT=/opt/etc/init.d/S70prometheus
# Prometheus history: 180 days (the data lives on the 500 GB SSD; ~240 MB a month), with a size cap as a safety net:
# the oldest blocks go first past it.
PROM_RETENTION_TIME=180d
PROM_RETENTION_SIZE=10GB
TEXTFILE_DIR=/opt/var/lib/node_exporter/textfile
TEXTFILE_ARGS="--collector.textfile --collector.textfile.directory=$TEXTFILE_DIR"
# Effective provisioning dir: grafana.ini overrides defaults.ini (Entware sets
# /opt/etc/grafana/provisioning in defaults.ini).
gf_prov_dir() {
    for ini in /opt/etc/grafana/grafana.ini /opt/share/grafana/conf/defaults.ini; do
        v=$(sed -n 's/^[[:space:]]*provisioning[[:space:]]*=[[:space:]]*//p' "$ini" 2>/dev/null | tail -1)
        if [ -n "$v" ]; then
            case $v in /*) echo "$v" ;; *) echo "/opt/share/grafana/$v" ;; esac
            return
        fi
    done
    echo /opt/etc/grafana/provisioning
}
GF_PROV=$(gf_prov_dir)/dashboards
GF_PROV_FILE=$GF_PROV/asus_rt_be92u.yaml
DASH_DIR=$BASE/dashboards
DASH_FILE=asus-rt-be92u-network-overview.json
# Summary dashboard: generated, never edited from the browser (its own uid; the Overview is not touched).
SUMMARY_FILE=asus-home-summary.json
SECTION_FILES="asus-net-topology.json asus-net-wireless.json asus-net-traffic.json asus-net-pihole.json asus-net-router.json asus-net-storage.json asus-net-device.json"
# Sections retired on Dec 13 (merged into Topology and Network Traffic): removed from the provisioning folder,
# so Grafana deletes them (provider disableDeletion: false). A copy stays in the backup directory.
RETIRED_FILES="asus-net-devices.json asus-net-wan.json"
CRON_FILE=/opt/etc/cron.d/asus_exporter
COLLECTOR=/opt/bin/asus_exporter.py
CONF=/opt/etc/asus_exporter.conf
RUN_USER=$(id -un)

log() { echo "[install] $*"; }
die() { echo "[install] ERROR: $*" >&2; exit 1; }

[ -x /opt/bin/python3 ] || die "/opt/bin/python3 not found"
[ -f "$NE_INIT" ] || die "$NE_INIT not found"
[ -d "$GF_PROV" ] || die "$GF_PROV not found"
for f in grafana/alerting/asus_rules.yaml grafana/provisioning/asus_prometheus.yaml deploy/prometheus/asus-scrape.yml collector/asus_exporter.py collector/asus_speedtest.py collector/asus_exporter.conf.example deploy/S99asus_exporter deploy/S99asus_speedtest deploy/pihole_logrotate.sh deploy/asus_backup.sh deploy/asus_restore.sh deploy/RESTORE.txt deploy/asus_entware_check.sh deploy/asus_pihole_gravity.sh deploy/S60asus_stubby deploy/stubby.yml "grafana/$DASH_FILE" "grafana/$SUMMARY_FILE" $(for f in $SECTION_FILES; do echo grafana/$f; done); do
    [ -f "$SRC/$f" ] || die "missing $SRC/$f"
done

# 1. Backups (outside init.d so rc.unslung never executes them)
mkdir -p "$BK"
for f in "$NE_INIT" "$COLLECTOR" "$CONF" "$CRON_FILE" "$GF_PROV_FILE" "$DASH_DIR/$DASH_FILE" "$DASH_DIR/$SUMMARY_FILE" $(for f in $SECTION_FILES $RETIRED_FILES; do echo "$DASH_DIR/$f"; done) /opt/etc/prometheus/prometheus.yml "$GF_INI" "$PROM_INIT"; do
    if [ -f "$f" ]; then cp -p "$f" "$BK/"; fi
done
log "backups in $BK"
# Keep the 10 newest per-deploy backup directories (named YYYYMMDD-HHMMSS) plus the OLDEST one, which holds
# the original pre-install files (S68node_exporter, prometheus.yml). Other files in backup/ are never touched.
BK_ROOT=$(dirname "$BK")
ls -1d "$BK_ROOT"/[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9] 2>/dev/null | sort | sed 1d | sort -r | tail -n +11 | while read -r old; do
    [ -d "$old" ] && rm -rf "$old" && log "pruned old backup $(basename "$old")"
done

# 2. Directories
mkdir -p "$TEXTFILE_DIR" /opt/var/log /opt/var/run "$DASH_DIR"

# 3. Collector + config (config is never overwritten)
cp "$SRC/collector/asus_exporter.py" "$COLLECTOR.new"
chmod 755 "$COLLECTOR.new"
/opt/bin/python3 -m py_compile "$COLLECTOR.new" || die "collector does not compile"
rm -rf "$(dirname "$COLLECTOR")/__pycache__/asus_exporter"* 2>/dev/null || true
mv -f "$COLLECTOR.new" "$COLLECTOR"
# Compiled copy used by the cron job (python3 -m). The router's umask is 000: keep the cache directory and file
# writable only by their owner, since Python loads code from them.
/opt/bin/python3 -c "import py_compile; py_compile.compile('$COLLECTOR', doraise=True)" || die "collector cache not written"
chmod 755 "$(dirname "$COLLECTOR")/__pycache__" && chmod 644 "$(dirname "$COLLECTOR")/__pycache__/"*.pyc
if [ ! -f "$CONF" ]; then
    cp "$SRC/collector/asus_exporter.conf.example" "$CONF"
    log "created $CONF"
fi
log "collector installed: $COLLECTOR"

# 4. First run (rc 1 = partial sources, still acceptable)
# rc 3 = the cron run of this minute holds the lock: wait for it (a run takes ~10-25 s) and try again.
for attempt in 1 2 3 4; do
    rc=0
    /opt/bin/python3 "$COLLECTOR" --verbose || rc=$?
    [ "$rc" = 3 ] || break
    log "collector busy (cron run in progress), retrying in 15 s"
    sleep 15
done
case $rc in
    0|1) log "collector first run rc=$rc" ;;
    *) die "collector first run failed rc=$rc (see /opt/var/log/asus_exporter.log)" ;;
esac
[ -s "$TEXTFILE_DIR/asus_router.prom" ] || die "metrics file not created"

# 5. Node Exporter: append textfile collector to the active ARGS line only
NE_CHANGED=0
if ! grep -q '^ARGS=.*--collector.textfile.directory=' "$NE_INIT"; then
    sed -i "s#^ARGS=\"\(.*\)\"\$#ARGS=\"\1 $TEXTFILE_ARGS\"#" "$NE_INIT"
    grep -q "^ARGS=.*--collector.textfile.directory=$TEXTFILE_DIR" "$NE_INIT" || {
        cp -p "$BK/$(basename "$NE_INIT")" "$NE_INIT"
        die "could not patch $NE_INIT (restored)"
    }
    NE_CHANGED=1
    log "node_exporter ARGS patched (all existing collectors preserved)"
else
    log "node_exporter already has textfile collector"
fi
# Listen on the router only (Prometheus scrapes 127.0.0.1:9100), unless the ARGS already choose an address.
if ! grep -q '^ARGS=.*--web.listen-address=' "$NE_INIT"; then
    sed -i 's#^ARGS="\(.*\)"$#ARGS="--web.listen-address=127.0.0.1:9100 \1"#' "$NE_INIT"
    NE_CHANGED=1
    log "node_exporter listens on 127.0.0.1:9100"
fi

# 6. Scheduling: firmware crond via cru, registered by an Entware init script.
# Entware's cron daemon does not run jobs on this router (verified with a probe).
INIT_JOB=/opt/etc/init.d/S99asus_exporter
cp "$SRC/deploy/pihole_logrotate.sh" /opt/bin/asus_pihole_logrotate.sh
chmod 755 /opt/bin/asus_pihole_logrotate.sh
# Nightly backup (00:00) to /tmp/mnt/asus/asus-backups; the restore script and RESTORE.txt are copied next to the
# backups by every run.
sh -n "$SRC/deploy/asus_backup.sh" || die "asus_backup.sh has a syntax error"
cp "$SRC/deploy/asus_backup.sh" /opt/bin/asus_backup.sh
chmod 755 /opt/bin/asus_backup.sh
# Daily Entware update check (04:40); first run now in the background so the dashboard has data.
sh -n "$SRC/deploy/asus_entware_check.sh" || die "asus_entware_check.sh has a syntax error"
cp "$SRC/deploy/asus_entware_check.sh" /opt/bin/asus_entware_check.sh
chmod 755 /opt/bin/asus_entware_check.sh
[ -f /opt/var/lib/node_exporter/textfile/asus_entware.prom ] || (/bin/sh /opt/bin/asus_entware_check.sh >/dev/null 2>&1 &)
# Weekly Pi-hole block list update (Sundays 03:30); the metrics (age of the lists) are refreshed now.
sh -n "$SRC/deploy/asus_pihole_gravity.sh" || die "asus_pihole_gravity.sh has a syntax error"
cp "$SRC/deploy/asus_pihole_gravity.sh" /opt/bin/asus_pihole_gravity.sh
chmod 755 /opt/bin/asus_pihole_gravity.sh
/bin/sh /opt/bin/asus_pihole_gravity.sh --metrics
# DNS over TLS for Pi-hole: stubby on 127.0.0.1:5453 (Pi-hole's upstream is set once, by hand: see README).
if [ -x /usr/sbin/stubby ]; then
    mkdir -p /opt/etc/stubby
    if ! cmp -s "$SRC/deploy/stubby.yml" /opt/etc/stubby/asus_stubby.yml; then
        [ -f /opt/etc/stubby/asus_stubby.yml ] && cp -p /opt/etc/stubby/asus_stubby.yml "$BK/"
        cp "$SRC/deploy/stubby.yml" /opt/etc/stubby/asus_stubby.yml; chmod 644 /opt/etc/stubby/asus_stubby.yml
        STUBBY_RESTART=1
    fi
    if ! cmp -s "$SRC/deploy/S60asus_stubby" /opt/etc/init.d/S60asus_stubby; then
        cp "$SRC/deploy/S60asus_stubby" /opt/etc/init.d/S60asus_stubby; chmod 755 /opt/etc/init.d/S60asus_stubby
        STUBBY_RESTART=1
    fi
    if [ "${STUBBY_RESTART:-0}" = 1 ]; then /opt/etc/init.d/S60asus_stubby restart; else /opt/etc/init.d/S60asus_stubby start >/dev/null; fi
fi
cp "$SRC/deploy/S99asus_exporter" "$INIT_JOB"
chmod 755 "$INIT_JOB"
rm -f "$CRON_FILE"   # v1.0.0 cron.d entry, never executed
"$INIT_JOB" start
"$INIT_JOB" check
log "scheduler: cru job via $INIT_JOB (re-registered at boot by rc.unslung)"

# 6b. Speed test service (LAN-only HTTP trigger for /usr/sbin/ookla, used by the sidebar card).
# Restarted on every deploy so it runs the new code (a test already running continues in its own process).
ST_INIT=/opt/etc/init.d/S99asus_speedtest
cp "$SRC/collector/asus_speedtest.py" /opt/bin/asus_speedtest.py.new
chmod 755 /opt/bin/asus_speedtest.py.new
/opt/bin/python3 -m py_compile /opt/bin/asus_speedtest.py.new || die "speedtest service does not compile"
mv -f /opt/bin/asus_speedtest.py.new /opt/bin/asus_speedtest.py
cp "$SRC/deploy/S99asus_speedtest" "$ST_INIT"
chmod 755 "$ST_INIT"
"$ST_INIT" restart || true
"$ST_INIT" check || log "WARNING: speedtest service not running (see /opt/var/log/asus_speedtest.log)"

# 7. Grafana dashboard provisioning
GF_CHANGED=0
# v1.0.0 wrote the provider to a path Grafana does not read; remove it.
OLD_PROV=/opt/share/grafana/conf/provisioning/dashboards/asus_rt_be92u.yaml
if [ "$OLD_PROV" != "$GF_PROV_FILE" ] && [ -f "$OLD_PROV" ]; then rm -f "$OLD_PROV"; fi
if ! cmp -s "$SRC/grafana/$DASH_FILE" "$DASH_DIR/$DASH_FILE" 2>/dev/null; then
    cp "$SRC/grafana/$DASH_FILE" "$DASH_DIR/$DASH_FILE"
    chmod 644 "$DASH_DIR/$DASH_FILE"
    GF_CHANGED=1
fi
if ! cmp -s "$SRC/grafana/$SUMMARY_FILE" "$DASH_DIR/$SUMMARY_FILE" 2>/dev/null; then
    cp "$SRC/grafana/$SUMMARY_FILE" "$DASH_DIR/$SUMMARY_FILE"
    chmod 644 "$DASH_DIR/$SUMMARY_FILE"
    GF_CHANGED=1
    log "grafana: summary dashboard updated"
fi
for f in $SECTION_FILES; do
    if ! cmp -s "$SRC/grafana/$f" "$DASH_DIR/$f" 2>/dev/null; then
        cp "$SRC/grafana/$f" "$DASH_DIR/$f"
        chmod 644 "$DASH_DIR/$f"
        GF_CHANGED=1
        log "grafana: $f updated"
    fi
done
for f in $RETIRED_FILES; do
    if [ -f "$DASH_DIR/$f" ]; then
        rm -f "$DASH_DIR/$f"
        GF_CHANGED=1
        log "grafana: retired $f removed (copy in $BK)"
    fi
done
if [ -f "$GF_DB" ]; then
    # A provisioned dashboard whose current version was saved from the browser (e.g. an old open tab saved with
    # "overwrite" and dropped new panels). Grafana 10 re-reads a provisioned file only when its checksum differs
    # from the one it stored, so clear the provider's checksums (grafana.db copied first). Covers the Overview and
    # the summary; deploy.sh already stopped if such a save had layout changes that were not adopted.
    /opt/bin/python3 - "$GF_DB" "$BK/grafana.db.before-reprovision" $(echo "$SECTION_FILES" | sed 's/\.json//g') <<'PYEOF' && log "grafana: dashboard saved from the browser replaced by the deployed one"
import sqlite3, sys
db = sqlite3.connect(sys.argv[1], timeout=30)
saved = []
for uid in ("asus-rt-be92u-overview", "asus-home-summary", *sys.argv[3:]):
    row = db.execute("select v.created_by from dashboard_version v join dashboard d on d.id = v.dashboard_id "
                     "where d.uid = ? order by v.version desc limit 1", (uid,)).fetchone()
    if row and row[0] > 0:
        saved.append(uid)
if not saved:
    sys.exit(1)                      # current versions came from the files: nothing to do
db.backup(sqlite3.connect(sys.argv[2]))
db.execute("update dashboard_provisioning set check_sum = '' where name = 'asus-rt-be92u'")
db.commit()
PYEOF
fi
# Grafana re-reads and parses every provisioned file (4 MB of JSON) at each updateIntervalSeconds to compare
# checksums. Once an hour is enough: a deploy that changes a dashboard restarts Grafana (GF_CHANGED above), and
# Grafana provisions at start-up (2026-12-14: was 60 s, part of the read/heap churn on a memory-short router).
PROV_CONTENT="apiVersion: 1
providers:
  - name: asus-rt-be92u
    orgId: 1
    folder: ASUS
    type: file
    disableDeletion: false
    allowUiUpdates: true
    updateIntervalSeconds: 3600
    options:
      path: $DASH_DIR
      foldersFromFilesStructure: false"
if [ ! -f "$GF_PROV_FILE" ] || [ "$(cat "$GF_PROV_FILE")" != "$PROV_CONTENT" ]; then
    printf '%s\n' "$PROV_CONTENT" > "$GF_PROV_FILE"
    GF_CHANGED=1
    log "grafana provider: $GF_PROV_FILE"
fi

# 7. Data source with a fixed uid (asus-prometheus): the dashboards and the alert rules refer to it, so they work on
# any Grafana. Read at start-up only, like the rest of provisioning.
GF_DS_DIR=$(gf_prov_dir)/datasources
mkdir -p "$GF_DS_DIR"
if ! cmp -s "$SRC/grafana/provisioning/asus_prometheus.yaml" "$GF_DS_DIR/asus_prometheus.yaml" 2>/dev/null; then
    [ -f "$GF_DS_DIR/asus_prometheus.yaml" ] && cp -p "$GF_DS_DIR/asus_prometheus.yaml" "$BK/"
    cp "$SRC/grafana/provisioning/asus_prometheus.yaml" "$GF_DS_DIR/asus_prometheus.yaml"
    chmod 644 "$GF_DS_DIR/asus_prometheus.yaml"
    GF_CHANGED=1
    log "grafana data source: $GF_DS_DIR/asus_prometheus.yaml (uid asus-prometheus)"
fi

# 7a. Alert rules (file provisioning, read by Grafana at start-up only: restart when they change).
GF_ALERT_DIR=$(gf_prov_dir)/alerting
if [ -d "$GF_ALERT_DIR" ] && ! cmp -s "$SRC/grafana/alerting/asus_rules.yaml" "$GF_ALERT_DIR/asus_rules.yaml" 2>/dev/null; then
    [ -f "$GF_ALERT_DIR/asus_rules.yaml" ] && cp -p "$GF_ALERT_DIR/asus_rules.yaml" "$BK/"
    cp "$SRC/grafana/alerting/asus_rules.yaml" "$GF_ALERT_DIR/asus_rules.yaml"
    chmod 644 "$GF_ALERT_DIR/asus_rules.yaml"
    GF_CHANGED=1
    log "grafana alert rules: $GF_ALERT_DIR/asus_rules.yaml"
fi

# 7a2. Grafana: no anonymous usage statistics to Grafana Labs ([analytics] reporting_enabled). Only this key is added;
# the rest of grafana.ini (authentication included) is left as it is.
if [ -f "$GF_INI" ] && ! grep -q '^[[:space:]]*reporting_enabled[[:space:]]*=' "$GF_INI"; then
    if grep -q '^\[analytics\]' "$GF_INI"; then
        sed -i '/^\[analytics\]/a reporting_enabled = false' "$GF_INI"
    else
        printf '\n[analytics]\nreporting_enabled = false\n' >> "$GF_INI"
    fi
    GF_CHANGED=1
    log "grafana: usage statistics off (reporting_enabled = false)"
fi

# 7a3. Grafana home page = this dashboard (users who chose their own home dashboard keep it).
if [ -f "$GF_INI" ] && ! grep -q '^[[:space:]]*default_home_dashboard_path[[:space:]]*=' "$GF_INI"; then
    [ -f "$BK/grafana.ini" ] || cp -p "$GF_INI" "$BK/grafana.ini"
    if grep -q '^;default_home_dashboard_path' "$GF_INI"; then
        sed -i "s|^;default_home_dashboard_path.*|default_home_dashboard_path = $DASH_DIR/$DASH_FILE|" "$GF_INI"
    elif grep -q '^\[dashboards\]' "$GF_INI"; then
        sed -i "/^\[dashboards\]/a default_home_dashboard_path = $DASH_DIR/$DASH_FILE" "$GF_INI"
    else
        printf '\n[dashboards]\ndefault_home_dashboard_path = %s\n' "$DASH_DIR/$DASH_FILE" >> "$GF_INI"
    fi
    GF_CHANGED=1
    log "grafana: home page = $DASH_FILE"
fi

# Grafana ini editor: gf_ini '{"section": {"key": "value"}}' sets keys (uncommenting ";key =" lines when present) and
# prints "changed" or "same". Everything else in grafana.ini is left as it is.
gf_ini() {
    /opt/bin/python3 - "$GF_INI" "$1" <<'PYEOF'
import json, re, sys
ini, want = sys.argv[1], json.loads(sys.argv[2])
lines = open(ini).read().split("\n")
changed = False
for sec, kv in want.items():
    start = next((i for i, l in enumerate(lines) if l.strip() == f"[{sec}]"), None)
    if start is None:
        lines += ["", f"[{sec}]"] + [f"{k} = {v}" for k, v in kv.items()]
        changed = True
        continue
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    for k, v in kv.items():
        act = [i for i in range(start + 1, end) if re.match(rf"\s*{k}\s*=", lines[i])]
        com = [i for i in range(start + 1, end) if re.match(rf";\s*{k}\s*=", lines[i])]
        if act:
            if lines[act[0]].split("=", 1)[1].strip() != v:
                lines[act[0]] = f"{k} = {v}"
                changed = True
        elif com:
            lines[com[0]] = f"{k} = {v}"
            changed = True
        else:
            lines.insert(start + 1, f"{k} = {v}")
            end += 1
            changed = True
if changed:
    open(ini, "w").write("\n".join(lines))
print("changed" if changed else "same")
PYEOF
}

# 7a4. Grafana over HTTPS with the router's own certificate (/etc/cert.pem, signed by the router's root CA
# /etc/cacert.pem; the firmware recreates both at every boot before Entware starts, and its SAN lists the LAN IP).
# GF_TLS=0 in the environment keeps plain HTTP. The speed test service on :9620 answers both HTTP and HTTPS.
# A certificate from tools/make_grafana_cert.sh (private CA limited to the LAN, trusted in the browser) wins.
GF_CERT=/etc/cert.pem
GF_KEY=/etc/key.pem
if [ -s /jffs/ssl/grafana.crt ] && [ -s /jffs/ssl/grafana.key ]; then GF_CERT=/jffs/ssl/grafana.crt; GF_KEY=/jffs/ssl/grafana.key; fi
if [ "${GF_TLS:-1}" = 1 ] && [ -f "$GF_INI" ] && [ -s "$GF_CERT" ] && [ -s "$GF_KEY" ]; then
    [ -f "$BK/grafana.ini" ] || cp -p "$GF_INI" "$BK/grafana.ini"
    if [ "$(gf_ini "{\"server\": {\"protocol\": \"https\", \"cert_file\": \"$GF_CERT\", \"cert_key\": \"$GF_KEY\"}, \"security\": {\"cookie_secure\": \"true\"}}")" = changed ]; then
        GF_CHANGED=1
        log "grafana: HTTPS on :3000 with $GF_CERT"
    fi
fi

# 7a5. Grafana's SQLite database in WAL mode ([database] wal = true, an official Grafana option). With the default
# rollback journal every alert-state save created, synced and deleted a journal file: grafana.db was the biggest
# writer on the SSD (~4 MB a minute). GF_WAL=0 keeps the journal. A consistent copy of grafana.db goes to the
# backup folder first (SQLite backup API, read-only).
if [ "${GF_WAL:-1}" = 1 ] && [ -f "$GF_INI" ] && ! grep -q '^[[:space:]]*wal[[:space:]]*=[[:space:]]*true' "$GF_INI"; then
    [ -f "$BK/grafana.ini" ] || cp -p "$GF_INI" "$BK/grafana.ini"
    /opt/bin/python3 - "$BK/grafana.db" <<'PYEOF' || die "grafana.db backup failed: WAL not enabled"
import glob, sqlite3, sys
src = [p for p in glob.glob("/opt/**/grafana.db", recursive=True) if "/backup/" not in p][0]
a = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
b = sqlite3.connect(sys.argv[1])
a.backup(b)
assert b.execute("pragma integrity_check").fetchone()[0] == "ok"
PYEOF
    if [ "$(gf_ini '{"database": {"wal": "true"}}')" = changed ]; then
        GF_CHANGED=1
        log "grafana: SQLite WAL on (copy of grafana.db in $BK)"
    fi
fi

# 7a6. Grafana background work off (official options; GF_LEAN=0 skips): update checks for Grafana and its plugin,
# the Grafana Labs news feed, and Grafana Live (websocket push; these dashboards refresh by interval and do not use
# it). Less resident code and fewer wake-ups on a router whose memory is short (2026-12-14).
if [ "${GF_LEAN:-1}" = 1 ] && [ -f "$GF_INI" ]; then
    [ -f "$BK/grafana.ini" ] || cp -p "$GF_INI" "$BK/grafana.ini"
    if [ "$(gf_ini '{"analytics": {"check_for_updates": "false", "check_for_plugin_updates": "false"}, "news": {"news_feed_enabled": "false"}, "live": {"max_connections": "0"}}')" = changed ]; then
        GF_CHANGED=1
        log "grafana: update checks, news feed and Live off"
    fi
fi

# 7b. The Overview cards need the Business Text panel plugin (installed once, with user approval):
#   grafana cli --homepath /opt/share/grafana --pluginsDir /opt/var/lib/grafana/plugins plugins install marcusolsson-dynamictext-panel 5.7.0
if [ ! -f /opt/var/lib/grafana/plugins/marcusolsson-dynamictext-panel/plugin.json ]; then
    log "WARNING: plugin marcusolsson-dynamictext-panel missing; Overview cards will not render"
fi

# 8. Restarts only where needed
if [ "$NE_CHANGED" = 1 ]; then
    "$NE_INIT" restart >/dev/null 2>&1 || true
    sleep 3
    pidof node_exporter >/dev/null || {
        cp -p "$BK/$(basename "$NE_INIT")" "$NE_INIT"; "$NE_INIT" start >/dev/null 2>&1 || true
        die "node_exporter did not start with textfile args (original script restored)"
    }
    log "node_exporter restarted"
fi
gf_up() {   # Grafana answers /api/health within ~3 min (slow start on this router)
    i=0
    while [ $i -lt 60 ]; do
        for u in https http; do
            wget -q --no-check-certificate -O - $u://127.0.0.1:3000/api/health 2>/dev/null | grep -q '"database": *"ok"' && return 0
        done
        i=$((i + 1)); sleep 3
    done
    return 1
}
if [ "$GF_CHANGED" = 1 ] && [ -x "$GF_INIT" ]; then
    "$GF_INIT" restart >/dev/null 2>&1 || true
    if gf_up; then
        log "grafana restarted (dashboards provisioned at start-up)"
    else
        # A provisioning error (e.g. an invalid alert rule) stops Grafana at start-up: put the previous rules back.
        if [ -f "$BK/asus_rules.yaml" ]; then cp -p "$BK/asus_rules.yaml" "$GF_ALERT_DIR/asus_rules.yaml"; else rm -f "$GF_ALERT_DIR/asus_rules.yaml"; fi
        if [ -f "$BK/asus_prometheus.yaml" ]; then cp -p "$BK/asus_prometheus.yaml" "$GF_DS_DIR/asus_prometheus.yaml"; else rm -f "$GF_DS_DIR/asus_prometheus.yaml"; fi
        [ -f "$BK/grafana.ini" ] && cp -p "$BK/grafana.ini" "$GF_INI"
        "$GF_INIT" restart >/dev/null 2>&1 || true
        gf_up && log "WARNING: grafana did not start with the new alert rules; previous rules restored" \
              || log "WARNING: grafana is not answering on :3000 (see /opt/var/log/grafana/grafana.log)"
    fi
fi

# 8b. Prometheus: the scrape jobs this project needs, then retention.
prom_ready() {
    i=0
    while [ $i -lt 40 ]; do
        wget -q -O - http://127.0.0.1:9090/-/ready 2>/dev/null | grep -qi ready && return 0
        i=$((i + 1)); sleep 3
    done
    return 1
}
# 8a. Scrape jobs of deploy/prometheus/asus-scrape.yml (prometheus, node) appended to prometheus.yml when missing. The
# rest of the file is kept as it is. node is skipped when another job already scrapes :9100 (no duplicate series).
# A config promtool rejects is never installed; if Prometheus does not list the targets after SIGHUP the previous
# file is put back.
PROM_YML=/opt/etc/prometheus/prometheus.yml
if [ -f "$PROM_YML" ] && [ -x /opt/bin/promtool ]; then
    missing=""
    for j in prometheus node; do
        grep -q "^  - job_name: $j\$" "$PROM_YML" && continue
        if [ "$j" = node ] && grep -qE "^[^#]*(127\.0\.0\.1|localhost):9100" "$PROM_YML"; then
            log "WARNING: prometheus.yml scrapes :9100 under another job name; job \"node\" not added (dashboards expect it)"
            continue
        fi
        missing="$missing $j"
    done
    if [ -n "$missing" ]; then
        NEW=$PROM_YML.asus-new
        cp "$PROM_YML" "$NEW"
        grep -q "^scrape_configs:" "$NEW" || printf '\nscrape_configs:\n' >> "$NEW"
        for j in $missing; do
            awk -v j="$j" 'function flush() { if (index("\n" buf, "\n  - job_name: " j "\n")) printf "\n%s", buf; buf = "" }
                /^[[:space:]]*$/ { flush(); next } { buf = buf $0 "\n" } END { flush() }' "$SRC/deploy/prometheus/asus-scrape.yml" >> "$NEW"
        done
        if /opt/bin/promtool check config "$NEW" >/dev/null 2>&1; then
            cp -p "$PROM_YML" "$BK/prometheus.yml.before-jobs"
            cat "$NEW" > "$PROM_YML"; rm -f "$NEW"
            ok=1
            if pidof prometheus >/dev/null 2>&1; then      # not running yet: it reads the new file when it starts
                kill -HUP $(pidof prometheus) 2>/dev/null || true
                sleep 4
                t=$(wget -qO- 'http://127.0.0.1:9090/api/v1/targets?state=active' 2>/dev/null)
                for j in $missing; do case "$t" in *"\"job\":\"$j\""*) ;; *) ok=0 ;; esac; done
            fi
            if [ "$ok" = 1 ]; then
                log "prometheus.yml: jobs added:$missing (backup $BK/prometheus.yml.before-jobs)"
            else
                cat "$BK/prometheus.yml.before-jobs" > "$PROM_YML"; kill -HUP $(pidof prometheus) 2>/dev/null || true
                log "WARNING: Prometheus did not list the new jobs ($missing); previous prometheus.yml restored"
            fi
        else
            rm -f "$NEW"; log "WARNING: promtool rejected prometheus.yml with the jobs$missing; file left unchanged"
        fi
    fi
fi

# 8b. Retention flags on S70prometheus' ARGS: appended when missing, replaced when they hold another value.
# Entware's prometheus package replaces S70prometheus on upgrade (ARGS back to the defaults: 15 days, all
# interfaces); 8b and 8c put the settings back on the next deploy.
prom_flag() {   # prom_flag FLAG VALUE
    grep -q "^ARGS=.*--$1=$2[\" ]" "$PROM_INIT" && return 0
    cp -p "$PROM_INIT" "$BK/S70prometheus.before-$1"
    if grep -q "^ARGS=.*--$1=" "$PROM_INIT"; then
        sed -i "/^ARGS=/s#--$1=[^ \"]*#--$1=$2#" "$PROM_INIT"
    else
        sed -i "s#^ARGS=\"\(.*\)\"\$#ARGS=\"\1 --$1=$2\"#" "$PROM_INIT"
    fi
    if ! grep -q "^ARGS=.*--$1=$2[\" ]" "$PROM_INIT"; then
        cp -p "$BK/S70prometheus.before-$1" "$PROM_INIT"
        log "WARNING: could not set --$1=$2 in $PROM_INIT (restored)"
        return 1
    fi
    "$PROM_INIT" restart >/dev/null 2>&1 || true
    if prom_ready; then
        log "prometheus: --$1=$2"
    else
        cp -p "$BK/S70prometheus.before-$1" "$PROM_INIT"; "$PROM_INIT" restart >/dev/null 2>&1 || true
        prom_ready && log "WARNING: prometheus did not start with --$1=$2; script restored" \
                   || log "WARNING: prometheus is not answering on :9090"
    fi
}
if [ -f "$PROM_INIT" ]; then
    prom_flag storage.tsdb.retention.size "$PROM_RETENTION_SIZE"
    prom_flag storage.tsdb.retention.time "$PROM_RETENTION_TIME"
fi

# 8c. Prometheus listens on the router only: Grafana reaches it at http://127.0.0.1:9090 and Prometheus has no
# password (the LAN could read every device, IP and the whole history). From the PC (dropbear runs with -j, no SSH
# tunnels): ssh -p 22 <router> 'wget -qO- "http://127.0.0.1:9090/api/v1/query?query=up"'.
PROM_LISTEN=127.0.0.1:9090
if [ -f "$PROM_INIT" ] && ! grep -q "^ARGS=.*--web.listen-address=$PROM_LISTEN" "$PROM_INIT"; then
    cp -p "$PROM_INIT" "$BK/S70prometheus.before-listen"
    if grep -q '^ARGS=.*--web.listen-address=' "$PROM_INIT"; then
        sed -i "/^ARGS=/s#--web.listen-address=[^ \"]*#--web.listen-address=$PROM_LISTEN#" "$PROM_INIT"
    else
        sed -i "s#^ARGS=\"\(.*\)\"\$#ARGS=\"\1 --web.listen-address=$PROM_LISTEN\"#" "$PROM_INIT"
    fi
    if grep -q "^ARGS=.*--web.listen-address=$PROM_LISTEN" "$PROM_INIT"; then
        "$PROM_INIT" restart >/dev/null 2>&1 || true
        if prom_ready; then
            log "prometheus: listening on $PROM_LISTEN only"
        else
            cp -p "$BK/S70prometheus.before-listen" "$PROM_INIT"; "$PROM_INIT" restart >/dev/null 2>&1 || true
            prom_ready && log "WARNING: prometheus did not start on $PROM_LISTEN; original script restored" \
                       || log "WARNING: prometheus is not answering on :9090"
        fi
    else
        cp -p "$BK/S70prometheus.before-listen" "$PROM_INIT"
        log "WARNING: could not set the Prometheus listen address (restored)"
    fi
fi

# 8d. Go memory settings for Grafana and Prometheus (1 GB router, ~half held by the kernel and drivers).
# GOGC=50: the garbage collector runs when the heap grows 50% over the live data (default 100%, Prometheus 3
# uses 75%). GOMEMLIMIT: soft cap for the Go-managed memory (heap, stacks; not the program file); near it the
# collector runs more often and returns memory to the system. It is soft: the process never fails because of it.
# Measured before (2026-12-04, 8 h): Grafana 94 MB average / 116 max, Prometheus 78 / 110, each <1% of a core.
# Set through PREARGS (rc.func runs "$PREARGS $PROC $ARGS"); opkg upgrades reset PREARGS, the next deploy re-adds
# it. Undo: PREARGS="" in the init script and restart it.
go_env() {   # init script, PREARGS value, readiness function, name
    [ -f "$1" ] || return 0
    grep -q "^PREARGS=\"$2\"\$" "$1" && return 0
    if ! grep -q '^PREARGS=""$' "$1"; then
        log "WARNING: $4: PREARGS already set to something else in $1, Go memory settings not applied"
        return 0
    fi
    cp -p "$1" "$BK/$(basename "$1").before-goenv"
    sed -i "s#^PREARGS=\"\"\$#PREARGS=\"$2\"#" "$1"
    "$1" restart >/dev/null 2>&1 || true
    if "$3"; then
        log "$4: Go memory settings applied ($2)"
    else
        cp -p "$BK/$(basename "$1").before-goenv" "$1"; "$1" restart >/dev/null 2>&1 || true
        log "WARNING: $4 did not start with $2; init script restored"
    fi
}
go_env "$PROM_INIT" "env GOGC=50 GOMEMLIMIT=96MiB" prom_ready prometheus
go_env "$GF_INIT" "env GOGC=50 GOMEMLIMIT=80MiB" gf_up grafana

# 9. Verification
sleep 2
if wget -q -O - http://127.0.0.1:9100/metrics 2>/dev/null | grep -q '^asus_router_collector_last_success_timestamp_seconds'; then
    log "OK: node_exporter exposes asus_router_* metrics"
else
    log "WARNING: asus_router_* not visible on :9100 yet"
fi
log "done"
