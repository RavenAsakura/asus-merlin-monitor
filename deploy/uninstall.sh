#!/bin/sh
# Removes the asus-monitor components (runs ON THE ROUTER). Keeps backups and config.
set -eu
NE_INIT=$(ls /opt/etc/init.d/S*node_exporter 2>/dev/null | head -1)
GF_PROV_FILE=/opt/etc/grafana/provisioning/dashboards/asus_rt_be92u.yaml

if [ -x /opt/etc/init.d/S99asus_exporter ]; then /opt/etc/init.d/S99asus_exporter stop; fi
rm -f /opt/etc/init.d/S99asus_exporter /opt/etc/cron.d/asus_exporter
if [ -x /opt/etc/init.d/S99asus_speedtest ]; then /opt/etc/init.d/S99asus_speedtest stop; fi
rm -f /opt/etc/init.d/S99asus_speedtest /opt/bin/asus_speedtest.py
if [ -n "$NE_INIT" ] && grep -q -- ' --collector.textfile --collector.textfile.directory=' "$NE_INIT"; then
    sed -i 's# --collector.textfile --collector.textfile.directory=[^" ]*##' "$NE_INIT"
    "$NE_INIT" restart >/dev/null 2>&1 || true
fi
rm -f /opt/var/lib/node_exporter/textfile/asus_router.prom /opt/bin/asus_exporter.py /opt/bin/asus_pihole_logrotate.sh
# Alert rules and the data source go with the dashboards (removed by Grafana at its restart).
rm -f /opt/etc/grafana/provisioning/alerting/asus_rules.yaml /opt/etc/grafana/provisioning/datasources/asus_prometheus.yaml
if [ -f "$GF_PROV_FILE" ]; then rm -f "$GF_PROV_FILE"; fi
/opt/etc/init.d/S80grafana restart >/dev/null 2>&1 || true
echo "[uninstall] done. Kept: /opt/etc/asus_exporter.conf, /opt/share/asus-monitor (backups, dashboards) and"
echo "            prometheus.yml with its scrape jobs and history (backup of the file before the jobs: backup/*/prometheus.yml.before-jobs)."
