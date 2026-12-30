#!/bin/sh
# Requirements check, run ON THE ROUTER before installing (deploy/deploy.sh runs it first; ./deploy/deploy.sh --check
# runs only this). Read-only: it changes nothing. Prints what is missing with the command that installs it.
# Exit 0 when every required item is there, 1 otherwise.
FAIL=0
ok()   { printf '  ok       %s\n' "$1"; }
miss() { printf '  MISSING  %s\n           -> %s\n' "$1" "$2"; FAIL=1; }
opt()  { printf '  optional %s\n           -> %s\n' "$1" "$2"; }
has()  { [ -e "$1" ]; }

echo "Router"
model=$(nvram get productid 2>/dev/null); fw="$(nvram get firmver 2>/dev/null).$(nvram get buildno 2>/dev/null)_$(nvram get extendno 2>/dev/null)"
if has /usr/sbin/helper.sh; then ok "Asuswrt-Merlin ($model, $fw)"; else miss "Asuswrt-Merlin firmware ($model, $fw)" "https://www.asuswrt-merlin.net/ (stock ASUS firmware has no Entware/JFFS scripts)"; fi
[ "$model" = RT-BE92U ] || echo "  note     developed on an RT-BE92U: interfaces, ports and radios may differ on a $model"
if [ "$(nvram get jffs2_scripts 2>/dev/null)" = 1 ]; then ok "JFFS custom scripts enabled"; else opt "JFFS custom scripts (only for deploy/jffs/asus_ssd_safe_stop.sh)" "Administration > System > Enable JFFS custom scripts and configs = Yes"; fi
mem=$(awk '/^MemTotal:/ {print int($2 / 1024)}' /proc/meminfo)
[ "${mem:-0}" -ge 900 ] && ok "RAM ${mem} MB" || echo "  note     RAM ${mem} MB: the stack was only tested with 1 GB; expect memory pressure"

echo "Entware"
if has /opt/bin/opkg; then ok "Entware (/opt -> $(readlink /tmp/opt 2>/dev/null || echo /opt))"
else miss "Entware on a USB drive (ext4, an SSD is recommended)" "run amtm on the router's SSH console: option fd formats the drive (erases it), option ep installs Entware"; echo; echo "Fix the items above, then run the check again."; exit 1; fi
free=$(df -m /opt 2>/dev/null | awk 'NR == 2 {print $4}')
[ "${free:-0}" -ge 4096 ] && ok "free space on /opt ${free} MB" || echo "  note     ${free} MB free on /opt: Prometheus keeps up to 10 GB of history (retention 180 days)"
pk=""
has /opt/bin/python3 && ok "python3" || { miss "python3" "opkg install python3"; pk="$pk python3"; }
if ls /opt/etc/init.d/S*node_exporter >/dev/null 2>&1; then ok "node_exporter ($(ls /opt/etc/init.d/S*node_exporter | head -1))"
else miss "node_exporter" "opkg install prometheus-node-exporter"; pk="$pk prometheus-node-exporter"; fi
if has /opt/etc/init.d/S70prometheus && has /opt/bin/promtool; then ok "prometheus + promtool"
else miss "prometheus (with promtool)" "opkg install prometheus"; pk="$pk prometheus"; fi
if has /opt/etc/init.d/S80grafana; then ok "grafana $(/opt/bin/grafana -v 2>/dev/null | awk '{print $NF}')"
else miss "grafana" "opkg install grafana"; pk="$pk grafana"; fi
if has /usr/sbin/sqlite3 || has /opt/bin/sqlite3; then ok "sqlite3"
else miss "sqlite3 (deploy.sh reads Grafana's database with it)" "opkg install sqlite3-cli"; pk="$pk sqlite3-cli"; fi
[ -n "$pk" ] && echo "           all at once: opkg update && opkg install$pk"

echo "Grafana"
if has /opt/etc/init.d/S80grafana; then
    prov=$(sed -n 's/^[[:space:]]*provisioning[[:space:]]*=[[:space:]]*//p' /opt/etc/grafana/grafana.ini /opt/share/grafana/conf/defaults.ini 2>/dev/null | tail -1)
    case "$prov" in "") prov=/opt/etc/grafana/provisioning ;; /*) ;; *) prov=/opt/share/grafana/$prov ;; esac
    has "$prov/dashboards" && ok "provisioning directory $prov" || miss "Grafana provisioning directory $prov/dashboards" "start Grafana once: /opt/etc/init.d/S80grafana start"
    if has /opt/var/lib/grafana/plugins/marcusolsson-dynamictext-panel/plugin.json; then
        ok "Business Text panel plugin $(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' /opt/var/lib/grafana/plugins/marcusolsson-dynamictext-panel/plugin.json | head -1)"
    else
        miss "Business Text panel plugin (draws the Overview cards and every Console page)" \
            "/opt/bin/grafana cli --homepath /opt/share/grafana --pluginsDir /opt/var/lib/grafana/plugins plugins install marcusolsson-dynamictext-panel 5.7.0 && /opt/etc/init.d/S80grafana restart"
    fi
fi

echo "Optional data sources"
has /opt/sbin/smartctl || has /opt/bin/smartctl && ok "smartctl (USB SSD health)" || opt "smartctl (USB SSD health page)" "opkg install smartmontools"
has /opt/bin/nmap && ok "nmap (fingerprint of new devices)" || opt "nmap (fingerprint of new devices)" "opkg install nmap"
has /opt/bin/pihole-FTL && ok "Pi-hole" || opt "Pi-hole (DNS pages and per-client DNS)" "see README, Pi-hole section"
has /usr/sbin/ookla && ok "ookla speed test (firmware)" || opt "speed test" "the firmware's /usr/sbin/ookla is missing on this model"

echo
if [ "$FAIL" = 0 ]; then echo "All requirements are met."; else echo "Fix the MISSING items above, then run the check again."; fi
exit "$FAIL"
