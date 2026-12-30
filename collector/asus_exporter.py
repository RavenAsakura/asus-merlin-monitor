#!/opt/bin/python3
"""ASUS RT-BE92U textfile collector for Prometheus Node Exporter.

Reads ASUSWRT-Merlin data sources (NVRAM, Broadcom ``wl``, networkmap JSON,
dnsmasq leases, ARP, bridge FDB, conntrack, RSTATS, ping) and writes
``asus_router.prom`` atomically into the Node Exporter textfile directory.

Standard library only. Designed to run once per minute from cron.

Exit codes:
    0  all sources collected
    1  metrics written, but one or more sources failed
    2  fatal: nothing written, previous file left untouched
    3  another instance is running (lock busy)
    64 usage / configuration error
"""

from __future__ import annotations

import argparse
import calendar
import configparser
import contextlib
import fcntl
import gzip
import json
import logging
import logging.handlers
import math
import os
import re
import select
import signal
import socket
import statistics
import struct
import subprocess
import sys
import time

VERSION = "1.0.0"

DEFAULTS = {
    "output_dir": "/opt/var/lib/node_exporter/textfile",
    "output_file": "asus_router.prom",
    # The metrics file is rebuilt every minute: it lives in RAM (tmpfs) and output_dir keeps a symlink to it, so
    # node_exporter reads it as before while the SSD is spared ~0.5 GB/day plus a journal commit per run. The other
    # textfile metrics (backups, Entware, Pi-hole gravity) stay on the SSD: they are written once a day or week and
    # must survive a reboot. Empty = write the file into output_dir as before.
    "output_ram_dir": "/tmp/asus_textfile",
    "log_file": "/opt/var/log/asus_exporter.log",
    "log_level": "WARNING",
    "lock_file": "/opt/var/run/asus_exporter.lock",
    "recent_threshold_seconds": "300",
    "ping_enabled": "yes",
    # name=target pairs; "gateway" is resolved from NVRAM wan0_gateway.
    "ping_targets": "gateway=gateway,cloudflare=1.1.1.1,google=8.8.8.8",
    "ping_count": "3",
    "ping_timeout_seconds": "1",
    "conntrack_enabled": "yes",
    "conntrack_max_lines": "200000",
    "rstats_enabled": "yes",
    "rstats_files": "/var/lib/misc/rstats-history.gz,/tmp/mnt/asus/logs/tomato_rstats_*.gz",
    "max_clients": "256",
    "command_timeout_seconds": "5",
    "clientlist_file": "/tmp/clientlist.json",
    "allwclientlist_file": "/tmp/allwclientlist.json",
    "networkmap_db_file": "/jffs/nmp_cl_json.js",
    "leases_file": "/var/lib/misc/dnsmasq.leases",
    # ASUS Traffic Analyzer (dnsqd, DNS-based DPI): cumulative bytes per client MAC and app.
    "app_traffic_enabled": "yes",
    "app_traffic_file": "/tmp/bw_mon_trf.json",
    "app_traffic_max_age_seconds": "300",
    "app_traffic_max_series": "400",
    # dnsqd only refreshes bw_mon_trf.json for a while after the web UI asks for it
    # (httpd sends SIGUSR1 to dns_dpi_check). The collector does the same each run.
    "app_traffic_keepalive": "yes",
    "app_traffic_keepalive_pidfile": "/var/run/dns_dpi_check.pid",
    # ASUS Traffic Analyzer history (10-minute rows written by dnsqd), read-only.
    "app_history_enabled": "yes",
    "app_history_db": "/jffs/app_sum.db",
    "app_history_top_apps": "15",
    "app_history_daily_apps": "8",
    "app_history_client_apps": "10",
    # Own service classification: conntrack byte deltas attributed through the
    # dnsqd DNS log (dns_query.db) and domain rules. State lives in RAM (/tmp).
    "service_traffic_enabled": "yes",
    "service_dns_db": "/jffs/dns_query.db",
    # dnsmasq/Pi-hole query log (log-queries); read incrementally for near real-time IP -> name.
    "service_dns_log": "/opt/var/log/pihole/pihole.log",
    "service_dns_log_max_read": "8388608",
    "service_state_file": "/tmp/asus_exporter_flows.json",
    "service_max_series": "300",
    # Manual names for destinations that never go through DNS (VPN endpoints...):
    # comma-separated "IP=Label" pairs, e.g. "198.51.100.7=Work VPN".
    "service_ip_labels": "",
    # Persistent registry of every LAN device seen (first/last seen). USB, never JFFS.
    "client_registry_enabled": "yes",
    "client_registry_file": "/opt/var/lib/asus_exporter/clients_seen.json",
    "client_registry_keep_days": "90",
    "client_registry_max": "1000",
    # Rewrite the registry at once when a device appears, goes or changes (name, IP, band...); otherwise only every
    # this many seconds ("last seen" is the only field that changes every run).
    "client_registry_save_seconds": "600",
    # Devices that change their private Wi-Fi MAC on every connection (Windows "random hardware addresses"):
    # a new private MAC whose name already belongs to at least this many private MACs in the registry is the
    # same device coming back, not a new one (no "new device" alert, no nmap scan, pruned after 7 days).
    # Names listed in mac_rotation_names (comma-separated) are treated that way from their second address.
    "mac_rotation_min_addresses": "5",
    "mac_rotation_names": "",
    # nmap OS / service fingerprint of devices that are NEW on the LAN (once per device, one scan at a time).
    "nmap_new_devices": "yes",
    "nmap_binary": "/opt/bin/nmap",
    "nmap_dir": "/opt/var/lib/asus_exporter/nmap",
    "nmap_timeout_seconds": "150",
    # Pi-hole per-client stats from the FTL database (read-only, cached).
    "pihole_clients_enabled": "yes",
    "pihole_db": "/opt/etc/pihole/pihole-FTL.db",
    "pihole_cache_file": "/tmp/asus_exporter_pihole.json",
    "pihole_cache_seconds": "300",
    "pihole_top_domains": "20",
    "pihole_insights_enabled": "yes",
    "pihole_gravity_db": "/opt/etc/pihole/gravity.db",
    "pihole_insights_cache_file": "/tmp/asus_exporter_pihole_insights.json",
    # DNS protection facts: DNSSEC switch of Pi-hole (pihole.toml, [dns] dnssec) and the DNS failover state written by
    # /jffs/scripts/asus_dns_failover.sh ("active fails oks since checked", RAM). Read only.
    "dns_protection_enabled": "yes",
    "pihole_toml": "/opt/etc/pihole/pihole.toml",
    # Pi-hole settings (pihole.toml, read only) and the lists that count as threat feeds (substring of the list URL or
    # comment): their blocks are shown as threats, the rest as content filtering.
    "pihole_config_enabled": "yes",
    "pihole_threat_lists": "tif,phishing,dyndns,threat,malware,scam,fake,urlhaus,abuse",
    # Router settings shown read only (WiFi per SSID and radio, DDNS, QoS, NTP, SNMP, remote syslog, port forwarding,
    # management access). Only non-secret nvram keys; cached in RAM for router_config_cache_seconds.
    "router_config_enabled": "yes",
    "router_config_cache_file": "/tmp/asus_exporter_router_config.json",
    "router_config_cache_seconds": "300",
    "dns_failover_state_file": "/tmp/asus_dns_failover.state",
    # Speed test: results of asus_speedtest.py (dashboard button) and of the ASUS web UI (read-only).
    # Per-client calendar-month totals accumulated from app_sum.db rows (USB, survives the firmware history limits).
    "client_month_file": "/opt/var/lib/asus_exporter/client_month.json",
    # Wi-Fi association events and SSH logins counted from the router syslog (read-only, it lives on JFFS);
    # the resume point and the counters are kept on the USB disk.
    "syslog_events_enabled": "yes",
    "syslog_files": "/tmp/syslog.log-1,/tmp/syslog.log",
    "syslog_state_file": "/opt/var/lib/asus_exporter/syslog_events.json",
    "syslog_keep_days": "30",
    # UPnP port mappings made by LAN apps (miniupnpd lease file; empty while UPnP is off).
    "upnp_enabled": "yes",
    "upnp_leases_file": "/tmp/upnp.leases",
    # Resident memory of the monitoring stack and the main router daemons.
    "processes_enabled": "yes",
    "processes_watch": "grafana,prometheus,pihole-FTL,node_exporter,pihole-exporter,pihole-exporter-nbx3,asus_exporter.py,"
                       "asus_speedtest.py,dnsmasq,httpds,httpd,dnsqd,networkmap,conn_diag,amas_lib,cfg_server",
    # USB disk health: ext4 error count and lifetime writes of the filesystem that holds this path (Entware).
    "usb_disk_enabled": "yes",
    "usb_disk_path": "/opt",
    "usb_mounts_file": "/proc/mounts",
    "usb_sys_root": "/sys",
    # SMART of the USB disk (SSDs only; flash sticks have none) through smartctl (Entware smartmontools). The bridge
    # type is tried in order on the first run and kept in the RAM cache; SMART is read every usb_smart_interval_seconds.
    # AiProtection (GTBooster Ark engine, 3006.102.10 on the RT-BE92U): which protections are on, engine running,
    # signature version. Read only: nvram keys and /proc; the Ark tools are never run (arktool segfaults without
    # arguments).
    "aiprotection_enabled": "yes",
    "aiprotection_binary": "/usr/sbin/ark_service",
    "aiprotection_sig_dir": "/tmp/ark/sig",
    # Router services shown as up/down (process names as process_name() resolves them; /proc only).
    # smbd left out on 2026-12-14: Samba was turned off on purpose (SMB1-capable 3.6.25, unused).
    "services_watch": "dnsmasq,pihole-FTL,stubby,dropbear,httpd,httpds,crond,ntp,syslogd,wanduck,networkmap,conn_diag,"
                      "hostapd,avahi-daemon,prometheus,grafana,node_exporter,pihole-exporter-nbx3,asus_speedtest.py",
    # Previous IP -> MAC map of the ARP table, to count address changes (RAM).
    "arp_state_file": "/tmp/asus_exporter_arp.json",
    "dnsmasq_conf": "/etc/dnsmasq.conf",
    # Firewall rule and drop counters (iptables -L, read only).
    "firewall_enabled": "yes",
    "iptables_binary": "/usr/sbin/iptables",
    "ip_binary": "/usr/sbin/ip",
    # Slow-changing facts (NVRAM space, Entware packages and logs, Wi-Fi TX power) read every extra_interval_seconds.
    "extra_enabled": "yes",
    "extra_interval_seconds": "600",
    "extra_cache_file": "/tmp/asus_exporter_extra.json",
    "entware_status_file": "/opt/lib/opkg/status",
    "entware_log_dir": "/opt/var/log",
    # Web response time of the Internet connection (curl timings), every http_probe_interval_seconds; empty = off.
    "http_probe_urls": "https://www.google.com/generate_204,http://connectivitycheck.gstatic.com/generate_204",
    "http_probe_interval_seconds": "300",
    "http_probe_cache_file": "/tmp/asus_exporter_http.json",
    "curl_binary": "/usr/sbin/curl",
    "usb_smart_enabled": "yes",
    "usb_smart_binary": "/opt/sbin/smartctl",
    "usb_smart_device_types": "sntrealtek,sntjmicron,sntasmedia,sat",
    "usb_smart_interval_seconds": "600",
    "usb_smart_cache_file": "/tmp/asus_exporter_smart.json",
    "speedtest_enabled": "yes",
    "speedtest_results_file": "/opt/var/lib/asus_exporter/speedtest.json",
    "speedtest_asus_history": "/jffs/.sys/OOKLA/ookla_history",
    # Live state of a running dashboard test (RAM), written by the test process and read by the listener.
    "speedtest_state_file": "/tmp/asus_speedtest.state.json",
    # asus_speedtest.py service (LAN-only HTTP trigger); empty bind = every IPv4 address of br0,
    # empty origins = http:// and https://<each bind address or lan_hostname>:3000 (Grafana),
    # empty config_url = the firmware's own Ookla config.
    "speedtest_bind": "",
    "speedtest_port": "9620",
    "speedtest_origins": "",
    # HTTPS on the same port (the router's own certificate, as Grafana uses); empty = plain HTTP only.
    # Comma lists, used in pairs: the first cert whose file exists, with the key at the same position.
    "speedtest_tls_cert": "/jffs/ssl/grafana.crt,/etc/cert.pem",
    "speedtest_tls_key": "/jffs/ssl/grafana.key,/etc/key.pem",
    "speedtest_cooldown_seconds": "120",
    "speedtest_timeout_seconds": "180",
    "speedtest_history": "50",
    "speedtest_binary": "/usr/sbin/ookla",
    "speedtest_config_url": "",
    # Latency under load (bufferbloat): pinged every 0.25 s during dashboard speed tests; empty = off.
    "speedtest_bufferbloat_target": "1.1.1.1",
}

MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$")
IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
WL_RADIO_RE = re.compile(r"^wl\d+$")
WL_BSS_RE = re.compile(r"^wl\d+\.\d+$")
NBAND_TO_BAND = {"1": "5GHz", "2": "2.4GHz", "4": "6GHz"}
# /bin first: this firmware ships /usr/sbin/sh (a Broadcom memory-write tool).
SYS_PATH = "/bin:/sbin:/usr/bin:/usr/sbin"

log = logging.getLogger("asus_exporter")


# --------------------------------------------------------------------------
# Metric registry and exposition
# --------------------------------------------------------------------------

def escape_label(value) -> str:
    s = "" if value is None else str(value)
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def format_value(value) -> str | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    if f.is_integer() and abs(f) < 1e15:
        return str(int(f))
    return repr(f)


class Registry:
    """Collects samples grouped by metric family, rejects invalid values."""

    def __init__(self) -> None:
        self._families: dict[str, dict] = {}
        self.rejected = 0

    def add(self, name: str, mtype: str, help_text: str, value, labels=None) -> None:
        fam = self._families.setdefault(
            name, {"type": mtype, "help": help_text, "samples": {}}
        )
        v = format_value(value)
        if v is None:
            self.rejected += 1
            return
        items = tuple(sorted((k, str(lv)) for k, lv in (labels or {}).items()))
        fam["samples"][items] = v  # last write wins, prevents duplicate series

    def gauge(self, name, help_text, value, labels=None):
        self.add(name, "gauge", help_text, value, labels)

    def counter(self, name, help_text, value, labels=None):
        self.add(name, "counter", help_text, value, labels)

    def sample_count(self) -> int:
        return sum(len(f["samples"]) for f in self._families.values())

    def render(self) -> str:
        out = []
        for name in sorted(self._families):
            fam = self._families[name]
            if not fam["samples"]:
                continue
            out.append(f"# HELP {name} {fam['help']}")
            out.append(f"# TYPE {name} {fam['type']}")
            for items in sorted(fam["samples"]):
                v = fam["samples"][items]
                if items:
                    lbl = ",".join(f'{k}="{escape_label(lv)}"' for k, lv in items)
                    out.append(f"{name}{{{lbl}}} {v}")
                else:
                    out.append(f"{name} {v}")
        return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

class SourceError(Exception):
    pass


def run_cmd(args: list[str], timeout: float) -> tuple[int, str]:
    env = dict(os.environ)
    env["PATH"] = SYS_PATH
    env["LC_ALL"] = "C"
    try:
        cp = subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, env=env, check=False,
        )
    except FileNotFoundError as exc:
        raise SourceError(f"command not found: {args[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise SourceError(f"timeout: {args[0]}") from exc
    out = cp.stdout.decode("utf-8", "replace")
    if cp.returncode != 0 and not out:
        out = cp.stderr.decode("utf-8", "replace")
    return cp.returncode, out


def read_text(path: str, max_bytes: int = 4 * 1024 * 1024) -> str:
    # Read in 64 KiB chunks: kernel 5.15 sysctl files (/proc/sys) allocate a buffer the size of the read request and
    # fail with ENOMEM on one 4 MiB read.
    chunks = []
    total = 0
    with open(path, "rb") as fh:
        while total < max_bytes:
            block = fh.read(min(65536, max_bytes - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
    return b"".join(chunks).decode("utf-8", "replace")


def norm_mac(mac) -> str | None:
    if not isinstance(mac, str):
        return None
    mac = mac.strip()
    if not MAC_RE.match(mac):
        return None
    mac = mac.upper()
    if mac == "00:00:00:00:00:00":
        return None
    return mac


def to_int(value, default=None):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def load_json_retry(path: str, retries: int = 2, delay: float = 0.15):
    """networkmap rewrites these files in place; retry on partial reads."""
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            text = read_text(path)
            if not text.strip():
                raise ValueError("empty file")
            return json.loads(text)
        except (OSError, ValueError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(delay)
    raise SourceError(f"{os.path.basename(path)}: {type(last_exc).__name__}")


# --------------------------------------------------------------------------
# Parsers (pure functions, unit tested)
# --------------------------------------------------------------------------


def parse_port_status(data) -> list[dict]:
    """Physical Ethernet ports from the firmware's /tmp/diag_port_status.json (written by conn_diag).

    Only this router's own node is read (the first node; AiMesh nodes would follow it). Keys: W0 = 10G port,
    L1..L4 = 2.5G ports. Returns [{port, label, up, rate, max_rate, ifname}] in chassis order."""
    out = []
    nodes = (data or {}).get("port_info") or {}
    if not isinstance(nodes, dict) or not nodes:
        return out
    ports = next(iter(nodes.values())) or {}
    order = lambda k: (0 if k.startswith("W") else 1, k)
    for key in sorted(ports, key=order):
        p = ports[key]
        if not isinstance(p, dict) or not re.match(r"^[WL]\d+$", key):
            continue
        out.append({"port": key, "label": str(p.get("ui_display") or key), "up": 1 if to_int(p.get("is_on"), 0) == 1 else 0,
                    "rate": max(to_int(p.get("link_rate"), 0), 0), "max_rate": max(to_int(p.get("max_rate"), 0), 0),
                    "ifname": str(p.get("ifname") or "")})
    return out

def parse_chanspec(text: str) -> dict:
    """'6 (0x1006)' / '44/80 (0xe22a)' / '6g69/160 (0x694f)' / '36l' / '6g37/320-1'."""
    s = text.strip().split()[0] if text.strip() else ""
    m = re.match(r"^(?:(2g|5g|6g))?(\d+)(?:/(\d+)(?:-\d+)?|([lu]))?$", s)
    if not m:
        return {}
    prefix, chan, bw, sb = m.groups()
    if bw:
        width = int(bw)
    elif sb:
        width = 40
    else:
        width = 20
    band = {"2g": "2.4GHz", "5g": "5GHz", "6g": "6GHz"}.get(prefix or "")
    if not band:
        band = "2.4GHz" if int(chan) <= 14 else "5GHz"
    return {"chanspec": s, "channel": int(chan), "width_mhz": width, "band_hint": band}


def parse_chanim_stats(text: str) -> dict:
    lines = [ln.split() for ln in text.splitlines() if ln.strip()]
    header = None
    for i, cols in enumerate(lines):
        if cols and cols[0] == "chspec":
            header = cols
            if i + 1 < len(lines):
                vals = lines[i + 1]
                if len(vals) >= len(header) - 1:
                    return dict(zip(header, vals))
    return {}


def parse_sta_info(text: str) -> dict:
    r: dict = {}

    def grab(pattern, conv=int, key=None):
        m = re.search(pattern, text, re.MULTILINE)
        if m:
            try:
                r[key] = conv(m.group(1))
            except ValueError:
                pass

    grab(r"^\s*idle (\d+) seconds", key="idle_seconds")
    grab(r"^\s*in network (\d+) seconds", key="connected_seconds")
    grab(r"^\s*tx total bytes: (\d+)", key="tx_bytes")
    grab(r"^\s*rx data bytes: (\d+)", key="rx_bytes")
    grab(r"^\s*tx total pkts: (\d+)", key="tx_packets")
    grab(r"^\s*rx data pkts: (\d+)", key="rx_packets")
    grab(r"^\s*tx failures: (\d+)", key="tx_failures")
    grab(r"^\s*tx pkts retries: (\d+)", key="tx_retries")
    grab(r"^\s*tx total pkts sent: (\d+)", key="tx_packets_sent")
    grab(r"^\s*rate of last tx pkt: (\d+) kbps", key="tx_rate_kbps")
    grab(r"^\s*rate of last rx pkt: (\d+) kbps", key="rx_rate_kbps")
    grab(r"^smoothed rssi: (-?\d+)", key="rssi_dbm")
    grab(r"^link bandwidth = (\d+) MHZ", key="link_bandwidth_mhz")
    grab(r"^Max Rate = (\d+) Mbps", key="max_rate_mbps")
    grab(r"^\s*auth: (\S+)", conv=str, key="auth")
    grab(r"^\s*chanspec (\S+)", conv=str, key="chanspec")

    if "rssi_dbm" not in r or r["rssi_dbm"] == 0:
        m = re.search(r"per antenna average rssi of rx data frames:([-\d\s]+)", text)
        if m:
            vals = [int(v) for v in m.group(1).split() if v.lstrip("-").isdigit() and int(v) != 0]
            if vals:
                r["rssi_dbm"] = max(vals)
            else:
                r.pop("rssi_dbm", None)
    m = re.search(r"per antenna noise floor:([-\d\s]+)", text)
    if m:
        vals = [int(v) for v in m.group(1).split() if v.lstrip("-").isdigit() and int(v) != 0]
        if vals:
            r["noise_dbm"] = round(sum(vals) / len(vals))

    m = re.search(r"^\s*state:(.*)$", text, re.MULTILINE)
    if m:
        st = m.group(1).split()
        r["associated"] = 1 if "ASSOCIATED" in st else 0
        r["authorized"] = 1 if "AUTHORIZED" in st else 0

    m = re.search(r"^\s*flags 0x[0-9a-fA-F]+:(.*)$", text, re.MULTILINE)
    flags = m.group(1).split() if m else []
    if "EHT_CAP" in flags:
        r["phy"] = "EHT"
    elif "HE_CAP" in flags:
        r["phy"] = "HE"
    elif "VHT_CAP" in flags:
        r["phy"] = "VHT"
    elif "N_CAP" in flags:
        r["phy"] = "HT"
    elif flags:
        r["phy"] = "legacy"
    m = re.search(r"^\s*flags2 0x[0-9a-fA-F]+:(.*)$", text, re.MULTILINE)
    if m and "MLO" in m.group(1):
        r["mlo_capable"] = 1
    return r


def wifi_generation(phy: str | None, band: str | None) -> str:
    if phy == "EHT":
        return "Wi-Fi 7"
    if phy == "HE":
        return "Wi-Fi 6E" if band == "6GHz" else "Wi-Fi 6"
    if phy == "VHT":
        return "Wi-Fi 5"
    if phy == "HT":
        return "Wi-Fi 4"
    if phy == "legacy":
        return "Legacy"
    return "unknown"


def group_to_band(group: str) -> str | None:
    g = group.upper().replace(".", "")
    if g.startswith("2G") or g.startswith("24G"):
        return "2.4GHz"
    if g.startswith("5G"):
        return "5GHz"
    if g.startswith("6G"):
        return "6GHz"
    return None


def walk_networkmap(data) -> list[dict]:
    """Walk {ROUTER_MAC: {GROUP: {CLIENT_MAC: {...}}}} tolerating odd shapes."""
    out: list[dict] = []
    if not isinstance(data, dict):
        return out
    for node_mac, groups in data.items():
        if not isinstance(groups, dict):
            continue
        for group, clients in groups.items():
            if not isinstance(clients, dict):
                continue
            for cmac, attrs in clients.items():
                mac = norm_mac(cmac)
                if not mac:
                    continue
                out.append({
                    "node": norm_mac(node_mac) or str(node_mac),
                    "group": str(group),
                    "mac": mac,
                    "attrs": attrs if isinstance(attrs, dict) else {},
                })
    return out


def parse_leases(text: str) -> dict:
    leases = {}
    for ln in text.splitlines():
        p = ln.split()
        if len(p) < 4:
            continue
        mac = norm_mac(p[1])
        if not mac:
            continue
        host = "" if p[3] == "*" else p[3]
        leases[mac] = {"ip": p[2], "hostname": host}
    return leases


def parse_leases_detail(text: str) -> list:
    """dnsmasq.leases lines: <expiry> <mac> <ip> <hostname|*> <client-id>. Expiry 0 = infinite; an epoch, or on
    ASUS firmware the seconds left when the file was written (collect_dhcp_pool converts it)."""
    out = []
    for ln in text.splitlines():
        p = ln.split()
        if len(p) < 4 or not norm_mac(p[1]) or not IPV4_RE.match(p[2]):
            continue
        out.append({"expiry": to_int(p[0], 0), "mac": norm_mac(p[1]), "ip": p[2], "host": "" if p[3] == "*" else p[3]})
    return out


def proc_stat_cpu(text: str):
    """utime + stime + cutime + cstime (clock ticks) from /proc/<pid>/stat. The name field may hold spaces and
    parentheses, so split after the last ')'."""
    try:
        f = text[text.rindex(")") + 2:].split()
        return sum(int(x) for x in f[11:15])
    except (ValueError, IndexError):
        return None


def ip_int(ip: str):
    try:
        a = [int(x) for x in ip.split(".")]
    except (AttributeError, ValueError):
        return None
    if len(a) != 4 or any(x < 0 or x > 255 for x in a):
        return None
    return (a[0] << 24) | (a[1] << 16) | (a[2] << 8) | a[3]


def parse_arp_table(text: str) -> tuple:
    """/proc/net/arp: entry counts by (device, state) and the IP -> MAC map of complete entries.
    Flags: 0x0 incomplete, 0x2 complete, 0x4/0x6 permanent."""
    counts, ipmac = {}, {}
    for ln in text.splitlines()[1:]:
        p = ln.split()
        if len(p) < 6:
            continue
        ip, flags, mac, dev = p[0], p[2], p[3], p[5]
        f = int(flags, 16) if re.match(r"^0x[0-9a-fA-F]+$", flags) else 0
        state = "permanent" if f & 0x4 else "complete" if f & 0x2 else "incomplete"
        counts[(dev, state)] = counts.get((dev, state), 0) + 1
        if state != "incomplete" and norm_mac(mac):
            ipmac[ip] = norm_mac(mac)
    return counts, ipmac


def parse_nvram_size(text: str):
    """`nvram show` prints "size: 171786 bytes (90358 left)" on stderr; returns (used, free) or None."""
    m = re.search(r"size:\s*(\d+)\s*bytes\s*\((\d+)\s*left\)", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_txpower(text: str):
    """`wl txpwr_target_max`: "Maximum Tx Power Target (chanspec:0x1006):  24.00  24.00" -> 24.0 dBm."""
    m = re.search(r"Target\s*\([^)]*\):\s*([-\d.\s]+)", text or "")
    if not m:
        return None
    vals = [float(v) for v in m.group(1).split() if re.match(r"^-?\d+(\.\d+)?$", v)]
    return max(vals) if vals else None


DROP_TARGETS = {"DROP", "REJECT", "logdrop", "logreject"}


def parse_iptables(text: str) -> dict:
    """`iptables -L -n -v -x`: per chain the rule count and the packets matched by drop/reject rules (and by the
    policy when it is DROP)."""
    chains, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"^Chain (\S+) \((?:policy (\S+) (\d+) packets|\d+ references)", ln)
        if m:
            cur = chains.setdefault(m.group(1), {"rules": 0, "dropped": 0, "policy": m.group(2) or ""})
            if m.group(2) in DROP_TARGETS:
                cur["dropped"] += int(m.group(3))
            continue
        p = ln.split()
        if cur is None or len(p) < 3 or not p[0].isdigit():
            continue
        cur["rules"] += 1
        if p[2] in DROP_TARGETS:
            cur["dropped"] += int(p[0])
    return chains


def parse_routes(text: str) -> dict:
    """/proc/net/route: route count per interface."""
    out = {}
    for ln in text.splitlines()[1:]:
        p = ln.split()
        if len(p) >= 8:
            out[p[0]] = out.get(p[0], 0) + 1
    return out


def parse_buildinfo(text: str):
    """nvram buildinfo "Sat Dec 12 17:55:51 UTC 2026" -> Unix time, or None."""
    m = re.search(r"[A-Z][a-z]{2} [A-Z][a-z]{2}\s+\d{1,2} \d\d:\d\d:\d\d UTC \d{4}", text or "")
    try:
        return calendar.timegm(time.strptime(re.sub(r"\s+", " ", m.group(0)), "%a %b %d %H:%M:%S UTC %Y")) if m else None
    except ValueError:
        return None


def parse_pihole_dnssec(text: str):
    """pihole.toml -> 1/0 for dns.dnssec (the key of the [dns] table, not of other tables), None when absent."""
    section = ""
    for line in (text or "").splitlines():
        m = re.match(r"\s*\[([^\]]+)\]\s*(#.*)?$", line)
        if m:
            section = m.group(1).strip()
            continue
        m = re.match(r"\s*dnssec\s*=\s*(true|false)\b", line)
        if m and section == "dns":
            return 1 if m.group(1) == "true" else 0
    return None


def parse_failover_state(text: str):
    """asus_dns_failover.sh state "active fails oks since checked" -> dict of ints, or None."""
    p = (text or "").split()
    if len(p) != 5:
        return None
    try:
        active, fails, oks, since, checked = (int(x) for x in p)
    except ValueError:
        return None
    return {"active": active, "fails": fails, "oks": oks, "since": since, "checked": checked}


def parse_curl_timing(text: str):
    """curl -w "%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer}
    %{time_total}" -> dict, or None."""
    p = (text or "").split()
    if len(p) != 6:
        return None
    try:
        code, dns, conn, tls, ttfb, total = int(p[0]), *[float(x) for x in p[1:]]
    except ValueError:
        return None
    return {"code": code, "dns": dns, "connect": conn, "tls": tls, "first_byte": ttfb, "total": total}


def parse_arp(text: str) -> dict:
    arp = {}
    for ln in text.splitlines()[1:]:
        p = ln.split()
        if len(p) < 6:
            continue
        ip, flags, mac, dev = p[0], p[2], p[3], p[5]
        mac = norm_mac(mac)
        if not mac or flags == "0x0":
            continue
        arp.setdefault(mac, {"ip": ip, "device": dev})
    return arp


def parse_neigh(text: str, max_stale: int) -> dict:
    """`ip -s -4 neigh show`: like parse_arp, but drops neighbours that are no longer there. /proc/net/arp flags a
    STALE entry 0x2 (complete) like a live one, and the kernel only garbage-collects it once the table holds more than
    gc_thresh1 (128) entries, so a device that left hours ago keeps a "complete" entry. Kept: REACHABLE, DELAY, PROBE,
    PERMANENT, NOARP, and STALE confirmed within max_stale seconds ("used A/B/C": B = seconds since last confirmed)."""
    arp = {}
    for ln in text.splitlines():
        p = ln.split()
        if len(p) < 4 or "lladdr" not in p or "dev" not in p:
            continue
        state = p[-1].upper()
        if state in ("FAILED", "INCOMPLETE", "NONE"):
            continue
        mac = norm_mac(p[p.index("lladdr") + 1]) if p.index("lladdr") + 1 < len(p) else ""
        dev = p[p.index("dev") + 1] if p.index("dev") + 1 < len(p) else ""
        if not mac or not dev:
            continue
        if state == "STALE":
            used = p[p.index("used") + 1].split("/") if "used" in p and p.index("used") + 1 < len(p) else []
            confirmed = to_int(used[1], -1) if len(used) > 1 else -1
            if confirmed < 0 or confirmed > max_stale:
                continue
        arp.setdefault(mac, {"ip": p[0], "device": dev})
    return arp


def parse_showmacs(text: str, port_map: dict) -> dict:
    fdb = {}
    for ln in text.splitlines():
        p = ln.split()
        if len(p) < 4 or not p[0].isdigit():
            continue
        if p[2] != "no":
            continue
        mac = norm_mac(p[1])
        if not mac:
            continue
        try:
            age = float(p[3])
        except ValueError:
            age = None
        fdb[mac] = {"port": port_map.get(int(p[0]), f"port{p[0]}"), "age": age}
    return fdb


def parse_custom_clientlist(value: str) -> dict:
    names = {}
    for item in value.split("<"):
        parts = item.split(">")
        if len(parts) < 2:
            continue
        mac = norm_mac(parts[1])
        name = parts[0].strip()
        if mac and name and not norm_mac(name):
            names[mac] = name
    return names


def parse_ping(text: str) -> dict:
    r = {}
    m = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received", text)
    if m:
        tx, rx = int(m.group(1)), int(m.group(2))
        if tx > 0:
            r["loss_ratio"] = (tx - rx) / tx
            r["received"] = rx
    m = re.search(r"min/avg/max(?:/mdev)? = ([\d.]+)/([\d.]+)/([\d.]+)", text)
    if m:
        r["rtt_avg_seconds"] = float(m.group(2)) / 1000.0
        r["rtt_max_seconds"] = float(m.group(3)) / 1000.0
    return r


def parse_rstats(data: bytes) -> dict:
    """Tomato RSTATS history: id u32 + pad, daily[62], dailyp, monthly[25], monthlyp.

    data_t = {u32 xtime; u64 counter[2]} aligned to 24 bytes; counter[0]=rx
    (download), counter[1]=tx (upload). xtime = (year-1900)<<16 | (month-1)<<8 | day.
    """
    rec, n_daily, n_monthly = 24, 62, 25
    daily_off = 8
    dailyp_off = daily_off + n_daily * rec  # 1496
    monthly_off = dailyp_off + 8  # 1504
    monthlyp_off = monthly_off + n_monthly * rec  # 2104
    if len(data) < monthlyp_off + 4 or data[:2] != b"RS":
        raise SourceError("rstats: unexpected format")

    def decode(x):
        y, mo, d = ((x >> 16) & 0xFF) + 1900, ((x >> 8) & 0xFF) + 1, x & 0xFF
        return y, mo, d

    def read(off, n, daily):
        rows = {}
        for i in range(n):
            xt, _pad, rx, tx = struct.unpack_from("<IIQQ", data, off + i * rec)
            if xt == 0:
                continue
            y, mo, d = decode(xt)
            if not (2000 <= y <= 2100 and 1 <= mo <= 12):
                continue
            if daily:
                if not 1 <= d <= 31:
                    continue
                key = f"{y:04d}-{mo:02d}-{d:02d}"
            else:
                key = f"{y:04d}-{mo:02d}"
            rows[key] = (rx, tx)
        return rows

    return {"daily": read(daily_off, n_daily, True), "monthly": read(monthly_off, n_monthly, False)}


# --------------------------------------------------------------------------
# Collector
# --------------------------------------------------------------------------

# ---------------------------------------------------------------- service rules
SERVICE_RULES = (
    ("YouTube", ("googlevideo.com", "youtube.com", "ytimg.com", "youtube-nocookie.com", "youtubei.googleapis.com", "yt3.ggpht.com", "youtu.be")),
    ("Netflix", ("netflix.com", "nflxvideo.net", "nflximg.net", "nflxext.com", "nflxso.net")),
    ("TikTok", ("tiktok.com", "tiktokv.com", "byteglb.com", "tiktokv.eu", "byteoversea.net", "tiktokv.us", "tiktokcdn.com", "tiktokcdn-us.com", "byteoversea.com", "ibytedtos.com",
                "ibyteimg.com", "byteimg.com", "ttdns2.com", "bytewlb.akadns.net", "muscdn.com", "tiktokw.us", "bytedance.com", "bytefcdn-oversea.com")),
    ("Instagram", ("instagram.com", "cdninstagram.com")),
    ("WhatsApp", ("whatsapp.net", "whatsapp.com", "wa.me")),
    ("Facebook", ("facebook.com", "fbcdn.net", "facebook.net", "fb.com", "fbsbx.com", "messenger.com")),
    ("Telegram", ("telegram.org", "t.me", "telegram.me", "cdn-telegram.org")),
    ("Spotify", ("spotify.com", "scdn.co", "spotifycdn.com")),
    ("Twitch", ("twitch.tv", "ttvnw.net", "jtvnw.net")),
    ("Disney+", ("disneyplus.com", "dssott.com", "bamgrid.com", "disney-plus.net")),
    ("Prime Video", ("aiv-cdn.net", "primevideo.com", "amazonvideo.com", "aiv-delivery.net")),
    ("Apple", ("apple.com", "icloud.com", "apple-dns.net", "mzstatic.com", "itunes-apple.com.akadns.net", "aaplimg.com", "cdn-apple.com",
               "icloud-content.com", "apple.news", "apple-cloudkit.com", "apple-livephotoskit.com", "itunes.com")),
    ("Microsoft", ("microsoft.com", "office.net", "office.com", "office365.com", "skype.com", "live.com", "windows.com", "windowsupdate.com",
                   "msftconnecttest.com", "azureedge.net", "azure.com", "msedge.net", "bing.com", "outlook.com", "sharepoint.com",
                   "onedrive.com", "microsoftonline.com", "xboxlive.com", "trafficmanager.net", "msn.com", "visualstudio.com", "vscode-cdn.net",
                   "windows.net", "msauth.net", "msftauth.net", "aka.ms", "s-microsoft.com")),
    ("GitHub", ("github.com", "githubusercontent.com", "githubassets.com", "ghcr.io", "github.io")),
    ("Google", ("google.com", "googleapis.com", "gstatic.com", "gvt1.com", "gvt2.com", "googleusercontent.com", "ggpht.com",
                "google-analytics.com", "googletagmanager.com", "doubleclick.net", "googlesyndication.com", "android.com",
                "gmail.com", "1e100.net", "googleadservices.com", "app-measurement.com", "crashlytics.com", "firebaseio.com",
                "google.com.co", "withgoogle.com", "chrome.com", "googledomains.com", "gkecnapps.cn")),
    ("LinkedIn", ("linkedin.com", "licdn.com")),
    ("X (Twitter)", ("twitter.com", "x.com", "twimg.com", "t.co")),
    ("Discord", ("discord.com", "discord.gg", "discordapp.com", "discordapp.net", "discord.media")),
    ("Zoom", ("zoom.us", "zoom.com", "zoomgov.com")),
    ("Steam", ("steampowered.com", "steamcommunity.com", "steamcontent.com", "steamstatic.com", "steamserver.net")),
    ("PlayStation", ("playstation.net", "playstation.com", "sonyentertainmentnetwork.com")),
    ("Nintendo", ("nintendo.net", "nintendo.com")),
    ("Epic Games", ("epicgames.com", "epicgames.dev", "unrealengine.com")),
    ("Roblox", ("roblox.com", "rbxcdn.com")),
    ("Pinterest", ("pinterest.com", "pinimg.com")),
    ("Reddit", ("reddit.com", "redditmedia.com", "redd.it", "redditstatic.com")),
    ("Snapchat", ("snapchat.com", "sc-cdn.net", "snapkit.com", "snap-dev.net")),
    ("ChatGPT", ("openai.com", "chatgpt.com", "oaiusercontent.com", "oaistatic.com")),
    ("Claude", ("anthropic.com", "claude.ai", "claude.com")),
    ("Ubuntu", ("ubuntu.com", "canonical.com", "snapcraft.io", "launchpad.net", "launchpadcontent.net")),
    ("npm", ("npmjs.org", "npmjs.com")),
    ("Docker", ("docker.io", "docker.com")),
    ("Grafana", ("grafana.com", "grafana.net")),
    ("Krisp", ("krisp.ai",)),
    ("Intercom", ("intercom.io", "intercomcdn.com")),
    ("Datadog", ("datadoghq.com", "datadoghq.eu")),
    ("Rapid7", ("rapid7.com",)),
    ("DNSFilter", ("dnsfilter.com", "noriskdomain.net")),
    ("Speedtest", ("speedtest.net", "ookla.com")),
    ("ASUS", ("asus.com", "asuscomm.com")),
    ("Cloudflare", ("cloudflare.com", "cloudflare-dns.com", "one.one.one.one")),
    ("Amazon", ("amazon.com", "media-amazon.com", "ssl-images-amazon.com", "amazon.dev")),
    ("AWS", ("amazonaws.com", "awsstatic.com")),
)
CDN_SUFFIXES = (
    ("Akamai CDN", ("akamaiedge.net", "akamai.net", "akadns.net", "akamaized.net", "edgekey.net", "edgesuite.net", "akamaihd.net")),
    ("CloudFront CDN", ("cloudfront.net",)),
    ("Fastly CDN", ("fastly.net", "fastlylb.net")),
    ("Other CDN", ("llnwd.net", "cdn77.org", "edgecastcdn.net", "b-cdn.net")),
)
_SECOND_LEVEL = {"co", "com", "net", "org", "gov", "edu", "ac", "gob", "mil"}


def _suffix_match(name: str, suffixes) -> bool:
    return any(name == sfx or name.endswith("." + sfx) for sfx in suffixes)


def registrable_domain(name: str) -> str:
    labels = [x for x in name.lower().strip(".").split(".") if x]
    if len(labels) <= 2:
        return ".".join(labels)
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _suffix_index(rules) -> dict:
    """suffix -> position of the first rule that lists it."""
    idx: dict[str, int] = {}
    for i, (_, sfx) in enumerate(rules):
        for x in sfx:
            idx.setdefault(x, i)
    return idx


_SERVICE_IDX = _suffix_index(SERVICE_RULES)
_CDN_IDX = _suffix_index(CDN_SUFFIXES)


def _dot_suffixes(name: str):
    """The name and every part after one of its dots: exactly the suffixes _suffix_match accepts."""
    yield name
    i = name.find(".")
    while i >= 0:
        yield name[i + 1:]
        i = name.find(".", i + 1)


def classify_names(names) -> str:
    """Service for an IP given every DNS name seen for it (queried names and CNAMEs).
    First matching rule in SERVICE_RULES order, else the shortest non-CDN name's domain, else the CDN.
    Dictionary lookups per name suffix: scanning every rule for every name cost 0.6 s per run (1900 IPs)."""
    clean = [str(n).lower().strip(".") for n in names if n]
    best = cdn = None
    non_cdn = []
    for n in clean:
        is_cdn = False
        for x in _dot_suffixes(n):
            i = _SERVICE_IDX.get(x)
            if i is not None and (best is None or i < best):
                best = i
            j = _CDN_IDX.get(x)
            if j is not None:
                is_cdn = True
                if cdn is None or j < cdn:
                    cdn = j
        if not is_cdn:
            non_cdn.append(n)
    if best is not None:
        return SERVICE_RULES[best][0]
    if non_cdn:
        return registrable_domain(sorted(non_cdn, key=len)[0])
    if cdn is not None:
        return CDN_SUFFIXES[cdn][0]
    return ""


def ip_from_le_int(v) -> str:
    """dnsqd stores IPv4 as the in_addr bytes read as a little-endian integer."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        return ""
    if v <= 0 or v > 0xFFFFFFFF:
        return ""
    return f"{v & 255}.{(v >> 8) & 255}.{(v >> 16) & 255}.{(v >> 24) & 255}"


def is_private_ipv4(ip: str) -> bool:
    try:
        a, b, _, _ = (int(x) for x in ip.split("."))
    except ValueError:
        return True
    return (a in (10, 127, 0) or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)
            or (a == 169 and b == 254) or (a == 100 and 64 <= b <= 127) or a >= 224)


def parse_ct_flow(line: str):
    """Return (key, proto, src, dst, dport, up_bytes, down_bytes) for an IPv4 conntrack line, else None."""
    p = line.split()
    if len(p) < 8 or p[0] != "ipv4":
        return None
    proto = p[2]
    kv = [t.split("=", 1) for t in p if "=" in t]
    orig: dict = {}
    reply: dict = {}
    for k, v in kv:
        if k == "src" and "src" in orig:
            target = reply
        else:
            target = reply if reply else orig
        if k in target:
            continue
        target[k] = v
    try:
        up = int(orig.get("bytes", "x"))
        down = int(reply.get("bytes", "x"))
    except ValueError:
        return None
    src, dst = orig.get("src", ""), orig.get("dst", "")
    sport, dport = orig.get("sport", ""), orig.get("dport", "")
    key = f"{proto}|{src}|{sport}|{dst}|{dport}"
    return key, proto, src, dst, dport, up, down


_LOG_RE = re.compile(r"\]: (?:reply|cached|cached-stale|config|/\S+) (\S+) is (\S+)$")


def parse_dns_log(lines, chain=None):
    """dnsmasq log-queries lines -> {ip: set(names)}; CNAME chains are attributed to every IP they end in."""
    out: dict[str, set] = {}
    chain = list(chain or [])
    last_ip = ""          # name of the previous address answer ("" after a CNAME or other line)
    for ln in lines:
        m = _LOG_RE.search(ln.rstrip("\n"))
        if not m:
            if "]: query[" in ln or "]: forwarded " in ln:
                chain, last_ip = [], ""
            continue
        name, val = m.group(1).lower(), m.group(2)
        if val == "<CNAME>":
            if last_ip:
                chain = []
            chain.append(name)
            last_ip = ""
        elif IPV4_RE.match(val):
            if last_ip and name != last_ip:
                chain = []    # a new answer, not more addresses of the same chain end
            out.setdefault(val, set()).update(chain + [name])
            last_ip = name
        else:
            chain, last_ip = [], ""
    return out, chain


VPN_PORTS = {("udp", "51820"): "WireGuard VPN", ("udp", "1194"): "OpenVPN", ("tcp", "1194"): "OpenVPN",
             ("udp", "500"): "IPsec VPN", ("udp", "4500"): "IPsec VPN", ("udp", "1701"): "L2TP VPN",
             ("tcp", "1723"): "PPTP VPN", ("udp", "4501"): "GlobalProtect VPN"}


_CDN_LABELS = {svc for svc, _ in CDN_SUFFIXES}


def is_weak_service(svc: str) -> bool:
    """Labels worth re-evaluating when better DNS data shows up."""
    return svc.startswith("Unresolved") or svc in _CDN_LABELS


_KIND_RE = (
    ("watch", re.compile(r"watch", re.I)),
    ("printer", re.compile(r"printer|epson|canon|brother|laserjet|deskjet|officejet", re.I)),
    ("server", re.compile(r"vmware|virtualbox|proxmox|server|\bnas\b|synology|raspberry", re.I)),
    ("tablet", re.compile(r"ipad|tab|kindle", re.I)),
    ("phone", re.compile(r"iphone|phone|pixel|galaxy|oneplus|android|xiaomi|redmi|moto|honor|huawei|poco|realme|oppo|vivo", re.I)),
    ("tv", re.compile(r"tv|chromecast|roku|fire|shield|apple-tv|appletv|bravia", re.I)),
    ("console", re.compile(r"xbox|playstation|ps[45]|switch|nintendo", re.I)),
    ("laptop", re.compile(r"thinkpad|laptop|macbook|notebook|desktop|pc|imac|mac-|zenbook|vivobook|asus|surface", re.I)),
)
# networkmap 'type' codes verified on this router: 10 = iPhone, 21 = iPad.
_NM_TYPE_KIND = {10: "phone", 21: "tablet"}
# networkmap 'os_type': 1 = Android, 2 = Windows, 5 = iOS (verified against the devices on this LAN).
_NM_OS_KIND = {1: "phone", 2: "laptop", 5: "phone"}


def device_kind(name: str, nm: dict | None = None) -> tuple[str, str]:
    """Icon family for a client and where it came from. The user's name wins over firmware guesses."""
    for kind, rx in _KIND_RE:
        if name and rx.search(name):
            return kind, "name"
    nm = nm or {}
    if to_int(nm.get("type"), 0) in _NM_TYPE_KIND:
        return _NM_TYPE_KIND[to_int(nm.get("type"), 0)], "networkmap type"
    vc = str(nm.get("vendorclass") or "")
    if vc.startswith("MSFT"):
        return "laptop", "dhcp vendor class"
    if vc.startswith("android-dhcp"):
        return "phone", "dhcp vendor class"
    if to_int(nm.get("os_type"), 0) in _NM_OS_KIND:
        return _NM_OS_KIND[to_int(nm.get("os_type"), 0)], "networkmap os"
    if "intel" in str(nm.get("vendor") or "").lower():
        return "laptop", "mac vendor"
    return "generic", "none"


_PLACEHOLDER_RE = re.compile(r"^(android-dhcp-\d+|MSFT \d+(\.\d+)?|dhcpcd-[\w.:-]+|udhcp \S+)$", re.I)


def is_placeholder_name(name: str, entry: dict | None = None) -> bool:
    """networkmap falls back to the MAC vendor or the DHCP vendor class when it has no real name."""
    n = name.strip()
    e = entry or {}
    if _PLACEHOLDER_RE.match(n):
        return True
    if any(n.lower() == str(e.get(k) or "").strip().lower() for k in ("vendor", "vendorclass") if e.get(k)):
        return True
    # A truncated vendor ("Hon Hai" for "Hon Hai Precision...") that did not come from the device's own DHCP name.
    vendor = str(e.get("vendor") or "").lower()
    return bool(vendor) and vendor.startswith(n.lower()) and "leases" not in str(e.get("name_src") or "")


# networkmap 'os_type' names (codes verified on this LAN) and DHCP vendor-class hints, for the new-device details.
_NM_OS_NAME = {1: "Android", 2: "Windows", 5: "iOS"}


def firmware_os_hint(nm: dict | None) -> tuple[str, str]:
    nm = nm or {}
    if to_int(nm.get("os_type"), 0) in _NM_OS_NAME:
        return _NM_OS_NAME[to_int(nm.get("os_type"), 0)], "networkmap"
    vc = str(nm.get("vendorclass") or "")
    if vc.startswith("MSFT"):
        return "Windows", "dhcp vendor class"
    if vc.startswith("android-dhcp"):
        return "Android", "dhcp vendor class"
    if vc.startswith("dhcpcd"):
        return "Linux", "dhcp vendor class"
    return "", ""


def nmap_argv(binary: str, ip: str, out: str, timeout: int) -> list:
    """OS detection + light service versions on the 100 most common TCP ports. Needs root (raw sockets)."""
    return [binary, "-n", "-O", "--osscan-guess", "--max-os-tries", "1", "-sV", "--version-light", "-F", "-T4",
            "--host-timeout", f"{max(30, timeout)}s", "-oX", out, ip]


def parse_nmap_xml(text: str) -> dict | None:
    """Summary of one host from nmap -oX output; None while nmap is still writing it."""
    import xml.etree.ElementTree as ET
    if "</nmaprun>" not in text:
        return None
    root = ET.fromstring(text)
    res = {"os": "", "os_accuracy": 0, "os_family": "", "device_type": "", "ports": "", "mac_vendor": "", "up": False}
    host = root.find("host")
    if host is None:
        return res
    st = host.find("status")
    res["up"] = st is not None and st.get("state") == "up"
    for a in host.findall("address"):
        if a.get("addrtype") == "mac" and a.get("vendor"):
            res["mac_vendor"] = a.get("vendor")[:60]
    om = host.find("os/osmatch")
    if om is not None:
        res["os"] = (om.get("name") or "")[:100]
        res["os_accuracy"] = to_int(om.get("accuracy"), 0)
        oc = om.find("osclass")
        if oc is not None:
            res["os_family"] = " ".join(x for x in (oc.get("vendor"), oc.get("osfamily")) if x)[:60]
            res["device_type"] = (oc.get("type") or "")[:40]
    ports = []
    for prt in host.findall("ports/port"):
        state = prt.find("state")
        if state is None or state.get("state") != "open":
            continue
        svc = prt.find("service")
        desc = ""
        if svc is not None:
            desc = svc.get("product") or svc.get("name") or ""
            if svc.get("devicetype") and not res["device_type"]:
                res["device_type"] = svc.get("devicetype")[:40]
            if svc.get("ostype") and not res["os"]:
                res["os"], res["os_accuracy"] = svc.get("ostype")[:100], 0
        ports.append(f"{prt.get('portid')}/{desc}" if desc else str(prt.get("portid")))
    res["ports"] = ", ".join(ports[:12])[:200]
    return res


# "prog[pid]: message"; a few lines have no "prog:" ("syslogd exiting"): then the whole text is the prog.
_SYSLOG_RE = re.compile(r"^([A-Z][a-z]{2})\s+(\d{1,2}) (\d\d):(\d\d):(\d\d) ([^:\[]+)(?:\[\d+\])?(?:: (.*))?$")
_HOSTAPD_RE = re.compile(r"^(wl\d\.\d+): STA ([0-9A-Fa-f:]{17}) IEEE 802\.11: (associated|disassociated|deauthenticated)(.*)$")
_MLO_FAIL_RE = re.compile(r"MLO ERROR .*Assoc processingfailure for ([0-9A-Fa-f:]{17})")
_SSH_OK_RE = re.compile(r"^(Pubkey|Password) auth succeeded for '[^']*'.* from ([0-9.]+):\d+")
_SSH_BAD_RE = re.compile(r"^Bad (?:PAM )?password attempt for '[^']*' from ([0-9.]+):\d+")
_SSH_EXIT_RE = re.compile(r"^Exit before auth from <([0-9.]+):\d+>: \(user '[^']*', (\d+) fails?\)")
_SSH_NOUSER_RE = re.compile(r"^Login attempt for nonexistent user from ([0-9.]+):\d+")
_WEB_LOGIN_RE = re.compile(r"^\[LOGIN\]\[\w+\]\[(\w+)\] (successful|failed|captcha error) \(([0-9.]+)\)")
_WAN_MSG = {"WAN(0) link down.": "link_down", "WAN(0) link up.": "link_up", "WAN was restored.": "restored"}
_MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}


def syslog_ts(mon: str, day: str, hh: str, mm: str, ss: str, now: float) -> int | None:
    """BusyBox syslog has no year: assume this year, or last year for a date ahead of now (pre-NTP boot lines)."""
    if mon not in _MONTHS:
        return None
    year = time.localtime(now).tm_year
    for y in (year, year - 1):
        try:
            ts = int(time.mktime((y, _MONTHS[mon], int(day), int(hh), int(mm), int(ss), 0, 0, -1)))
        except (OverflowError, ValueError):
            return None
        if ts <= now + 86400:
            return ts
    return None


def syslog_event(prog: str, msg: str) -> tuple | None:
    """('wifi', mac, ifname, event), ('login', service, result, method, source_ip, count) or ('wan', event) for the
    lines we count. WAN events: link_down / link_up / restored (wanduck) and boot (kernel start = router reboot)."""
    if prog.endswith("_Connection") and prog.startswith("WAN("):
        ev = _WAN_MSG.get(msg.strip())
        return ("wan", ev) if ev else None
    if prog == "hostapd":
        m = _HOSTAPD_RE.match(msg)
        if m:
            ifn, mac, kind, rest = m.groups()
            event = ("connect" if kind == "associated" else "inactivity" if "inactivity" in rest
                     else "deauth" if kind == "deauthenticated" else "disconnect")
            return ("wifi", mac.upper(), ifn, event)
    elif prog == "kernel":
        if msg.startswith("Booting Linux"):
            return ("wan", "boot")
        m = _MLO_FAIL_RE.search(msg)
        if m:
            return ("wifi", m.group(1).upper(), "", "mlo_assoc_fail")
    elif prog == "dropbear":
        m = _SSH_OK_RE.match(msg)
        if m:
            return ("login", "ssh", "ok", m.group(1).lower(), m.group(2), 1)
        m = _SSH_BAD_RE.match(msg) or _SSH_NOUSER_RE.match(msg)
        if m:
            return ("login", "ssh", "failed", "password", m.group(1), 1)
        m = _SSH_EXIT_RE.match(msg)
        if m and int(m.group(2)) > 0:
            return ("login", "ssh", "failed", "any", m.group(1), int(m.group(2)))
    elif prog == "HTTPD":
        m = _WEB_LOGIN_RE.match(msg)
        if m:
            return ("login", "webui", "ok" if m.group(2) == "successful" else "failed", m.group(1).lower(), m.group(3), 1)
    return None


# FTL query status codes (docs.pi-hole.net/database/query-database): how each query was answered.
_PIHOLE_BLOCKED = {1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18}
_PIHOLE_CACHE = {3, 14, 17}
_PIHOLE_FORWARD = {2, 12, 13}


# Pi-hole query database codes (docs.pi-hole.net/database/query-database, domain-database)
PIHOLE_DNSSEC = {0: "unknown", 1: "secure", 2: "insecure", 3: "bogus", 4: "abandoned", 5: "truncated"}
PIHOLE_ADLIST_STATUS = {1: "downloaded", 2: "unchanged", 3: "unavailable, local copy used", 4: "unavailable, no local copy"}
PIHOLE_DOMAINLIST_TYPE = {0: "Your exact allowlist", 1: "Your exact denylist", 2: "Your regex allowlist", 3: "Your regex denylist"}
# Blocked without a list: why (status codes of the query database)
PIHOLE_UNLISTED_BLOCK = {6: "Blocked by the upstream", 7: "Blocked by the upstream", 8: "Blocked by the upstream",
                         18: "Blocked by the upstream", 15: "Database busy", 16: "Special domains (Private Relay, canary)"}
# Reply time buckets of forwarded queries (upper bound in seconds, label)
PIHOLE_REPLY_BUCKETS = ((0.01, "under 10 ms"), (0.025, "10-25 ms"), (0.05, "25-50 ms"), (0.1, "50-100 ms"),
                        (0.25, "100-250 ms"), (None, "over 250 ms"))


def pihole_adlist_name(address: str, comment) -> str:
    """Short name of a subscribed list: its comment, else the file name of its URL (hagezi .../pro.plus.txt -> pro.plus)."""
    if comment and str(comment).strip():
        return str(comment).strip()[:48]
    path = str(address or "").split("?")[0].rstrip("/")
    seg = path.rsplit("/", 1)[-1] or path
    for ext in (".txt", ".list", ".hosts", ".conf"):
        if seg.endswith(ext):
            seg = seg[: -len(ext)]
    owner = "HaGeZi " if "hagezi" in path.lower() else ""
    return (owner + seg)[:48]


def pihole_list_label(list_id, adlists: dict, dltypes: dict) -> str:
    """Which list matched a query: list_id >= 0 is a domainlist row, -2 - id an adlist (Pi-hole's own encoding)."""
    if list_id is None:
        return ""
    lid = int(list_id)
    if lid >= 0:
        return PIHOLE_DOMAINLIST_TYPE.get(dltypes.get(lid), "Your lists")
    if lid <= -2:
        return adlists.get(-2 - lid, f"list {-2 - lid}")
    return ""


def pihole_is_threat_list(address, comment, patterns: str) -> bool:
    """A subscribed list counts as a threat feed when a configured word is in its URL or comment."""
    text = f"{address or ''} {comment or ''}".lower()
    return any(w.strip() and w.strip().lower() in text for w in str(patterns or "").split(","))


def parse_pihole_settings(text: str):
    """pihole.toml -> ({setting: number}, {setting: text}, {record type: count}); booleans become 0/1."""
    import tomllib
    try:
        cfg = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, ValueError):
        return None
    def get(path):
        cur = cfg
        for part in path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
        return cur
    nums, info = {}, {}
    for key in PIHOLE_SETTING_NUM:
        v = get(key)
        if isinstance(v, bool):
            nums[key] = 1 if v else 0
        elif isinstance(v, (int, float)):
            nums[key] = v
    for key in PIHOLE_SETTING_TEXT:
        v = get(key)
        if isinstance(v, str):
            info[key] = v[:80]
    ups = get("dns.upstreams")
    if isinstance(ups, list):
        nums["dns.upstreams"] = len(ups)
    recs = {}
    for key, typ in (("dns.hosts", "A"), ("dns.cnameRecords", "CNAME")):
        v = get(key)
        recs[typ] = len(v) if isinstance(v, list) else 0
    return nums, info, recs


PIHOLE_SETTING_NUM = ("dns.blocking.active", "dns.queryLogging", "dns.dnssec", "dns.rateLimit.count", "dns.rateLimit.interval",
                      "dns.cache.size", "dns.bogusPriv", "dns.domainNeeded", "dns.specialDomains.iCloudPrivateRelay",
                      "dns.specialDomains.mozillaCanary", "dhcp.active", "misc.privacylevel", "database.maxDBdays",
                      "ntp.ipv4.active", "ntp.ipv6.active", "ntp.sync.active")
PIHOLE_SETTING_TEXT = ("dns.blocking.mode", "dns.domain.name", "dns.listeningMode", "ntp.sync.server")


def parse_vts_rulelist(text: str) -> list[dict]:
    """ASUS port forwarding rules (nvram vts_rulelist): <name>external port>internal ip>internal port>protocol>source>..."""
    rules = []
    for entry in str(text or "").split("<"):
        f = entry.split(">")
        if len(f) < 4 or not any(x.strip() for x in f):
            continue
        rules.append({"name": f[0][:40], "external_port": f[1][:20], "internal_ip": f[2][:40],
                      "internal_port": f[3][:20], "protocol": (f[4] if len(f) > 4 else "")[:10],
                      "source": (f[5] if len(f) > 5 else "")[:40]})
    return rules


# Router settings exported read only: nvram key -> (setting label, how to read it). Never keys that hold secrets.
ROUTER_BSS_SETTINGS = {"closed": "hidden_ssid", "ap_isolate": "client_isolation", "mfp": "pmf", "wpa_gtk_rekey": "group_rekey_seconds",
                       "bss_maxassoc": "max_clients", "wmf_bss_enable": "multicast_enhancement", "macmode": "mac_filter",
                       "rrm": "neighbor_report_80211k", "wps_mode": "wps", "bw_enabled": "speed_limit", "bw_dl": "speed_limit_down_kbps",
                       "bw_ul": "speed_limit_up_kbps", "lanaccess": "intranet_access", "expire": "access_time_limit_seconds"}
ROUTER_BSS_TEXT = ("auth_mode_x", "crypto", "akm", "sae_groups")
ROUTER_RADIO_SETTINGS = {"dtim": "dtim_period", "bcn": "beacon_interval_ms", "user_rssi": "roaming_assistant_dbm",
                         "wme_apsd": "uapsd", "timesched": "wifi_schedule", "igs": "igmp_snooping", "11be": "wifi7",
                         "mumimo": "mu_mimo", "ofdma": "ofdma", "txbf": "beamforming", "txpower": "transmit_power_percent",
                         "mfp": "pmf"}
ROUTER_SETTINGS = {"smart_connect_x": "band_steering", "mld_enable": "mlo", "ddns_enable_x": "ddns", "ddns_wildcard_x": "ddns_wildcard",
                   "qos_enable": "qos", "qos_type": "qos_type", "qos_ibw": "qos_download_kbps", "qos_obw": "qos_upload_kbps",
                   "ntp_ready": "ntp_synced", "ntpd_enable": "ntp_server", "ntpd_server_redir": "ntp_redirect",
                   "dnspriv_enable": "dns_over_tls", "vts_enable_x": "port_forwarding", "snmpd_enable": "snmp", "snmpd_wan": "snmp_wan",
                   "log_port": "remote_syslog_port", "log_level": "syslog_level", "sshd_enable": "ssh", "sshd_port": "ssh_port",
                   "misc_http_x": "web_access_from_wan", "http_enable": "web_protocol", "wps_enable": "wps",
                   "fw_enable_x": "firewall", "fw_dos_x": "dos_protection", "misc_ping_x": "respond_ping_from_wan",
                   "wan0_dnsenable_x": "wan_dns_automatic", "enable_ftp": "ftp", "enable_samba": "samba",
                   "wgs_enable": "wireguard_server", "wgs_port": "wireguard_server_port", "vpn_server1_state": "openvpn_server1_state",
                   "vpn_server2_state": "openvpn_server2_state", "vpn_server1_port": "openvpn_server1_port", "ipsec_server_enable": "ipsec_server",
                   "sr_enable_x": "static_routes", "autofw_enable_x": "port_trigger", "dnsfilter_enable_x": "dns_director",
                   "dnsfilter_mode": "dns_director_mode", "jumbo_frame_enable": "jumbo_frames", "url_enable_x": "url_filter",
                   "keyword_enable_x": "keyword_filter", "fw_pt_pptp": "nat_passthrough_pptp", "fw_pt_l2tp": "nat_passthrough_l2tp",
                   "fw_pt_ipsec": "nat_passthrough_ipsec", "fw_pt_rtsp": "nat_passthrough_rtsp", "fw_pt_h323": "nat_passthrough_h323",
                   "fw_pt_sip": "nat_passthrough_sip", "MULTIFILTER_ALL": "parental_controls",
                   **{f"wgc{i}_enable": f"wireguard_client{i}" for i in range(1, 6)},
                   **{f"vpn_client{i}_state": f"openvpn_client{i}_state" for i in range(1, 6)}}
ROUTER_TEXT = {"ddns_server_x": "ddns_provider", "ddns_hostname_x": "ddns_hostname", "ddns_return_code_chk": "ddns_status",
               "ntp_server0": "ntp_server0", "ntp_server1": "ntp_server1", "time_zone": "time_zone", "ipv6_service": "ipv6",
               "log_ipaddr": "remote_syslog_server", "wl0_country_code": "wifi_country", "dnsfilter_custom1": "dns_director_server1",
               "dnsfilter_custom2": "dns_director_server2", "dnsfilter_custom3": "dns_director_server3", "dmz_ip": "dmz_ip",
               "switch_wantag": "iptv_profile"}
# nvram lists exported as a count of entries ("<a>b<c>d" -> 2)
ROUTER_COUNTS = {"sr_rulelist": "static_route_rules", "autofw_rulelist": "port_trigger_rules", "dnsfilter_rulelist": "dns_director_client_rules",
                 "wollist": "wake_on_lan_devices", "MULTIFILTER_MAC": "parental_controls_clients"}


def parse_sdn_networks(sdn_rl: str, subnet_rl: str, vlan_rl: str, nv: dict) -> list[dict]:
    """Custom networks of Guest Network Pro / SDN (the main LAN and its backhaul profiles have no own subnet).
    Field order as the router's /www/SDN/sdn.js reads them."""
    rows = lambda t: [e.split(">") for e in str(t or "").split("<") if e.strip()]
    subnets = {f[0]: f for f in rows(subnet_rl) if len(f) >= 10}
    vlans = {f[0]: f[1] for f in rows(vlan_rl) if len(f) >= 2}
    out = []
    for f in rows(sdn_rl):
        if len(f) < 6 or f[4] in ("", "0") or f[4] not in subnets:
            continue
        sn = subnets[f[4]]
        out.append({"name": f[1][:40], "enabled": "yes" if f[2] == "1" else "no", "vlan": vlans.get(f[3], ""),
                    "bridge": sn[1][:16], "gateway": sn[2][:40], "netmask": sn[3][:40], "dhcp": "yes" if sn[4] == "1" else "no",
                    "dhcp_start": sn[5][:40], "dhcp_end": sn[6][:40], "lease_seconds": sn[7][:10], "dns": sn[9].strip(",")[:80],
                    "ssid": nv.get(f"apg{f[5]}_ssid", "")[:64] if f[5] not in ("", "0") else ""})
    return out


def count_nvram_list(text: str, sep: str = "<") -> int:
    return len([e for e in str(text or "").split(sep) if e.strip(" <>")])


def router_setting_value(key: str, raw: str):
    """nvram text -> number for a setting; None when unset or not numeric (then it is not exported)."""
    v = str(raw or "").strip()
    if key == "macmode":
        return 0 if v in ("", "disabled") else 1
    if key in ("wps_mode",):
        return 1 if v == "enabled" else 0
    if key in ("lanaccess", "wme_apsd"):
        return 1 if v == "on" else 0
    if key == "rrm":
        try:
            return 1 if int(v, 0) else 0
        except ValueError:
            return None
    try:
        return float(v) if "." in v else int(v)
    except ValueError:
        return None


def pihole_message_text(mtype: str, message, b1, b2, b3, name: str = "") -> str:
    """One readable line for an entry of Pi-hole's diagnosis messages (table message)."""
    mtype, message = str(mtype or ""), str(message or "")
    if mtype == "RATE_LIMIT":
        who = name or message
        return f"{who} sent more than {b1} queries in {b2} s: Pi-hole stopped answering it for a while"[:160]
    if mtype == "LOAD":
        return f"Router load {b1} on {b2} cores: Pi-hole warns when the load passes the core count"[:160]
    return message[:160]


def pihole_status_category(status: int) -> str:
    return ("blocked" if status in _PIHOLE_BLOCKED else "cache" if status in _PIHOLE_CACHE
            else "forwarded" if status in _PIHOLE_FORWARD else "other")


def parse_sockstat(text: str) -> dict:
    """/proc/net/sockstat as {(protocol, field): int}. Implausible values are skipped: this router's kernel reports
    FRAG memory as a wrapped negative number (18446744073709545216), which makes node_exporter's whole sockstat
    collector fail."""
    out = {}
    for line in text.splitlines():
        proto, _, rest = line.partition(":")
        parts = rest.split()
        for key, val in zip(parts[::2], parts[1::2]):
            if val.isdigit() and int(val) < 1 << 62:
                out[(proto.strip(), key)] = int(val)
    return out


def parse_upnp_leases(text: str) -> list:
    """miniupnpd lease lines: PROTO:EXT_PORT:IP:INT_PORT:EXPIRY:DESCRIPTION."""
    out = []
    for ln in text.splitlines():
        parts = ln.strip().split(":", 5)
        if len(parts) >= 4 and parts[0].upper() in ("TCP", "UDP") and parts[1].isdigit() and parts[3].isdigit():
            out.append({"protocol": parts[0].upper(), "external_port": parts[1], "ip": parts[2],
                        "internal_port": parts[3], "description": (parts[5] if len(parts) > 5 else "")[:60]})
    return out


def cpu_seconds() -> float:
    """CPU used by this process and the commands it already waited for (user + system)."""
    t = os.times()
    return t.user + t.system + t.children_user + t.children_system


def process_name(comm: str, cmdline: list) -> str:
    """Readable process name: musl-loader wrapped binaries and python scripts are named by their target."""
    if comm.startswith("ld-musl") or comm.startswith("python"):
        skip = False
        for a in cmdline[1:]:
            if skip:
                skip = False
                continue
            if a in ("--library-path", "--preload", "--argv0"):
                skip = True
                continue
            if a == "-m":         # python3 -m asus_exporter: same name as the script it runs
                skip = True
                i = cmdline.index(a)
                if i + 1 < len(cmdline) and cmdline[i + 1]:
                    return os.path.basename(cmdline[i + 1]) + ".py"
                continue
            if a and not a.startswith("-"):
                return os.path.basename(a)
    return comm


def pid_is(pid: int, comm: str) -> bool:
    try:
        with open(f"/proc/{int(pid)}/comm") as fh:
            return fh.read().strip() == comm
    except (OSError, ValueError):
        return False


def is_private_mac(mac: str) -> bool:
    """Locally administered bit set: randomised/private address (phones, MLO links...)."""
    try:
        return bool(int(mac.split(":")[0], 16) & 0x02)
    except (ValueError, IndexError):
        return False


def parse_ip_labels(text: str) -> dict:
    out = {}
    for part in str(text or "").split(","):
        ip, sep, label = part.partition("=")
        ip, label = ip.strip(), label.strip()[:48]
        if sep and IPV4_RE.match(ip) and label:
            out[ip] = label
    return out


def fallback_service(proto: str, dport: str) -> str:
    if dport in ("53", "853"):
        return "DNS"
    if dport == "123":
        return "NTP"
    if (proto, dport) in VPN_PORTS:
        return VPN_PORTS[(proto, dport)]
    if dport in ("3478", "3479", "3480", "3481", "19302"):
        return "STUN / VoIP"
    if proto == "udp" and dport == "443":
        return "Unresolved (QUIC)"
    return "Unresolved (UDP)" if proto == "udp" else "Unresolved (TCP)"


PIHOLE_BLOCKED_STATUS = {1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18}


class IcmpPinger:
    """One ICMP echo at a time, no fork per sample: a raw socket (root, as on the router), an unprivileged ICMP
    datagram socket, or the ping command as the last resort."""

    def __init__(self, host: str, timeout: float = 1.0):
        self.addr = socket.gethostbyname(host)
        self.timeout = timeout
        self.ident = os.getpid() & 0xFFFF
        self.seq = 0
        self.raw = True
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
        except OSError:
            self.raw = False
            try:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
            except OSError:
                self.sock = None

    @staticmethod
    def _checksum(b: bytes) -> int:
        if len(b) % 2:
            b += b"\0"
        s = sum(struct.unpack(f"!{len(b) // 2}H", b))
        s = (s >> 16) + (s & 0xFFFF)
        s += s >> 16
        return ~s & 0xFFFF

    def ping(self) -> float | None:
        """Round-trip time in ms, None when lost."""
        if self.sock is None:
            rc, out = run_cmd(["ping", "-c", "1", "-W", str(max(1, math.ceil(self.timeout))), self.addr], self.timeout + 2)
            m = re.search(r"time[=<]([0-9.]+) ?ms", out)
            return float(m.group(1)) if rc == 0 and m else None
        self.seq = (self.seq + 1) & 0xFFFF
        payload = b"asus-bufferbloat" * 2
        hdr = struct.pack("!BBHHH", 8, 0, 0, self.ident, self.seq)
        pkt = struct.pack("!BBHHH", 8, 0, self._checksum(hdr + payload), self.ident, self.seq) + payload
        t0 = time.monotonic()
        try:
            self.sock.sendto(pkt, (self.addr, 0))
            while True:
                left = self.timeout - (time.monotonic() - t0)
                if left <= 0 or not select.select([self.sock], [], [], left)[0]:
                    return None
                data, src = self.sock.recvfrom(2048)
                off = (data[0] & 0x0F) * 4 if self.raw else 0
                if len(data) < off + 8 or src[0] != self.addr:
                    continue
                typ, _, _, ident, seq = struct.unpack("!BBHHH", data[off:off + 8])
                # datagram sockets: the kernel sets the identifier itself
                if typ == 0 and seq == self.seq and (ident == self.ident or not self.raw):
                    return (time.monotonic() - t0) * 1000
        except OSError:
            return None

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()


BLOAT_GRADES = ((5, "A+"), (30, "A"), (60, "B"), (200, "C"), (400, "D"))   # extra latency under load, ms


def bufferbloat_grade(extra_ms: float) -> str:
    for limit, grade in BLOAT_GRADES:
        if extra_ms < limit:
            return grade
    return "F"


def bufferbloat_summary(samples: list) -> dict | None:
    """samples = [(phase, rtt_ms or None)] taken while a speed test runs. Idle = before the download starts.
    Median latency per phase; bufferbloat = worst loaded median - idle median."""
    by = {"idle": [], "download": [], "upload": []}
    sent = {"idle": 0, "download": 0, "upload": 0}
    for phase, rtt in samples:
        key = phase if phase in ("download", "upload") else "idle"
        sent[key] += 1
        if rtt is not None:
            by[key].append(rtt)
    if len(by["idle"]) < 3 or (len(by["download"]) < 3 and len(by["upload"]) < 3):
        return None
    idle = statistics.median(by["idle"])
    res = {"idle_latency_ms": round(idle, 1)}
    worst = idle
    for k in ("download", "upload"):
        if len(by[k]) >= 3:
            med = statistics.median(by[k])
            res[f"loaded_latency_{k}_ms"] = round(med, 1)
            res[f"loaded_loss_{k}"] = round(1 - len(by[k]) / sent[k], 3)
            worst = max(worst, med)
    res["bufferbloat_ms"] = round(max(0.0, worst - idle), 1)
    res["bufferbloat_grade"] = bufferbloat_grade(res["bufferbloat_ms"])
    return res


class LatencyProbe:
    """Background pings during a speed test, tagged with the test phase at send time."""

    def __init__(self, pinger, get_phase, interval: float = 0.25):
        import threading
        self.pinger, self.get_phase, self.interval = pinger, get_phase, interval
        self.samples = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        while not self._stop.is_set():
            t0 = time.monotonic()
            phase = self.get_phase()
            self.samples.append((phase, self.pinger.ping()))
            self._stop.wait(max(0.0, self.interval - (time.monotonic() - t0)))

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> list:
        self._stop.set()
        self._thread.join(5)
        return list(self.samples)


def normalize_ookla_result(obj: dict, source: str) -> dict | None:
    """Ookla jsonl/json "result" record -> compact record without IPs or MACs (bandwidth is bytes/s)."""
    if not isinstance(obj, dict) or obj.get("type", "result") != "result":
        return None
    dl, ul, ping = obj.get("download") or {}, obj.get("upload") or {}, obj.get("ping") or {}
    if not dl.get("bandwidth") and not ul.get("bandwidth"):
        return None
    try:
        ts = calendar.timegm(time.strptime(str(obj.get("timestamp", "")), "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, OverflowError):
        return None
    srv = obj.get("server") or {}
    res = obj.get("result") or {}
    rec = {
        "ts": ts, "source": source,
        "download_bps": float(dl.get("bandwidth") or 0) * 8, "upload_bps": float(ul.get("bandwidth") or 0) * 8,
        "latency_ms": ping.get("latency"), "jitter_ms": ping.get("jitter"),
        "packet_loss": obj.get("packetLoss"),
        "bytes": int(dl.get("bytes") or 0) + int(ul.get("bytes") or 0),
        "server": str(srv.get("name") or ""), "location": str(srv.get("location") or ""), "isp": str(obj.get("isp") or ""),
        "url": f"https://www.speedtest.net/result/c/{res['id']}" if res.get("id") and res.get("persisted") else "",
    }
    return rec


def read_ookla_history(text: str, source: str) -> list:
    """The ASUS history file holds one JSON result per line (or a JSON array): newest first."""
    out = []
    text = text.strip()
    items = []
    if text.startswith("["):
        try:
            items = json.loads(text)
        except ValueError:
            items = []
    else:
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    items.append(json.loads(line))
                except ValueError:
                    continue
    for it in items:
        r = normalize_ookla_result(it, source)
        if r:
            out.append(r)
    return sorted(out, key=lambda r: -r["ts"])


class Collector:
    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.reg = Registry()
        self.sources: dict[str, int] = {}
        self.timings: dict[str, tuple[float, float]] = {}   # source -> (wall seconds, CPU seconds incl. commands)
        self.timeout = float(cfg["command_timeout_seconds"])
        self.now = time.time()
        self.nv: dict[str, str] = {}
        self.radios: dict[str, dict] = {}
        self.bss: dict[str, dict] = {}
        self.router_macs: set[str] = set()
        self.clients: dict[str, dict] = {}  # keyed by link MAC
        self.mld_to_link: dict[str, str] = {}
        self.names: dict[str, str] = {}
        self.leases: dict = {}
        self.arp: dict = {}
        self.fdb: dict = {}

    # -- bookkeeping ------------------------------------------------------
    def source(self, name: str, fn) -> bool:
        t0, c0 = time.monotonic(), cpu_seconds()
        try:
            return self._source(name, fn)
        finally:
            self.timings[name] = (time.monotonic() - t0, cpu_seconds() - c0)

    def _source(self, name: str, fn) -> bool:
        try:
            fn()
        except SourceError as exc:
            log.warning("source %s failed: %s", name, exc)
            self.sources[name] = 0
            return False
        except Exception as exc:  # defensive: never let one source kill the run
            log.warning("source %s error: %s", name, type(exc).__name__)
            log.debug("source %s traceback", name, exc_info=True)
            self.sources[name] = 0
            return False
        self.sources[name] = 1
        return True

    def g(self, name, help_text, value, labels=None):
        self.reg.gauge(name, help_text, value, labels)

    def c(self, name, help_text, value, labels=None):
        self.reg.counter(name, help_text, value, labels)

    def wl(self, ifname: str, *args) -> tuple[int, str]:
        return run_cmd(["/usr/sbin/wl", "-i", ifname, *args], self.timeout)

    # -- sources ----------------------------------------------------------
    def collect_nvram(self) -> None:
        keys = [
            "productid", "model", "odmpid", "firmver", "buildno", "extendno",
            "lan_ipaddr", "lan_netmask", "lan_hwaddr", "lan_ifnames", "lan1_ifnames",
            "wan0_ifname", "wan0_ipaddr", "wan0_gateway", "wan0_proto",
            "wan0_state_t", "wan0_sbstate_t", "wan0_auxstate_t", "wan0_realip_ip",
            "wan0_realip_state", "wan0_dns", "wan0_hwaddr", "wl_ifnames",
            "custom_clientlist", "rstats_enable", "upnp_enable", "wan0_upnp_enable",
            "firmware_check_enable", "webs_state_flag", "webs_state_info", "webs_state_update",
            "dhcp_start", "dhcp_end", "dhcp_lease", "dhcp_staticlist", "wan0_mtu", "wan0_lease",
            "fc_disable", "runner_disable", "fw_enable_x", "buildinfo",
        ]
        ifaces = self._sys_ifaces()
        for ifn in ifaces:
            if WL_RADIO_RE.match(ifn):
                keys += [f"{ifn}_nband", f"{ifn}_radio", f"{ifn}_ssid"]
            elif WL_BSS_RE.match(ifn):
                keys += [f"{ifn}_ssid", f"{ifn}_bss_enabled"]
        self.nv = self._nvram_get(keys)
        if not self.nv.get("productid") and not self.nv.get("model"):
            raise SourceError("nvram returned no identity keys")

    def _nvram_get(self, keys: list[str]) -> dict:
        # One nvram process per key; "$(nvram get | tr)" cost a subshell and tr too (~100 extra processes per run).
        script = 'for k in "$@"; do printf "\\036%s\\037" "$k"; nvram get "$k" 2>/dev/null; done'
        safe = [k for k in keys if re.match(r"^[A-Za-z0-9_.]+$", k)]
        rc, out = run_cmd(["/bin/sh", "-c", script, "sh", *safe], self.timeout * 2)
        if rc != 0:
            raise SourceError(f"nvram rc={rc}")
        res = {}
        for chunk in out.split("\x1e")[1:]:
            k, _, v = chunk.partition("\x1f")
            res[k] = v.replace("\n", " ").strip()
        return res

    @staticmethod
    def _sys_ifaces() -> list[str]:
        try:
            return sorted(os.listdir("/sys/class/net"))
        except OSError:
            return []

    def collect_system(self) -> None:
        up = read_text("/proc/uptime").split()
        self.g("asus_router_uptime_seconds", "Router uptime from /proc/uptime.", float(up[0]))
        nv = self.nv
        firmver = nv.get("firmver", "").replace(".", "")
        fw = f"{firmver}.{nv.get('buildno', '')}_{nv.get('extendno', '')}".strip("._")
        try:
            kernel = read_text("/proc/sys/kernel/osrelease").strip()
        except OSError:
            kernel = ""
        self.g("asus_router_info", "Static router identity (value always 1).", 1, {
            "model": nv.get("odmpid") or nv.get("productid") or nv.get("model", ""),
            "firmware": fw,
            "buildno": nv.get("buildno", ""),
            "kernel": kernel,
            "lan_ip": nv.get("lan_ipaddr", ""),
            "collector_version": VERSION,
        })
        try:
            sock = parse_sockstat(read_text("/proc/net/sockstat"))
        except OSError:
            sock = {}
        for (proto, key), metric, help_ in (
                (("sockets", "used"), "asus_router_sockets_used", "Sockets in use (/proc/net/sockstat)."),
                (("TCP", "inuse"), "asus_router_tcp_sockets_inuse", "TCP sockets in use."),
                (("TCP", "tw"), "asus_router_tcp_sockets_timewait", "TCP sockets in TIME-WAIT."),
                (("TCP", "orphan"), "asus_router_tcp_sockets_orphan", "Orphaned TCP sockets."),
                (("TCP", "alloc"), "asus_router_tcp_sockets_alloc", "Allocated TCP sockets."),
                (("UDP", "inuse"), "asus_router_udp_sockets_inuse", "UDP sockets in use.")):
            if (proto, key) in sock:
                self.g(metric, help_, sock[(proto, key)])
        # Firmware update state as the router itself knows it (Administration > Firmware Upgrade). The collector never
        # contacts ASUS: with the router's own check off (firmware_check_enable=0) there is nothing to report.
        self.g("asus_router_firmware_check_enabled", "1 if the router checks ASUS for new firmware by itself.",
               1 if nv.get("firmware_check_enable") == "1" else 0)
        flag = nv.get("webs_state_flag", "")
        self.g("asus_router_firmware_update_available", "1 if the router's own firmware check found a newer version "
               "(webs_state_flag); 'latest' = the version it offers.",
               1 if flag not in ("", "0") else 0, {"installed": fw, "latest": nv.get("webs_state_info", "")[:40]})
        for mac in (nv.get("lan_hwaddr"), nv.get("wan0_hwaddr")):
            m = norm_mac(mac)
            if m:
                self.router_macs.add(m)

    def collect_wan(self) -> None:
        nv = self.nv
        state = to_int(nv.get("wan0_state_t"), -1)
        states = {0: "initializing", 1: "connecting", 2: "connected", 3: "disconnected", 4: "stopped", 5: "disabled", 6: "stopped"}
        self.g("asus_router_wan_info", "WAN configuration from NVRAM (value always 1).", 1, {
            "ifname": nv.get("wan0_ifname", ""),
            "proto": nv.get("wan0_proto", ""),
            "ip": nv.get("wan0_ipaddr", ""),
            "gateway": nv.get("wan0_gateway", ""),
            "public_ip": nv.get("wan0_realip_ip", ""),
            "dns": nv.get("wan0_dns", ""),
            "state": states.get(state, "unknown"),
        })
        if state >= 0:
            self.g("asus_router_wan_state_code", "NVRAM wan0_state_t (2=connected).", state)
            self.g("asus_router_wan_connected", "1 when wan0_state_t reports connected.", 1 if state == 2 else 0)
        sb = to_int(nv.get("wan0_sbstate_t"))
        if sb is not None:
            self.g("asus_router_wan_substate_code", "NVRAM wan0_sbstate_t (0=no error).", sb)

    def collect_radios(self) -> None:
        names = [n for n in (self.nv.get("wl_ifnames", "").split()) if WL_RADIO_RE.match(n)]
        if not names:
            names = [n for n in self._sys_ifaces() if WL_RADIO_RE.match(n)]
        if not names:
            raise SourceError("no wireless radios found")
        ok = 0
        for ifn in names:
            rc, out = self.wl(ifn, "isup")
            if rc != 0:
                continue
            ok += 1
            isup = to_int(out.strip(), 0)
            info = {"ifname": ifn}
            _, cs = self.wl(ifn, "chanspec")
            ch = parse_chanspec(cs)
            band = NBAND_TO_BAND.get(self.nv.get(f"{ifn}_nband", ""), ch.get("band_hint", "unknown"))
            info["band"] = band
            _, bssid = self.wl(ifn, "bssid")
            if norm_mac(bssid.strip()):
                self.router_macs.add(norm_mac(bssid.strip()))
            self.radios[ifn] = info
            lbl = {"radio": ifn, "band": band}
            self.g("asus_router_wifi_radio_up", "Radio state from 'wl isup'.", isup, lbl)
            self.g("asus_router_wifi_radio_info", "Radio configuration (value always 1).", 1, {
                **lbl,
                "chanspec": ch.get("chanspec", ""),
                "channel": ch.get("channel", ""),
                "width_mhz": ch.get("width_mhz", ""),
                "radio_enabled": self.nv.get(f"{ifn}_radio", ""),
            })
            if ch:
                self.g("asus_router_wifi_radio_channel", "Current primary channel.", ch["channel"], lbl)
                self.g("asus_router_wifi_radio_channel_width_mhz", "Current channel width.", ch["width_mhz"], lbl)
            rc, out = self.wl(ifn, "phy_tempsense")
            t = to_int(out.split()[0]) if rc == 0 and out.split() else None
            if t is not None and -40 < t < 150:
                self.g("asus_router_wifi_radio_temperature_celsius", "Radio PHY temperature.", t, lbl)
            rc, out = self.wl(ifn, "noise")
            n = to_int(out.strip()) if rc == 0 else None
            if n is not None and -130 < n < 0:
                self.g("asus_router_wifi_radio_noise_dbm", "Radio noise floor.", n, lbl)
            rc, out = self.wl(ifn, "chanim_stats")
            if rc == 0:
                stats = parse_chanim_stats(out)
                for key in ("busy", "idle", "tx", "inbss", "obss", "nocat", "nopkt", "doze", "txop", "goodtx", "badtx", "glitch", "badplcp"):
                    v = to_int(stats.get(key))
                    if v is None:
                        continue
                    if key in ("glitch", "badplcp"):
                        self.g("asus_router_wifi_radio_chanim_events", "chanim_stats raw counters (per sample interval).", v, {**lbl, "type": key})
                    elif 0 <= v <= 100:
                        self.g("asus_router_wifi_channel_utilization_ratio", "chanim_stats airtime share (0-1).", v / 100.0, {**lbl, "type": key})
        if ok == 0:
            raise SourceError("wl isup failed on all radios")

    def collect_bss(self) -> None:
        candidates = [n for n in self._sys_ifaces() if WL_BSS_RE.match(n)]
        if not candidates:
            raise SourceError("no wlX.Y interfaces")
        assoc_ok = 0
        for ifn in candidates:
            rc, out = self.wl(ifn, "bss")
            state = out.strip()
            if rc != 0 or state not in ("up", "down"):
                continue  # virtual netdev without wl driver adapter
            radio = ifn.split(".")[0]
            band = self.radios.get(radio, {}).get("band") or NBAND_TO_BAND.get(self.nv.get(f"{radio}_nband", ""), "unknown")
            bridge = self._bridge_of(ifn)
            info = {"ifname": ifn, "radio": radio, "band": band, "bridge": bridge, "state": state, "assoc_ok": False, "macs": []}
            self.bss[ifn] = info
            lbl = {"ifname": ifn, "radio": radio, "band": band}
            self.g("asus_router_wifi_bss_info", "Wireless BSS (value always 1).", 1, {
                **lbl, "ssid": self.nv.get(f"{ifn}_ssid", ""), "bridge": bridge,
                "enabled": self.nv.get(f"{ifn}_bss_enabled", ""),
            })
            self.g("asus_router_wifi_bss_up", "BSS state from 'wl bss'.", 1 if state == "up" else 0, lbl)
            _, bssid = self.wl(ifn, "bssid")
            if norm_mac(bssid.strip()):
                self.router_macs.add(norm_mac(bssid.strip()))
            if state != "up":
                continue
            rc, out = self.wl(ifn, "assoclist")
            if rc != 0:
                log.warning("assoclist failed on %s", ifn)
                continue
            info["assoc_ok"] = True
            assoc_ok += 1
            for ln in out.splitlines():
                p = ln.split()
                mac = norm_mac(p[-1]) if p else None
                if mac:
                    info["macs"].append(mac)
        if not self.bss:
            raise SourceError("no wl BSS answered")
        if assoc_ok == 0 and any(b["state"] == "up" for b in self.bss.values()):
            raise SourceError("assoclist failed on every active BSS")

    @staticmethod
    def _bridge_of(ifn: str) -> str:
        try:
            return os.path.basename(os.readlink(f"/sys/class/net/{ifn}/master"))
        except OSError:
            return ""

    def collect_stations(self) -> None:
        max_clients = int(self.cfg["max_clients"])
        failures = 0
        total = 0
        for ifn, b in self.bss.items():
            for mac in b["macs"]:
                if len(self.clients) >= max_clients:
                    self.g("asus_router_collector_truncated", "1 when max_clients was reached.", 1)
                    return
                total += 1
                cl = self._client(mac)
                cl.update({"wifi": True, "ifname": ifn, "band": b["band"], "bridge": b["bridge"], "associated": 1})
                rc, out = self.wl(ifn, "sta_info", mac)
                if rc != 0 or "STA" not in out:
                    failures += 1  # station left between assoclist and sta_info
                    continue
                cl["sta"] = parse_sta_info(out)
        if total and failures == total:
            raise SourceError("sta_info failed for every station")

    def _client(self, mac: str) -> dict:
        return self.clients.setdefault(mac, {"mac": mac})

    def collect_networkmap_wifi(self) -> None:
        recent_thr = int(self.cfg["recent_threshold_seconds"])
        allw = walk_networkmap(load_json_retry(self.cfg["allwclientlist_file"]))
        self.nm_registered: dict[str, dict] = {}
        for e in allw:
            a = e["attrs"]
            mac = e["mac"]
            ifname = a.get("ifname") if isinstance(a.get("ifname"), str) else ""
            radio = ifname.split(".")[0] if ifname else ""
            band = self.radios.get(radio, {}).get("band") or group_to_band(e["group"]) or "unknown"
            ts = to_int(a.get("ts"))
            rec = {"group": e["group"], "ifname": ifname, "band": band, "ts": ts,
                   "auth": a.get("wifi_auth", "") if isinstance(a.get("wifi_auth"), str) else "",
                   "sdn_idx": a.get("sdn_idx", "")}
            mld = norm_mac(a.get("mld_mac"))
            if mld and mld != mac:
                rec["mld_mac"] = mld
                self.mld_to_link[mld] = mac
            if "mlo_active" in a:
                rec["mlo_active"] = to_int(a.get("mlo_active"))
            rec["recent"] = 1 if (ts and abs(self.now - ts) <= recent_thr) else 0
            self.nm_registered[mac] = rec

    def collect_networkmap_ip(self) -> None:
        cl = walk_networkmap(load_json_retry(self.cfg["clientlist_file"]))
        self.nm_ip: dict[str, dict] = {}
        for e in cl:
            a = e["attrs"]
            ip = a.get("ip") if isinstance(a.get("ip"), str) and IPV4_RE.match(a.get("ip", "")) else ""
            rssi = to_int(a.get("rssi"))
            self.nm_ip[e["mac"]] = {"ip": ip, "rssi": rssi if rssi is not None and -120 < rssi < 0 else None,
                                    "group": e["group"]}

    def collect_networkmap_db(self) -> None:
        db = load_json_retry(self.cfg["networkmap_db_file"])
        if not isinstance(db, dict):
            raise SourceError("networkmap db: not an object")
        self.nm_dev = {}
        counts: dict[tuple, int] = {}
        wl_map = {"0": "wired", "1": "2.4GHz", "2": "5GHz", "3": "5GHz-2", "4": "6GHz"}
        for k, v in db.items():
            mac = norm_mac(k)
            if not mac or not isinstance(v, dict):
                continue
            name = v.get("name") if isinstance(v.get("name"), str) else ""
            if name and not norm_mac(name) and not is_placeholder_name(name, v):
                self.names.setdefault(("nmp", mac), name)
            dev = {k: v.get(k) for k in ("type", "os_type", "vendor", "vendorclass")}
            self.nm_dev[mac] = dev
            for lk in ("mlo_2G_mac", "mlo_5G_mac", "mlo_5G1_mac", "mlo_6G_mac", "mlo_6G1_mac"):
                link = norm_mac(v.get(lk) or "")
                if link:
                    self.nm_dev.setdefault(link, dev)
            key = (str(to_int(v.get("online"), 0)), wl_map.get(str(v.get("wireless")), "other"))
            counts[key] = counts.get(key, 0) + 1
        for (online, medium), n in counts.items():
            self.g("asus_router_networkmap_clients",
                   "Devices known to networkmap database (online flag is networkmap's, not verified).",
                   n, {"networkmap_online": online, "medium": medium})

    def collect_leases(self) -> None:
        self.leases = parse_leases(read_text(self.cfg["leases_file"]))
        self.g("asus_router_dhcp_leases", "Active dnsmasq DHCP leases.", len(self.leases))

    def collect_arp(self) -> None:
        # Live neighbours only (see parse_neigh); /proc/net/arp is the fallback when `ip` is missing or fails.
        try:
            rc, out = run_cmd([self.cfg["ip_binary"], "-s", "-4", "neigh", "show"], self.timeout)
            if rc != 0:
                raise SourceError(f"ip neigh rc={rc}")
            self.arp = parse_neigh(out, int(self.cfg["recent_threshold_seconds"]))
        except SourceError:
            self.arp = parse_arp(read_text("/proc/net/arp"))

    def collect_dhcp_pool(self) -> None:
        """LAN DHCP pool (nvram dhcp_start..dhcp_end), lease time, reservations and every lease with its expiry."""
        nv = self.nv
        lo, hi = ip_int(nv.get("dhcp_start", "")), ip_int(nv.get("dhcp_end", ""))
        leases = parse_leases_detail(read_text(self.cfg["leases_file"]))
        lan, mask = ip_int(nv.get("lan_ipaddr", "")), ip_int(nv.get("lan_netmask", ""))
        if lo is not None and hi is not None and hi >= lo:
            self.g("asus_router_dhcp_pool_addresses", "Addresses in the main LAN DHCP pool (dhcp_start..dhcp_end).", hi - lo + 1)
            self.g("asus_router_dhcp_pool_used", "Active leases inside the main LAN DHCP pool.",
                   sum(1 for e in leases if lo <= (ip_int(e["ip"]) or -1) <= hi))
        if to_int(nv.get("dhcp_lease")):
            self.g("asus_router_dhcp_lease_time_seconds", "Lease time handed out on the main LAN.", to_int(nv.get("dhcp_lease")))
        try:          # dnsmasq's generated config holds the firmware's static list and any dnsmasq.conf.add entries
            hosts = sum(1 for ln in read_text(self.cfg["dnsmasq_conf"]).splitlines() if ln.startswith("dhcp-host="))
        except OSError:
            hosts = len([x for x in nv.get("dhcp_staticlist", "").split("<") if x.strip()])
        self.g("asus_router_dhcp_reservations", "Manually assigned (static) DHCP leases (dhcp-host entries).", hosts)
        now = time.time()
        try:
            written = os.stat(self.cfg["leases_file"]).st_mtime
        except OSError:
            written = now
        for e in leases:
            if 0 < e["expiry"] < 1_000_000_000:
                # This firmware's dnsmasq writes the seconds left at the time it saved the file, not an epoch.
                e["expiry"] = int(written + e["expiry"])
            ipn = ip_int(e["ip"])
            net = "main" if lan is not None and mask is not None and ipn is not None and (ipn & mask) == (lan & mask) else "guest"
            lbl = {"mac": e["mac"], "ip": e["ip"], "network": net}
            if e["expiry"] > 0:
                self.g("asus_router_dhcp_lease_expiry_timestamp_seconds", "When each active DHCP lease expires.",
                       e["expiry"], lbl)
                self.g("asus_router_dhcp_lease_remaining_seconds", "Time left on each active DHCP lease.",
                       max(0, e["expiry"] - now), lbl)

    def collect_arp_table(self) -> None:
        """ARP entries by interface and state, and IP -> MAC changes since the previous run (state file in RAM)."""
        counts, ipmac = parse_arp_table(read_text("/proc/net/arp"))
        for (dev, state), n in sorted(counts.items()):
            self.g("asus_router_arp_entries", "ARP (IPv4 neighbour) entries by interface and state.", n,
                   {"device": dev, "state": state})
        path = self.cfg["arp_state_file"]
        try:
            with open(path) as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            st = {}
        prev, changes, last = st.get("map") or {}, int(st.get("changes", 0)), float(st.get("last", 0))
        moved = [ip for ip, mac in ipmac.items() if prev.get(ip) and prev[ip] != mac]
        if moved:
            changes += len(moved)
            last = time.time()
        merged = dict(prev)
        merged.update(ipmac)
        try:
            write_atomic(path, json.dumps({"map": merged, "changes": changes, "last": last}))
        except OSError:
            pass
        self.c("asus_router_arp_ip_mac_changes_total", "IPv4 addresses that moved to another MAC address (since the "
               "router started; IP conflicts, replaced devices or private MAC rotation).", changes)
        if last:
            self.g("asus_router_arp_last_change_timestamp_seconds", "When an IPv4 address last moved to another MAC.", last)

    def collect_system_info(self) -> None:
        """NVRAM facts: hardware acceleration, firewall, WAN MTU and DHCP lease, firmware build date."""
        nv = self.nv
        for engine, key in (("flow_cache", "fc_disable"), ("runner", "runner_disable")):
            if nv.get(key, "") != "":
                self.g("asus_router_hw_acceleration_enabled", "Packet acceleration engine enabled (Broadcom flow cache, "
                       "Runner), from nvram.", 0 if nv.get(key) == "1" else 1, {"engine": engine})
        if nv.get("fw_enable_x", "") != "":
            self.g("asus_router_firewall_enabled", "Router firewall enabled (nvram fw_enable_x).", 1 if nv.get("fw_enable_x") == "1" else 0)
        if to_int(nv.get("wan0_mtu")):
            self.g("asus_router_wan_mtu_bytes", "WAN MTU configured.", to_int(nv.get("wan0_mtu")))
        if to_int(nv.get("wan0_lease")):
            self.g("asus_router_wan_dhcp_lease_seconds", "Lease time the ISP gateway gave the WAN (DHCP).", to_int(nv.get("wan0_lease")))
        try:
            routes = parse_routes(read_text("/proc/net/route"))
        except OSError:
            routes = {}
        for dev, n in sorted(routes.items()):
            self.g("asus_router_ipv4_routes", "IPv4 routes in the main table by interface.", n, {"device": dev})
        ts = parse_buildinfo(nv.get("buildinfo", ""))
        if ts:
            self.g("asus_router_firmware_build_timestamp_seconds", "When the installed firmware was compiled.", ts)

    def collect_firewall(self) -> None:
        rc, out = run_cmd([self.cfg["iptables_binary"], "-L", "-n", "-v", "-x"], self.timeout)
        if rc != 0:
            raise SourceError(f"iptables rc={rc}")
        chains = parse_iptables(out)
        if not chains:
            raise SourceError("no iptables chains")
        for chain, c in sorted(chains.items()):
            lbl = {"chain": chain}
            self.g("asus_router_firewall_rules", "Rules in each chain of the filter table.", c["rules"], lbl)
            self.c("asus_router_firewall_dropped_packets_total", "Packets dropped or rejected by each filter chain "
                   "(its DROP/REJECT rules and a DROP policy).", c["dropped"], lbl)

    def _cached(self, file_key: str, interval_key: str, fn) -> dict:
        """Values from fn() at most every cfg[interval_key] seconds; a RAM cache file serves the runs in between."""
        path, now = self.cfg[file_key], time.time()
        try:
            with open(path) as fh:
                cache = json.load(fh)
            if now - float(cache.get("ts", 0)) < float(self.cfg[interval_key]) and isinstance(cache.get("v"), dict):
                return cache["v"]
        except (OSError, ValueError, AttributeError):
            pass
        v = fn()
        try:
            write_atomic(path, json.dumps({"ts": now, "v": v}))
        except OSError:
            pass
        return v

    def _read_extra(self) -> dict:
        v = {}
        rc, out = run_cmd(["/bin/sh", "-c", "/bin/nvram show 2>&1 >/dev/null"], self.timeout * 2)   # only the size line
        size = parse_nvram_size(out)
        if size:
            v["nvram_used"], v["nvram_free"] = size
        try:
            v["entware_packages"] = sum(1 for ln in read_text(self.cfg["entware_status_file"]).splitlines()
                                        if ln.startswith("Package:"))
        except OSError:
            pass
        total = 0
        for root, _, files in os.walk(self.cfg["entware_log_dir"]):
            for f in files:
                try:
                    total += os.lstat(os.path.join(root, f)).st_size
                except OSError:
                    pass
        v["entware_log_bytes"] = total
        tx = {}
        for ifn in self._sys_ifaces():
            if WL_RADIO_RE.match(ifn):
                rc, out = run_cmd(["/usr/sbin/wl", "-i", ifn, "txpwr_target_max"], self.timeout)
                if rc == 0 and parse_txpower(out) is not None:
                    tx[ifn] = parse_txpower(out)
        v["txpower"] = tx
        return v

    def collect_extra(self) -> None:
        v = self._cached("extra_cache_file", "extra_interval_seconds", self._read_extra)
        if "nvram_used" in v:
            self.g("asus_router_nvram_used_bytes", "NVRAM space in use.", v["nvram_used"])
            self.g("asus_router_nvram_free_bytes", "NVRAM space left.", v["nvram_free"])
        if "entware_packages" in v:
            self.g("asus_router_entware_packages", "Entware packages installed.", v["entware_packages"])
        self.g("asus_router_entware_log_bytes", "Size of the Entware log directory (/opt/var/log).", v.get("entware_log_bytes", 0))
        for ifn, dbm in sorted((v.get("txpower") or {}).items()):
            band = NBAND_TO_BAND.get(self.nv.get(f"{ifn}_nband", ""), "")
            self.g("asus_router_wifi_radio_txpower_dbm", "Maximum TX power target of each radio (wl txpwr_target_max).",
                   dbm, {"radio": ifn, "band": band})

    def _probe_http(self) -> dict:
        res = {}
        fmt = "%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}"
        for url in [u.strip() for u in self.cfg["http_probe_urls"].split(",") if u.strip()]:
            rc, out = run_cmd([self.cfg["curl_binary"], "-s", "-o", "/dev/null", "--max-time", "5", "-w", fmt, url], 8)
            r = parse_curl_timing(out)
            res[url] = r if (rc == 0 and r) else {"code": 0}
        return res

    def collect_http_probe(self) -> None:
        res = self._cached("http_probe_cache_file", "http_probe_interval_seconds", self._probe_http)
        for url, r in sorted(res.items()):
            scheme = "https" if url.startswith("https") else "http"
            lbl = {"url": url, "scheme": scheme}
            ok = 1 if 200 <= int(r.get("code", 0)) < 400 else 0
            self.g("asus_router_http_probe_up", "1 when the web probe got an HTTP answer (2xx/3xx).", ok, lbl)
            if not ok:
                continue
            tls = r["tls"] if scheme == "https" else 0.0
            for phase, val in (("dns", r["dns"]), ("connect", r["connect"] - r["dns"]),
                               ("tls", max(0.0, tls - r["connect"]) if scheme == "https" else 0.0),
                               ("first_byte", r["first_byte"] - (tls or r["connect"])), ("total", r["total"])):
                self.g("asus_router_http_probe_seconds", "Web probe timing by phase (curl): DNS lookup, TCP connect, "
                       "TLS handshake, server answer, total.", round(max(0.0, val), 4), dict(lbl, phase=phase))

    def collect_fdb(self) -> None:
        bridges = [n for n in self._sys_ifaces() if os.path.isdir(f"/sys/class/net/{n}/brif")]
        if not bridges:
            raise SourceError("no bridges")
        for br in bridges:
            port_map = {}
            brif = f"/sys/class/net/{br}/brif"
            for port in os.listdir(brif):
                try:
                    port_map[int(read_text(f"{brif}/{port}/port_no").strip(), 16)] = port
                except (OSError, ValueError):
                    continue
            rc, out = run_cmd(["/bin/brctl", "showmacs", br], self.timeout)
            if rc != 0:
                raise SourceError(f"brctl showmacs {br} rc={rc}")
            for mac, e in parse_showmacs(out, port_map).items():
                e["bridge"] = br
                self.fdb[mac] = e

    def collect_custom_names(self) -> None:
        for mac, name in parse_custom_clientlist(self.nv.get("custom_clientlist", "")).items():
            self.names[("custom", mac)] = name

    # -- derived client inventory ----------------------------------------
    def _is_router_mac(self, mac: str) -> bool:
        if mac in self.router_macs:
            return True
        base = norm_mac(self.nv.get("lan_hwaddr"))
        # ASUS derives BSSID/virtual MACs from the base MAC: same octets 2-5.
        return bool(base) and mac.split(":")[1:5] == base.split(":")[1:5]

    def _link_mac(self, mac: str) -> str:
        return self.mld_to_link.get(mac, mac)

    def build_clients(self) -> None:
        reg = getattr(self, "nm_registered", {})
        nm_ip = getattr(self, "nm_ip", {})
        recent_thr = int(self.cfg["recent_threshold_seconds"])
        # Wireless clients known only to networkmap (not in assoclist).
        for mac in reg:
            self._client(mac)
        # LAN clients seen at L3 (ARP on bridges) or L2 (FDB).
        for mac, a in self.arp.items():
            if a["device"].startswith("br") and not self._is_router_mac(mac):
                self._client(self._link_mac(mac))
        for mac, f in self.fdb.items():
            if f["age"] is not None and f["age"] <= recent_thr and not self._is_router_mac(mac):
                self._client(self._link_mac(mac))

        for mac, cl in self.clients.items():
            r = reg.get(mac, {})
            mld = r.get("mld_mac")
            cands = [mac] + ([mld] if mld else [])
            ip = ""
            for m in cands:
                ip = (self.leases.get(m, {}).get("ip") or self.arp.get(m, {}).get("ip")
                      or nm_ip.get(m, {}).get("ip") or "")
                if ip:
                    break
            name = ""
            for src in ("custom", "nmp"):
                for m in cands:
                    name = name or self.names.get((src, m), "")
            if not name:
                for m in cands:
                    name = name or self.leases.get(m, {}).get("hostname", "")
            cl["ip"] = ip
            cl["hostname"] = name
            cl["mld_mac"] = mld or ""
            fdb = next((self.fdb[m] for m in cands if m in self.fdb), None)
            if cl.get("wifi"):
                cl["medium"] = "wifi"
            elif r:
                cl["medium"] = "wifi"
                cl.setdefault("ifname", r.get("ifname", ""))
                cl.setdefault("band", r.get("band", "unknown"))
            elif fdb and fdb["port"].startswith("wl"):
                cl["medium"] = "wifi"
                cl.setdefault("ifname", fdb["port"])
            elif fdb and fdb["port"].startswith("eth"):
                cl["medium"] = "wired"
                cl.setdefault("ifname", fdb["port"])
            else:
                cl["medium"] = "unknown"
            if not cl.get("bridge"):
                cl["bridge"] = (fdb or {}).get("bridge") or next(
                    (self.arp[m]["device"] for m in cands if m in self.arp), "")
            if not cl.get("band"):
                radio = (cl.get("ifname") or "").split(".")[0]
                cl["band"] = self.radios.get(radio, {}).get("band", "") if cl["medium"] == "wifi" else ""
            cl["arp"] = 1 if any(m in self.arp for m in cands) else 0
            cl["fdb_age"] = fdb["age"] if fdb else None

    def emit_clients(self) -> None:
        reg = getattr(self, "nm_registered", {})
        nm_ip = getattr(self, "nm_ip", {})
        assoc_known = {ifn for ifn, b in self.bss.items() if b["assoc_ok"]}
        counts: dict[tuple, int] = {}

        def bump(state, band, ifname):
            k = (state, band or "unknown", ifname or "unknown")
            counts[k] = counts.get(k, 0) + 1

        medium_counts: dict[tuple, int] = {}
        for mac, cl in sorted(self.clients.items()):
            r = reg.get(mac, {})
            sta = cl.get("sta", {})
            band = cl.get("band", "")
            ifname = cl.get("ifname", "")
            lbl_mac = {"mac": mac}
            display = cl["hostname"] or mac
            self.g("asus_router_client_info", "LAN client inventory (value always 1).", 1, {
                "mac": mac, "ip": cl["ip"], "hostname": cl["hostname"], "name": display, "medium": cl["medium"],
                "interface": ifname, "band": band, "network": cl.get("bridge", ""),
            })
            nm_dev = getattr(self, "nm_dev", {})
            kind, ksrc = device_kind(cl["hostname"], nm_dev.get(mac) or nm_dev.get(cl.get("mld_mac") or "") or {})
            self.g("asus_router_client_device_info", "Device family used for icons and where it was derived from (value 1).", 1,
                   {"mac": mac, "name": display, "kind": kind, "source": ksrc})
            mk = (cl["medium"], cl.get("bridge", "") or "unknown")
            medium_counts[mk] = medium_counts.get(mk, 0) + 1
            if cl["fdb_age"] is not None:
                self.g("asus_router_client_fdb_age_seconds", "Bridge FDB ageing timer (time since last frame).", cl["fdb_age"], lbl_mac)
            self.g("asus_router_client_arp_present", "1 when a complete ARP entry exists.", cl["arp"], lbl_mac)

            if cl["medium"] != "wifi" or not (cl.get("wifi") or r):
                continue
            # Wi-Fi specific
            self.g("asus_router_wifi_client_info", "Wi-Fi client attributes (value always 1).", 1, {
                "mac": mac, "ip": cl["ip"], "hostname": cl["hostname"], "name": display, "ifname": ifname, "band": band,
                "auth": sta.get("auth") or r.get("auth", ""), "mld_mac": cl["mld_mac"],
                "wifi_generation": wifi_generation(sta.get("phy"), band) if sta else "unknown",
                "group": r.get("group", ""),
            })
            if cl.get("wifi"):
                associated = 1
            elif r.get("ifname") in assoc_known:
                associated = 0  # assoclist on that BSS succeeded and did not list it
            else:
                associated = None  # no reliable source: leave unknown
            if associated is not None:
                self.g("asus_router_wifi_client_associated", "1 = listed by driver assoclist, 0 = absent from a successful assoclist.", associated, lbl_mac)
            if r:
                self.g("asus_router_wifi_client_registered", "1 when present in networkmap allwclientlist.json.", 1, lbl_mac)
                self.g("asus_router_wifi_client_recent", "1 when networkmap timestamp is within the recent threshold.", r["recent"], lbl_mac)
                if r.get("ts"):
                    self.g("asus_router_wifi_client_last_seen_timestamp_seconds", "networkmap 'ts' for the client.", r["ts"], lbl_mac)
                if r.get("mlo_active") is not None:
                    self.g("asus_router_wifi_client_mlo_active", "networkmap mlo_active flag.", r["mlo_active"], lbl_mac)
            rssi = sta.get("rssi_dbm")
            rssi_src = "sta_info"
            if rssi is None:
                rssi = nm_ip.get(mac, {}).get("rssi")
                rssi_src = "networkmap"
            if rssi is not None and -120 < rssi < 0:
                self.g("asus_router_wifi_client_rssi_dbm", "Client RSSI (sta_info smoothed, fallback networkmap).", rssi, {**lbl_mac, "source": rssi_src})
            if sta:
                for key, metric, helptext, scale in (
                    ("noise_dbm", "asus_router_wifi_client_noise_dbm", "Per-antenna noise floor average.", 1),
                    ("idle_seconds", "asus_router_wifi_client_idle_seconds", "Seconds since last frame from client.", 1),
                    ("connected_seconds", "asus_router_wifi_client_connected_seconds", "Seconds associated ('in network').", 1),
                    ("tx_rate_kbps", "asus_router_wifi_client_tx_rate_bps", "PHY rate of last frame AP->client.", 1000),
                    ("rx_rate_kbps", "asus_router_wifi_client_rx_rate_bps", "PHY rate of last frame client->AP.", 1000),
                    ("link_bandwidth_mhz", "asus_router_wifi_client_link_bandwidth_mhz", "Negotiated link bandwidth.", 1),
                    ("max_rate_mbps", "asus_router_wifi_client_max_rate_bps", "Maximum PHY rate capability.", 1e6),
                    ("authorized", "asus_router_wifi_client_authorized", "802.1X/WPA authorization state.", 1),
                    ("mlo_capable", "asus_router_wifi_client_mlo_capable", "Client advertises MLO capability.", 1),
                ):
                    if sta.get(key) is not None:
                        self.g(metric, helptext, sta[key] * scale, lbl_mac)
                for key, metric, helptext in (
                    ("tx_bytes", "asus_router_wifi_client_transmit_bytes_total", "Bytes AP->client (client download); resets on reassociation."),
                    ("rx_bytes", "asus_router_wifi_client_receive_bytes_total", "Bytes client->AP (client upload); resets on reassociation."),
                    ("tx_packets", "asus_router_wifi_client_transmit_packets_total", "Packets AP->client."),
                    ("rx_packets", "asus_router_wifi_client_receive_packets_total", "Packets client->AP."),
                    ("tx_retries", "asus_router_wifi_client_transmit_retries_total", "Retried transmissions AP->client."),
                    ("tx_failures", "asus_router_wifi_client_transmit_failures_total", "Failed transmissions AP->client."),
                ):
                    if sta.get(key) is not None:
                        self.c(metric, helptext, sta[key], lbl_mac)

            # aggregate counts
            for state, cond in (
                ("registered", bool(r)),
                ("recent", bool(r.get("recent"))),
                ("associated", bool(cl.get("wifi"))),
                ("with_ip", bool(cl["ip"])),
                ("with_rssi", rssi is not None),
            ):
                if cond:
                    bump(state, band, ifname)

        for (state, band, ifname), n in counts.items():
            self.g("asus_router_wifi_clients_detected",
                   "Wi-Fi clients by detection state (registered/recent=networkmap, associated=driver).",
                   n, {"state": state, "band": band, "ifname": ifname})
        for ifn, b in self.bss.items():
            if b["assoc_ok"]:
                self.g("asus_router_wifi_bss_associated_clients", "Stations listed by 'wl assoclist'.", len(b["macs"]),
                       {"ifname": ifn, "radio": b["radio"], "band": b["band"]})
        for (medium, net), n in medium_counts.items():
            self.g("asus_router_clients", "Clients in inventory by medium and bridge.", n, {"medium": medium, "network": net})

    def collect_interfaces(self) -> None:
        wan_if = self.nv.get("wan0_ifname", "eth0") or "eth0"
        for ifn in self._sys_ifaces():
            role, group = None, "none"
            if ifn == wan_if:
                role, group = "wan", "wan"
            elif ifn == "bcmsw":
                role = "switch_aggregate"
            elif os.path.isdir(f"/sys/class/net/{ifn}/brif"):
                role, group = "lan_bridge", "lan"
            elif WL_RADIO_RE.match(ifn):
                role = "wifi_radio"
            elif WL_BSS_RE.match(ifn):
                if ifn in self.bss:
                    role, group = "wifi_bss", "wifi"
                else:
                    role = "wifi_virtual"
            elif re.match(r"^eth\d+$", ifn):
                role, group = "lan_wired", "wired"
            elif re.match(r"^(eth\d+\.\d+|vlan\d+)$", ifn):
                role = "vlan"
            if not role:
                continue
            radio = ifn.split(".")[0] if ifn.startswith("wl") else ""
            band = self.radios.get(radio, {}).get("band", "") if radio else ""
            self.g("asus_router_interface_info",
                   "Interface role; traffic_group marks non-overlapping counters (wan, lan, wifi, wired).", 1, {
                       "device": ifn, "role": role, "traffic_group": group, "band": band,
                       "bridge": self._bridge_of(ifn),
                   })

    def collect_ports(self) -> None:
        wan_if = self.nv.get("wan0_ifname", "eth0") or "eth0"
        for p in parse_port_status(load_json_retry("/tmp/diag_port_status.json")):
            lb = {"port": p["port"], "label": p["label"], "role": "wan" if p["ifname"] == wan_if else "lan"}
            self.g("asus_router_port_up", "Physical Ethernet port has a link (1) or not (0), from the firmware's port diagnostics.", p["up"], lb)
            self.g("asus_router_port_link_speed_mbps", "Negotiated link speed of the physical port in Mbit/s (0 = no link).", p["rate"], lb)
            self.g("asus_router_port_max_speed_mbps", "Maximum speed the physical port supports, in Mbit/s.", p["max_rate"], lb)

    def collect_conntrack(self) -> None:
        try:
            count = to_int(read_text("/proc/sys/net/netfilter/nf_conntrack_count").strip())
            limit = to_int(read_text("/proc/sys/net/netfilter/nf_conntrack_max").strip())
        except OSError as exc:
            raise SourceError("conntrack proc files unavailable") from exc
        if count is not None:
            self.g("asus_router_conntrack_entries", "Current conntrack entries.", count)
        if limit is not None:
            self.g("asus_router_conntrack_limit", "Conntrack table size limit.", limit)
        if self.cfg["conntrack_enabled"] != "yes":
            return
        max_lines = int(self.cfg["conntrack_max_lines"])
        if count is not None and count > max_lines:
            self.g("asus_router_collector_truncated", "1 when max_clients was reached.", 1)
            return
        ip_to_mac = {}
        for mac, cl in self.clients.items():
            if cl.get("ip"):
                ip_to_mac[cl["ip"]] = mac
        by_proto: dict[tuple, int] = {}
        by_tcp: dict[str, int] = {}
        by_client: dict[str, int] = {}
        self.ct_lines = []
        try:
            with open("/proc/net/nf_conntrack", "r", errors="replace") as fh:
                for i, ln in enumerate(fh):
                    if i >= max_lines:
                        break
                    self.ct_lines.append(ln)
                    p = ln.split()
                    if len(p) < 6:
                        continue
                    fam, proto = p[0], p[2]
                    by_proto[(fam, proto)] = by_proto.get((fam, proto), 0) + 1
                    if proto == "tcp" and not p[5].startswith("src="):
                        by_tcp[p[5]] = by_tcp.get(p[5], 0) + 1
                    src = next((t[4:] for t in p if t.startswith("src=")), None)
                    mac = ip_to_mac.get(src)
                    if mac:
                        by_client[mac] = by_client.get(mac, 0) + 1
        except OSError as exc:
            raise SourceError("nf_conntrack unreadable") from exc
        for (fam, proto), n in by_proto.items():
            self.g("asus_router_conntrack_entries_by_protocol", "Conntrack entries by L3 family and L4 protocol.", n, {"family": fam, "protocol": proto})
        for st, n in by_tcp.items():
            self.g("asus_router_conntrack_tcp_entries_by_state", "TCP conntrack entries by state.", n, {"state": st})
        for mac in self.clients:
            if self.clients[mac].get("ip"):
                self.g("asus_router_client_connections", "Conntrack entries originated by client IPv4.", by_client.get(mac, 0), {"mac": mac})

    def collect_rstats(self) -> None:
        import glob
        files = []
        for pat in self.cfg["rstats_files"].split(","):
            files += sorted(glob.glob(pat.strip()))
        last_exc: Exception | None = None
        for path in files:
            try:
                with gzip.open(path, "rb") as fh:
                    data = fh.read(65536)
                hist = parse_rstats(data)
                mtime = os.path.getmtime(path)
                break
            except (OSError, EOFError, SourceError, struct.error) as exc:
                last_exc = exc
        else:
            raise SourceError(f"no readable rstats file ({type(last_exc).__name__ if last_exc else 'none found'})")
        self.g("asus_router_rstats_file_mtime_seconds", "Modification time of the RSTATS history file used.", mtime)
        for day, (rx, tx) in hist["daily"].items():
            self.g("asus_router_rstats_daily_bytes", "RSTATS WAN bytes per day (Tomato format).", rx, {"date": day, "direction": "download"})
            self.g("asus_router_rstats_daily_bytes", "RSTATS WAN bytes per day (Tomato format).", tx, {"date": day, "direction": "upload"})
        for month, (rx, tx) in hist["monthly"].items():
            self.g("asus_router_rstats_monthly_bytes", "RSTATS WAN bytes per month (Tomato format).", rx, {"month": month, "direction": "download"})
            self.g("asus_router_rstats_monthly_bytes", "RSTATS WAN bytes per month (Tomato format).", tx, {"month": month, "direction": "upload"})
        # Calendar month to date and the previous month (rstats month keys are YYYY-MM, rstats_offset = 1).
        lt = time.localtime()
        y, m = lt.tm_year, lt.tm_mon
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        for period, key in (("current", f"{y:04d}-{m:02d}"), ("previous", f"{py:04d}-{pm:02d}")):
            if key in hist["monthly"]:
                rx, tx = hist["monthly"][key]
                for direction, v in (("download", rx), ("upload", tx)):
                    self.g("asus_router_wan_month_bytes", "WAN bytes in the current / previous calendar month (RSTATS).", v,
                           {"period": period, "month": key, "direction": direction})
        days = calendar.monthrange(y, m)[1]
        start = time.mktime((y, m, 1, 0, 0, 0, 0, 0, -1))
        self.g("asus_router_wan_month_days", "Days in the current calendar month.", days)
        self.g("asus_router_wan_month_elapsed_ratio", "Fraction of the current calendar month elapsed (local time).",
               min(1.0, max(0.0, (time.time() - start) / (days * 86400))))

    # -- sqlite helpers -------------------------------------------------------
    @staticmethod
    def _sqlite_ro(path: str, immutable: bool = False):
        import sqlite3
        if not os.path.exists(path):
            raise SourceError(f"{os.path.basename(path)} absent")
        uri = f"file:{path}?" + ("immutable=1" if immutable else "mode=ro")
        con = sqlite3.connect(uri, uri=True, timeout=3)
        con.execute("PRAGMA query_only = 1")
        return con

    def _sqlite_query(self, path: str, sql: str, args=(), immutable_first: bool = False):
        """Read-only query; falls back to immutable mode when dnsqd holds the lock.
        immutable_first skips the locked attempt (dnsqd keeps dns_query.db locked, which cost a 3 s wait)."""
        import sqlite3
        last = None
        for immutable in ((True,) if immutable_first else (False, True)):
            try:
                con = self._sqlite_ro(path, immutable)
                try:
                    return con.execute(sql, args).fetchall()
                finally:
                    con.close()
            except sqlite3.Error as exc:
                last = exc
        raise SourceError(f"sqlite {os.path.basename(path)}: {type(last).__name__}")

    def _name_maps(self):
        by_ip: dict[str, tuple[str, str]] = {}
        by_mac: dict[str, tuple[str, str]] = {}
        for mac, cl in self.clients.items():
            v = (mac, cl.get("hostname") or mac)
            by_mac[mac] = v
            if cl.get("mld_mac"):
                by_mac.setdefault(cl["mld_mac"], v)
            if cl.get("ip"):
                by_ip[cl["ip"]] = v
        # Devices that are not connected now (left, or the router rebooted) keep the name of the device registry:
        # without it their Traffic Analyzer and Pi-hole series are labeled with the bare MAC or IP and the per-client
        # panels, which select by name, show nothing for them. Connected clients always win; an IP goes to the
        # device that held it last.
        newest_ip: dict[str, int] = {}
        for mac, d in sorted(self._registry_devices().items(), key=lambda kv: int(kv[1].get("last", 0) or 0)):
            nm = str(d.get("name") or "")
            if not nm or nm == mac:
                continue
            v = (mac, nm)
            for m in (mac, d.get("mld") or ""):
                if m:
                    by_mac.setdefault(m, v)
            ip = str(d.get("ip") or "")
            if ip and ip not in by_ip or (ip in newest_ip and int(d.get("last", 0) or 0) >= newest_ip[ip]):
                by_ip[ip] = v
                newest_ip[ip] = int(d.get("last", 0) or 0)
        return by_ip, by_mac

    def _registry_devices(self) -> dict:
        """The device registry's devices (read once per run; empty when missing or unreadable)."""
        if getattr(self, "_reg_devs", None) is None:
            try:
                with open(self.cfg["client_registry_file"]) as fh:
                    reg = json.load(fh)
                devs = reg.get("devices") if isinstance(reg, dict) else None
                self._reg_devs = devs if isinstance(devs, dict) else {}
            except (OSError, ValueError, KeyError):
                self._reg_devs = {}
        return self._reg_devs

    # -- device registry (new / unnamed devices) ---------------------------------
    def collect_client_registry(self) -> None:
        path = self.cfg["client_registry_file"]
        now = int(time.time())
        try:
            with open(path) as fh:
                reg = json.load(fh)
            if not isinstance(reg, dict) or reg.get("v") != 1:
                raise ValueError
        except (OSError, ValueError):
            reg = None
        baseline_run = reg is None
        if baseline_run:
            reg = {"v": 1, "baseline": now, "devices": {}}
        devs = reg["devices"]
        # Names known to rotate private MACs (lower-case name -> last seen), kept client_registry_keep_days: after the
        # router was off longer than the 7 days rotated addresses are kept, the device is still recognised from the
        # original address alone instead of reporting each new address as a new device until enough pile up again.
        learned = reg.setdefault("rotating", {})
        sig = lambda: json.dumps([{m: {k: v for k, v in d.items() if k != "last"} for m, d in devs.items()},
                                  sorted(learned)], sort_keys=True)
        before = sig()
        for mac, cl in self.clients.items():
            present = bool(cl.get("wifi")) or bool(cl.get("arp")) or cl.get("fdb_age") is not None
            if not present:
                continue
            d = devs.setdefault(mac, {"first": now})
            d["last"] = now
            d["name"] = cl.get("hostname") or d.get("name", "")
            d["ip"] = cl.get("ip") or d.get("ip", "")
            d["medium"] = cl.get("medium") or d.get("medium", "unknown")
            ifn = cl.get("ifname") or ""
            if cl.get("medium") == "wifi" and ifn:
                d["ssid"] = self.nv.get(f"{ifn}_ssid", "") or d.get("ssid", "")
                d["band"] = cl.get("band") or d.get("band", "")
                d["ifname"] = ifn
            d["network"] = cl.get("bridge") or d.get("network", "")
            nm = getattr(self, "nm_dev", {}).get(mac) or getattr(self, "nm_dev", {}).get(cl.get("mld_mac") or "") or {}
            vend = str(nm.get("vendor") or "").strip()
            if vend and vend != str(nm.get("vendorclass") or "").strip() and not _PLACEHOLDER_RE.match(vend):
                d["vendor"] = vend[:60]       # networkmap puts the DHCP vendor class here when it knows no vendor
            if nm.get("vendorclass"):
                d["dhcp_class"] = str(nm["vendorclass"])[:60]
            hint = firmware_os_hint(nm)
            if hint[0]:
                d["os_hint"] = list(hint)
            if cl.get("mld_mac"):
                d["mld"] = cl["mld_mac"]
        base = int(reg["baseline"])
        rotated = self._rotated_macs(devs, learned)
        self._nmap_new(devs, base, now, rotated)
        keep = int(self.cfg["client_registry_keep_days"]) * 86400
        for name in [n for n, ts in learned.items() if now - int(ts) > keep]:
            del learned[name]
        for mac in [m for m, d in devs.items()
                    if now - int(d.get("last", 0)) > (7 * 86400 if m in rotated else keep)]:
            del devs[mac]
        cap = int(self.cfg["client_registry_max"])
        if len(devs) > cap:
            for mac, _ in sorted(devs.items(), key=lambda kv: kv[1].get("last", 0))[:len(devs) - cap]:
                del devs[mac]
        def save() -> None:
            self._reg_devs = devs
            due = now - int(reg.get("saved", 0)) >= int(self.cfg["client_registry_save_seconds"])
            if not (baseline_run or due or sig() != before):
                return          # only "last seen" moved: the next save (<= save_seconds) records it
            reg["saved"] = now
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(reg, fh, separators=(",", ":"))
            os.replace(tmp, path)
        save()

        self.g("asus_router_client_registry_baseline_timestamp_seconds",
               "When the device registry started (devices present then are not reported as new).", base)
        self.g("asus_router_client_registry_devices", "Devices in the registry.", len(devs))
        # Current name of every MAC in the registry (and its MLO MLD address, which the Traffic Analyzer uses),
        # valued with the last-seen time: dashboards join counters by MAC on the newest name, so a renamed
        # device keeps a single series instead of one per historical name.
        name_ts: dict[tuple, int] = {}
        for mac, d in devs.items():
            nm = d.get("name") or mac
            for m in (mac, d.get("mld") or ""):
                if m and name_ts.get((m, nm), -1) < int(d.get("last", 0)):
                    name_ts[(m, nm)] = int(d.get("last", 0))
        known = {m for m, _ in name_ts}
        for src in ("custom", "nmp"):       # devices that left before the registry existed (value 0 = never seen by it)
            for (sname, m), nm in sorted(getattr(self, "names", {}).items()):
                if sname == src and m not in known and nm:
                    name_ts[(m, nm)] = 0
                    known.add(m)
        for (m, nm), ts in sorted(name_ts.items()):
            self.g("asus_router_client_current_name", "Newest name per MAC for joins (value = last seen).", ts, {"mac": m, "name": nm})
        new24 = unnamed = rot24 = 0
        frozen = False
        for mac, d in sorted(devs.items()):
            last, first = int(d.get("last", 0)), int(d.get("first", 0))
            if now - last > 7 * 86400:
                continue
            name = d.get("name") or mac
            lbl = {"mac": mac, "name": name}
            self.g("asus_router_client_first_seen_timestamp_seconds", "First time the device was seen on the LAN.", first, lbl)
            self.g("asus_router_client_last_seen_timestamp_seconds", "Last time the device was seen on the LAN.", last, lbl)
            if now - last > 86400:
                continue
            reasons = []
            if first > base and now - first <= 86400:
                if mac in rotated:
                    rot24 += 1        # a known device back with a new private address
                else:
                    reasons.append("new")
                    new24 += 1
            if not d.get("name"):
                reasons.append("unnamed")
                unnamed += 1
            if "new" in reasons and self._emit_new_info(mac, d, name):
                frozen = True
            if reasons:
                self.g("asus_router_client_attention", "Device seen in the last 24 h that is new or has no name (value 1).", 1, {
                    "mac": mac, "name": name, "ip": d.get("ip", ""), "medium": d.get("medium", "unknown"),
                    "reasons": ", ".join(reasons), "private_mac": "yes" if is_private_mac(mac) else "no"})
        self.g("asus_router_clients_new_24h", "Devices first seen in the last 24 h (after the registry baseline).", new24)
        self.g("asus_router_clients_unnamed_24h", "Devices seen in the last 24 h without a name.", unnamed)
        self.g("asus_router_clients_mac_rotations_24h", "Known devices that came back in the last 24 h with a new "
               "private MAC address (not counted as new).", rot24)
        if frozen:
            save()        # new-device details frozen this run

    def _rotated_macs(self, devs: dict, learned: dict | None = None) -> set:
        """Private MACs that are a known device coming back with another random address: the name is real and
        already belongs to an older private MAC, and the name has used many private MACs (or is listed in
        mac_rotation_names, or was learned as rotating before). The threshold keeps apart several different phones
        that share a default name. When `learned` is given, names that reach the threshold are recorded in it
        (name -> newest last seen) so they stay recognised after their old addresses are pruned."""
        listed = {n.strip().lower() for n in self.cfg.get("mac_rotation_names", "").split(",") if n.strip()}
        need = max(2, to_int(self.cfg.get("mac_rotation_min_addresses"), 5))
        groups: dict[str, list] = {}
        for mac, d in devs.items():
            name = str(d.get("name") or "").strip()
            if name and name.upper() != mac.upper() and is_private_mac(mac) and not is_placeholder_name(name):
                groups.setdefault(name.lower(), []).append((int(d.get("first", 0)), mac))
        out = set()
        for name, macs in groups.items():
            known = name in listed or (learned is not None and name in learned)
            if len(macs) >= need or (known and len(macs) >= 2):
                out.update(mac for _, mac in sorted(macs)[1:])     # the oldest address is the original device
            if learned is not None and (len(macs) >= need or name in learned):
                learned[name] = max([int(learned.get(name, 0))] + [int(devs[m].get("last", 0)) for _, m in macs])
        return out

    def _nmap_new(self, devs: dict, base: int, now: int, skip: set | frozenset = frozenset()) -> None:
        """Fingerprint each NEW device once with nmap, in the background: start one scan per run at most and pick
        up finished ones on later runs (the collector itself never waits for nmap)."""
        on = self.cfg["nmap_new_devices"] == "yes" and os.access(self.cfg["nmap_binary"], os.X_OK)
        tmo = int(self.cfg["nmap_timeout_seconds"])
        busy = False
        for mac, d in devs.items():
            sc = d.get("scan")
            if not sc or sc.get("state") != "running":
                continue
            try:
                with open(sc["file"]) as fh:
                    res = parse_nmap_xml(fh.read())
            except (OSError, ValueError, KeyError) as exc:   # ValueError covers xml ParseError
                res = None if isinstance(exc, OSError) else {"error": "unreadable nmap output"}
            if res is not None:
                d["scan"] = dict(res, state="done", ts=now)
                with contextlib.suppress(OSError):
                    os.remove(sc["file"])
                log.info("nmap %s: %s", mac, res.get("os") or "no OS match")
            elif not pid_is(sc.get("pid", 0), "nmap") or now - int(sc.get("started", now)) > tmo + 120:
                d["scan"] = {"state": "failed", "ts": now}
            else:
                busy = True
        if not on or busy:
            return
        for mac, d in sorted(devs.items(), key=lambda kv: -int(kv[1].get("first", 0))):
            ip = d.get("ip", "")
            if (mac in skip or d.get("scan") or int(d.get("first", 0)) <= base or now - int(d.get("first", 0)) > 86400
                    or now - int(d.get("last", 0)) > 120 or not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip)):
                continue
            os.makedirs(self.cfg["nmap_dir"], exist_ok=True)
            out = os.path.join(self.cfg["nmap_dir"], mac.replace(":", "").lower() + ".xml")
            with contextlib.suppress(OSError):
                os.remove(out)
            env = dict(os.environ, PATH=SYS_PATH + ":/opt/bin:/opt/sbin", LC_ALL="C")
            try:
                proc = subprocess.Popen(nmap_argv(self.cfg["nmap_binary"], ip, out, tmo), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                                        start_new_session=True)
            except OSError as exc:
                d["scan"] = {"state": "failed", "ts": now}
                log.info("nmap %s: could not start (%s)", mac, type(exc).__name__)
                return
            d["scan"] = {"state": "running", "pid": proc.pid, "started": now, "file": out, "ip": ip}
            log.info("nmap %s (%s): scan started", mac, ip)
            return

    def _emit_new_info(self, mac: str, d: dict, name: str) -> bool:
        """Connection and OS details of a new device. Emitted once its nmap scan has ended (or cannot run), and
        frozen in the registry, so the alert built on it keeps one stable label set."""
        sc = d.get("scan") or {}
        if sc.get("state") == "running":
            return False
        if self.cfg["nmap_new_devices"] == "yes" and os.access(self.cfg["nmap_binary"], os.X_OK) and not sc \
                and time.time() - int(d.get("first", 0)) < 600:
            return False     # a scan is about to start: wait for it (at most 10 minutes)
        info = d.get("new_info")
        created = not info
        if created:
            hint = d.get("os_hint") or ["", ""]
            nm_os = sc.get("os", "") if sc.get("os_accuracy", 0) >= 85 else ""
            if nm_os:
                best, src = nm_os, f"nmap {sc.get('os_accuracy')}%"
            elif hint[0]:
                best, src = hint[0], hint[1]
            elif sc.get("os"):
                best, src = sc["os"], f"nmap guess {sc.get('os_accuracy', 0)}%"
            else:
                best, src = "unknown", ""
            medium = d.get("medium", "unknown")
            conn = ((f"Wi-Fi {d['ssid']}" + (f" ({d['band']})" if d.get("band") else "") if d.get("ssid") else "Wi-Fi")
                    if medium == "wifi"
                    else "Cable" if medium == "wired" else medium)
            info = {"name": name, "ip": d.get("ip", ""), "connection": conn, "network": d.get("network", ""),
                    "os": best, "os_source": src, "device_type": sc.get("device_type", ""),
                    "vendor": d.get("vendor") or sc.get("mac_vendor", "") or ("private MAC" if is_private_mac(mac) else ""),
                    "dhcp_class": d.get("dhcp_class", ""), "open_ports": sc.get("ports", ""),
                    "scan": sc.get("state") or ("not run" if self.cfg["nmap_new_devices"] == "yes" else "disabled")}
            d["new_info"] = info
        self.g("asus_router_client_new_info",
               "Details of a device first seen in the last 24 h: connection, OS (nmap / firmware), open ports (value 1).",
               1, dict(info, mac=mac))
        return created

    # -- syslog: Wi-Fi association events and SSH logins ----------------------
    def collect_syslog_events(self) -> None:
        """Counts new syslog lines since the last run. Resume point = newest timestamp and how many lines carried
        it (syslog has 1 s resolution), so rotation (syslog.log -> syslog.log-1) never counts a line twice."""
        path = self.cfg["syslog_state_file"]
        now = time.time()
        try:
            with open(path) as fh:
                st = json.load(fh)
            if st.get("v") != 2:
                raise ValueError      # v1 had SSH-only logins: start again from the syslog files
        except (OSError, ValueError):
            st = {"v": 2, "last_ts": 0, "last_n": 0, "wifi": {}, "login": {}}
        last_ts, last_n = int(st["last_ts"]), int(st["last_n"])
        new_ts, new_n, seen_at_last, read_any = last_ts, last_n, 0, False
        # WAN outages were added after v2: the first run reads them from the whole syslog (the Wi-Fi and login
        # counters keep their resume point so they are never counted twice).
        wan_backfill = "wan" not in st
        wan = st.setdefault("wan", {"down": None, "reason": "", "up_at": None, "prev_ts": None, "boots": 0,
                                    "counts": {}, "seconds": {}, "outages": []})
        # Where each file was read up to (by inode, so it follows syslog.log when it is renamed to syslog.log-1),
        # with the bytes just before that point to detect a file rewritten in place. Re-reading and parsing the
        # whole 1.2 MB every minute cost ~0.6 s of CPU; now only the lines added since the last run are parsed.
        old_pos, new_pos = st.get("pos") or {}, {}
        for f in [x.strip() for x in self.cfg["syslog_files"].split(",") if x.strip()]:
            try:
                with open(f, "rb") as fh:
                    ino = str(os.fstat(fh.fileno()).st_ino)
                    data, resumed = b"", False
                    p = old_pos.get(ino)
                    if p and not wan_backfill:
                        off, tail = int(p[0]), bytes.fromhex(p[1])
                        fh.seek(max(0, off - len(tail)))
                        if fh.read(len(tail)) == tail and fh.tell() == off:
                            data, resumed = fh.read(), True
                    if not resumed:
                        fh.seek(0)
                        data, off = fh.read(), 0
            except (OSError, ValueError):
                continue
            read_any = True
            end = data.rfind(b"\n") + 1          # a line still being written is read next time
            new_pos[ino] = [off + end, data[max(0, end - 32):end].hex() if end else (p[1] if resumed else "")]
            for ln in data[:end].decode("utf-8", "replace").splitlines():
                m = _SYSLOG_RE.match(ln)
                if not m:
                    continue
                ts = syslog_ts(*m.groups()[:5], now)
                if ts is None:
                    continue
                fresh = ts > last_ts
                if resumed:
                    fresh = True                  # written after the last run's read point
                elif ts == last_ts:
                    seen_at_last += 1
                    fresh = seen_at_last > last_n
                if not fresh:
                    if wan_backfill:
                        self._wan_line(wan, m.group(6).strip(), syslog_event(m.group(6).strip(), m.group(7) or ""), ts)
                    continue
                if ts > new_ts:
                    new_ts, new_n = ts, 1
                elif ts == new_ts:
                    new_n += 1
                ev = syslog_event(m.group(6).strip(), m.group(7) or "")
                self._wan_line(wan, m.group(6).strip(), ev, ts)
                if not ev or ev[0] == "wan":
                    continue
                if ev[0] == "wifi":
                    key = "|".join(ev[1:])
                    # hostapd often logs one disassociation twice in the same second (seen 2026-12-17: 428 lines for
                    # 262 events). A station cannot disassociate twice in one second without associating in between
                    # (a different key), so the same disconnect key at the same second is the duplicate line.
                    prev = st["wifi"].get(key)
                    if ev[3] in ("disconnect", "inactivity") and prev is not None and int(prev[1]) == ts:
                        continue
                    c = st["wifi"].setdefault(key, [0, ts])
                    c[0] += 1
                else:
                    key = "|".join(ev[1:5])
                    c = st["login"].setdefault(key, [0, ts])
                    c[0] += ev[5]
                c[1] = max(int(c[1]), ts)
        if not read_any:
            raise SourceError("no syslog file readable")
        st["last_ts"], st["last_n"], st["pos"] = new_ts, new_n, new_pos
        keep = now - int(self.cfg["syslog_keep_days"]) * 86400
        for fam in ("wifi", "login"):
            st[fam] = {k: v for k, v in st[fam].items() if v[1] >= keep}
        # The link came back but wanduck never logged "restored": close the outage at link-up after 5 minutes.
        if wan["down"] is not None and wan["up_at"] is not None and now - wan["up_at"] > 300:
            self._wan_close(wan, wan["up_at"])
        # The syslog can also miss the end entirely: after an unclean reboot the clock restarts from an older saved
        # time (seen 2026-12-12: 50 min behind), so "WAN was restored" is logged BEFORE the outage start and skipped
        # as already read; the outage then stayed open until the next reboot (a false 11 h outage). The collector
        # runs every minute: when NVRAM says the WAN is connected while an outage is open, the outage ends at the
        # first run that saw it connected (after 5 minutes, so wanduck's own "restored" line wins when it comes).
        connected = to_int((getattr(self, "nv", None) or {}).get("wan0_state_t"), -1) == 2
        if wan["down"] is not None and connected:
            seen = wan.setdefault("alive_at", int(now))
            if now - seen > 300:
                self._wan_close(wan, seen)
        else:
            wan.pop("alive_at", None)
        wan["outages"] = [o for o in wan["outages"] if o[1] >= keep][-30:]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(st, fh, separators=(",", ":"))
        os.replace(tmp, path)
        for key, (n, _) in sorted(st["wifi"].items()):
            mac, ifn, event = key.split("|")
            radio = ifn.split(".")[0] if ifn else ""
            band = self.radios.get(radio, {}).get("band") or ("unknown" if radio else "")
            self.c("asus_router_wifi_events_total",
                   "Wi-Fi station events from hostapd/driver syslog lines (connect, disconnect, inactivity, deauth, "
                   "mlo_assoc_fail), by station MAC.", n, {"mac": mac, "ifname": ifn, "band": band, "event": event})
        for key, (n, _) in sorted(st["login"].items()):
            service, result, method, src = key.split("|")
            self.c("asus_router_logins_total", "Router logins from syslog: service ssh (dropbear) or webui (ASUS web/app), "
                   "result ok/failed, method, source IP.", n, {"service": service, "result": result, "method": method, "source": src})
        self.g("asus_router_syslog_last_timestamp_seconds", "Newest syslog line read by the collector.", new_ts)
        self.c("asus_router_boots_total", "Router start-ups seen in the syslog (kernel boot lines).", wan["boots"])
        for reason in sorted(set(wan["counts"]) | {"link down", "reboot"}):
            lbl = {"reason": reason}
            self.c("asus_router_wan_outages_total", "Internet outages from the syslog: reason 'link down' (WAN cable / "
                   "modem / ISP) or 'reboot' (router restart).", wan["counts"].get(reason, 0), lbl)
            self.c("asus_router_wan_downtime_seconds_total", "Seconds without Internet from the syslog outages, by reason.",
                   wan["seconds"].get(reason, 0), lbl)
        self.g("asus_router_wan_outage_open", "1 while the syslog shows the WAN down and not yet restored.",
               1 if wan["down"] is not None else 0)
        fmt = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))
        for start, end, reason in wan["outages"][-20:]:
            lbl = {"start": fmt(start), "end": fmt(end), "reason": reason}
            self.g("asus_router_wan_outage_seconds", "One recent Internet outage from the syslog (last 20, syslog_keep_days): "
                   "value = duration in seconds.", end - start, lbl)
            self.g("asus_router_wan_outage_start_timestamp_seconds", "Unix time one recent Internet outage began (same "
                   "series as asus_router_wan_outage_seconds; dashboard annotations).", start, lbl)

    @staticmethod
    def _wan_close(wan: dict, end: int) -> None:
        start, reason = int(wan["down"]), wan["reason"] or "link down"
        end = max(int(end), start)
        wan["outages"].append([start, end, reason])
        wan["counts"][reason] = wan["counts"].get(reason, 0) + 1
        wan["seconds"][reason] = wan["seconds"].get(reason, 0) + (end - start)
        wan["down"], wan["reason"], wan["up_at"] = None, "", None
        wan.pop("alive_at", None)

    def _wan_line(self, wan: dict, prog: str, ev: tuple | None, ts: int) -> None:
        # At boot the clock is restored from a saved value (a few seconds BEFORE the shutdown) and corrected by NTP
        # later: a reboot outage starts at the last line logged before syslogd restarted ("syslogd exiting").
        if prog == "syslogd started":
            wan["pre_boot_ts"] = wan.get("prev_ts")
        if ev and ev[0] == "wan":
            self._wan_event(wan, ev[1], ts)
        wan["prev_ts"] = ts

    def _wan_event(self, wan: dict, event: str, ts: int) -> None:
        """Outage = from the WAN going down (or the last line logged before a router reboot) until wanduck logs
        'WAN was restored.'. A boot always logs 'link down' a few seconds later: that is part of the same outage.
        Reboot durations are approximate (they do not include the seconds the clock lost while the router was off)."""
        if event == "boot":
            wan["boots"] += 1
            if wan["down"] is None:
                wan["down"] = wan.get("pre_boot_ts") or ts
                wan["reason"] = "reboot"
            elif wan["reason"] == "link down" and (wan.get("pre_boot_ts") or ts) - wan["down"] <= 120:
                # A clean reboot ('service reboot', the web UI) takes the WAN down first and logs 'link down' a few
                # seconds before the router restarts: same outage, caused by the reboot.
                wan["reason"] = "reboot"
            wan["pre_boot_ts"] = None
            wan["up_at"] = None
        elif event == "link_down":
            if wan["down"] is None:
                wan["down"], wan["reason"] = ts, "link down"
            wan["up_at"] = None
        elif event == "link_up":
            if wan["down"] is not None:
                wan["up_at"] = ts
        elif event == "restored" and wan["down"] is not None:
            self._wan_close(wan, ts)

    def _usb_fs(self) -> tuple[str, str, str]:
        """(device, mount point, fstype) of the ext filesystem that holds usb_disk_path (Entware)."""
        target = os.path.realpath(self.cfg["usb_disk_path"])
        best = None
        for ln in read_text(self.cfg["usb_mounts_file"]).splitlines():
            f = ln.split()
            if len(f) < 3 or not f[0].startswith("/dev/") or not f[2].startswith("ext"):
                continue
            mnt = f[1].replace("\\040", " ")
            if target == mnt or target.startswith(mnt.rstrip("/") + "/"):
                if best is None or len(mnt) > len(best[1]):
                    best = (f[0], mnt, f[2])
        if not best:
            raise SourceError(f"no ext filesystem holds {target}")
        return best

    def collect_usb_disk(self) -> None:
        """Health of the USB disk: ext4 keeps an error count and the bytes written over the filesystem's life (the only
        early signs on flash sticks, which have no SMART). Read-only (/proc/mounts, /sys)."""
        dev, mnt, fstype = self._usb_fs()
        part = os.path.basename(dev)
        root = self.cfg["usb_sys_root"]
        fsdir = os.path.join(root, "fs", "ext4", part)
        def num(path):
            try:
                return to_int(read_text(path).strip())
            except OSError:
                return None
        errors = num(os.path.join(fsdir, "errors_count"))
        if errors is None:
            raise SourceError(f"{fsdir}/errors_count unreadable")
        disk = re.sub(r"p?\d+$", "", part)
        def text(name):
            try:
                return read_text(os.path.join(root, "block", disk, "device", name)).strip()[:40]
            except OSError:
                return ""
        self.g("asus_router_usb_disk_info", "USB disk holding Entware (vendor, model, partition, mount point).", 1,
               {"device": part, "vendor": text("vendor"), "model": text("model"), "mountpoint": mnt, "fstype": fstype})
        sectors = num(os.path.join(root, "block", disk, "size"))
        if sectors:
            self.g("asus_router_usb_disk_size_bytes", "Size of the USB disk.", sectors * 512)
        self.g("asus_router_usb_fs_errors", "Errors recorded by the kernel in the USB filesystem (ext4 errors_count, "
               "kept until a filesystem check). Above 0 = failing disk or unclean power loss.", errors)
        last = num(os.path.join(fsdir, "last_error_time"))
        if last:
            self.g("asus_router_usb_fs_last_error_timestamp_seconds", "Time of the newest USB filesystem error.", last)
        kb = num(os.path.join(fsdir, "lifetime_write_kbytes"))
        if kb is not None:
            self.c("asus_router_usb_fs_written_bytes_total", "Bytes written to the USB filesystem since it was created "
                   "(ext4 lifetime_write_kbytes): the wear of the flash drive.", kb * 1024)

    def _smartctl(self, disk: str, dtype: str) -> dict | None:
        try:
            _, out = run_cmd([self.cfg["usb_smart_binary"], "-j", "-i", "-H", "-A", "-d", dtype, disk], self.timeout)
            data = json.loads(out)
        except (SourceError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        if "nvme_smart_health_information_log" in data or "smart_status" in data or "ata_smart_attributes" in data:
            return data
        return None

    @staticmethod
    def _smart_values(data: dict) -> dict:
        """Fields kept from smartctl -j output (NVMe health log, or the generic keys for SATA disks)."""
        v: dict = {"model": str(data.get("model_name") or "")[:40], "firmware": str(data.get("firmware_version") or "")[:20]}
        st = data.get("smart_status")
        if isinstance(st, dict) and "passed" in st:
            v["passed"] = 1 if st["passed"] else 0
        t = (data.get("temperature") or {}).get("current")
        if t is not None:
            v["temperature"] = t
        poh = (data.get("power_on_time") or {}).get("hours")
        if poh is not None:
            v["power_on_hours"] = poh
        if data.get("power_cycle_count") is not None:
            v["power_cycles"] = data["power_cycle_count"]
        used = (data.get("endurance_used") or {}).get("current_percent")
        if used is not None:
            v["percentage_used"] = used
        nv = data.get("nvme_smart_health_information_log")
        if isinstance(nv, dict):
            for key in ("critical_warning", "available_spare", "available_spare_threshold", "percentage_used",
                        "data_units_read", "data_units_written", "power_cycles", "power_on_hours", "unsafe_shutdowns",
                        "media_errors", "num_err_log_entries", "warning_temp_time", "critical_comp_time"):
                if isinstance(nv.get(key), int):
                    v[key] = nv[key]
            sensors = nv.get("temperature_sensors")
            if isinstance(sensors, list):
                v["sensors"] = [x if isinstance(x, int) else None for x in sensors[:8]]
        return v

    AIPROTECTION_FEATURES = {"malicious_sites": "ark_mals_enable", "ips": "ark_ids_enable",
                             "ad_blocking": "ark_adblock_enable", "tracker_blocking": "ark_tracker_enable"}

    @staticmethod
    def _process_running(comm_name: str) -> bool:
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    with open(f"/proc/{pid}/comm") as fh:
                        if fh.read().strip() == comm_name:
                            return True
                except OSError:
                    continue
        return False

    def collect_aiprotection(self) -> None:
        nv = self._nvram_get(list(self.AIPROTECTION_FEATURES.values()) + ["ark_sig_ver"])
        for feature, key in self.AIPROTECTION_FEATURES.items():
            self.g("asus_router_aiprotection_feature_enabled", "AiProtection feature switched on in the router (1 = on).",
                   1 if nv.get(key) == "1" else 0, {"feature": feature})
        self.g("asus_router_aiprotection_engine_running", "1 when the AiProtection engine (ark_service) is running.",
               1 if self._process_running("ark_service") else 0)
        ver = nv.get("ark_sig_ver", "").strip()
        self.g("asus_router_aiprotection_signature_info", "AiProtection signature version (none = not downloaded).",
               1, {"version": ver[:40] or "none"})
        newest = 0.0
        try:
            for f in os.listdir(self.cfg["aiprotection_sig_dir"]):
                newest = max(newest, os.stat(os.path.join(self.cfg["aiprotection_sig_dir"], f)).st_mtime)
        except OSError:
            pass
        if newest:
            self.g("asus_router_aiprotection_signature_load_timestamp_seconds",
                   "When the engine loaded its signature files (engine start or signature update).", int(newest))

    def collect_usb_smart(self) -> None:
        """SMART health of the USB SSD (temperature, wear, writes, errors). smartctl runs at most every
        usb_smart_interval_seconds; the values in between come from a RAM cache. Read-only commands."""
        dev, _, _ = self._usb_fs()
        disk = re.sub(r"(?<=[a-z])\d+$", "", dev) if not re.search(r"nvme\d+n\d+p\d+$", dev) else re.sub(r"p\d+$", "", dev)
        cache_file = self.cfg["usb_smart_cache_file"]
        now = time.time()
        cache = None
        try:
            with open(cache_file) as fh:
                cache = json.load(fh)
        except (OSError, ValueError):
            cache = None
        fresh = (isinstance(cache, dict) and cache.get("disk") == disk and cache.get("values")
                 and now - float(cache.get("ts", 0)) < float(self.cfg["usb_smart_interval_seconds"]))
        if not fresh:
            types = [t.strip() for t in self.cfg["usb_smart_device_types"].split(",") if t.strip()]
            known = cache.get("type") if isinstance(cache, dict) and cache.get("disk") == disk else None
            if known in types:
                types.remove(known)
                types.insert(0, known)
            data = dtype = None
            for t in types:
                data = self._smartctl(disk, t)
                if data:
                    dtype = t
                    break
            if not data:
                raise SourceError(f"no SMART data from {disk} (tried {', '.join(types)})")
            cache = {"disk": disk, "type": dtype, "ts": now, "values": self._smart_values(data)}
            try:
                write_atomic(cache_file, json.dumps(cache))
            except OSError:
                pass
        v = cache["values"]
        lbl = {"device": os.path.basename(disk)}
        self.g("asus_router_usb_smart_info", "SSD behind the USB bridge as SMART reports it (model, firmware, bridge type).",
               1, dict(lbl, model=v.get("model", ""), firmware=v.get("firmware", ""), bridge=str(cache.get("type"))))
        self.g("asus_router_usb_smart_read_timestamp_seconds", "When smartctl last read the SSD.", round(float(cache["ts"])), lbl)
        gauges = (
            ("passed", "asus_router_usb_smart_passed", "SMART overall health self-assessment: 1 passed, 0 failed."),
            ("temperature", "asus_router_usb_disk_temperature_celsius", "SSD temperature (composite sensor)."),
            ("percentage_used", "asus_router_usb_disk_percentage_used", "SSD endurance used, percent of the rated life "
             "(NVMe Percentage Used; can exceed 100)."),
            ("available_spare", "asus_router_usb_disk_available_spare_percent", "Spare NAND blocks left, percent."),
            ("available_spare_threshold", "asus_router_usb_disk_available_spare_threshold_percent",
             "Spare level below which the SSD reports a critical warning."),
            ("critical_warning", "asus_router_usb_disk_critical_warning", "NVMe critical warning bits (0 = none)."),
            ("power_on_hours", "asus_router_usb_disk_power_on_hours", "Hours the SSD has been powered on."),
        )
        for key, name, help_text in gauges:
            if v.get(key) is not None:
                self.g(name, help_text, v[key], lbl)
        for i, t in enumerate(v.get("sensors") or []):
            if t is not None:
                self.g("asus_router_usb_disk_sensor_temperature_celsius", "SSD temperature sensors (sensor 2 is usually "
                       "the controller).", t, dict(lbl, sensor=str(i + 1)))
        counters = (
            ("data_units_written", "asus_router_usb_disk_written_bytes_total", "Bytes written to the SSD NAND by the host "
             "over its life (NVMe data units x 512000).", 512000),
            ("data_units_read", "asus_router_usb_disk_read_bytes_total", "Bytes read from the SSD over its life.", 512000),
            ("power_cycles", "asus_router_usb_disk_power_cycles_total", "SSD power cycles.", 1),
            ("unsafe_shutdowns", "asus_router_usb_disk_unsafe_shutdowns_total", "Power losses without a clean shutdown "
             "(unplugging, power cuts).", 1),
            ("media_errors", "asus_router_usb_disk_media_errors_total", "Unrecovered data integrity errors (above 0 = "
             "failing NAND).", 1),
            ("num_err_log_entries", "asus_router_usb_disk_error_log_entries_total", "NVMe error log entries (mostly "
             "rejected commands; not data loss).", 1),
            ("warning_temp_time", "asus_router_usb_disk_warning_temperature_minutes_total", "Minutes spent above the "
             "warning temperature.", 1),
            ("critical_comp_time", "asus_router_usb_disk_critical_temperature_minutes_total", "Minutes spent above the "
             "critical temperature.", 1),
        )
        for key, name, help_text, mult in counters:
            if v.get(key) is not None:
                self.c(name, help_text, v[key] * mult, lbl)

    def collect_upnp(self) -> None:
        running = 0
        try:
            running = 1 if run_cmd(["pidof", "miniupnpd"], self.timeout)[0] == 0 else 0
        except SourceError:
            pass
        self.g("asus_router_upnp_enabled", "UPnP enabled for the WAN in the router settings (wan0_upnp_enable).",
               1 if self.nv.get("wan0_upnp_enable") == "1" and self.nv.get("upnp_enable") != "0" else 0)
        self.g("asus_router_upnp_running", "miniupnpd is running.", running)
        try:
            with open(self.cfg["upnp_leases_file"]) as fh:
                maps = parse_upnp_leases(fh.read())
        except OSError:
            maps = []      # no lease file while UPnP is off or nothing is mapped
        for mp in maps:
            self.g("asus_router_upnp_mapping", "Port forwarded by a LAN app through UPnP (value 1).", 1, mp)
        self.g("asus_router_upnp_mappings", "Active UPnP port mappings.", len(maps))

    def collect_processes(self) -> None:
        watch = {w.strip() for w in self.cfg["processes_watch"].split(",") if w.strip()}
        rss: dict[str, int] = {}
        pss: dict[str, int] = {}
        cnt: dict[str, int] = {}
        cpu: dict[str, float] = {}
        tck = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        seen: set = set()
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open(f"/proc/{pid}/comm") as fh:
                    comm = fh.read().strip()
                with open(f"/proc/{pid}/cmdline", "rb") as fh:
                    cmd = fh.read().decode("utf-8", "replace").split("\0")
                name = process_name(comm, cmd)
                seen.add(name)
                if name not in watch:
                    continue
                kb = 0
                with open(f"/proc/{pid}/status") as fh:
                    for ln in fh:
                        if ln.startswith("VmRSS:"):
                            kb = to_int(ln.split()[1], 0)
                            break
            except OSError:
                continue          # process ended while reading
            # PSS: shared pages divided among the processes sharing them. Summing RSS counted the memory of forked
            # children (pihole-FTL TCP workers) once per child: 408 MB shown for ~30 MB real (2026-12-04).
            try:
                with open(f"/proc/{pid}/smaps_rollup") as fh:
                    for ln in fh:
                        if ln.startswith("Pss:"):
                            pss[name] = pss.get(name, 0) + to_int(ln.split()[1], 0) * 1024
                            break
            except OSError:
                pass
            rss[name] = rss.get(name, 0) + kb * 1024
            cnt[name] = cnt.get(name, 0) + 1
            try:
                with open(f"/proc/{pid}/stat") as fh:
                    st = proc_stat_cpu(fh.read())
                if st is not None:
                    cpu[name] = cpu.get(name, 0.0) + st / tck
            except OSError:
                pass
        for svc in [w.strip() for w in self.cfg["services_watch"].split(",") if w.strip()]:
            self.g("asus_router_service_up", "1 when the router service has a running process.", 1 if svc in seen else 0,
                   {"service": svc})
        if not rss:
            raise SourceError("no watched process found")
        for name in sorted(rss):
            self.g("asus_router_process_resident_bytes", "Resident memory (RSS) of the watched processes, summed by name.",
                   rss[name], {"process": name})
            self.g("asus_router_process_count", "Running processes per watched name.", cnt[name], {"process": name})
            if name in cpu:
                self.c("asus_router_process_cpu_seconds_total", "CPU time of the watched processes, summed by name; "
                       "includes finished children, so forked workers that exit do not make it go down.",
                       cpu[name], {"process": name})
            if name in pss:
                self.g("asus_router_process_pss_bytes", "Proportional memory (PSS: shared pages split among the processes "
                       "sharing them) of the watched processes, summed by name.", pss[name], {"process": name})

    # -- ASUS Traffic Analyzer history ------------------------------------------
    def collect_app_history(self) -> None:
        db = self.cfg["app_history_db"]
        now = int(time.time())
        rows = self._sqlite_query(db, "SELECT mac, app_name, tx, rx, timestamp FROM app_sum WHERE timestamp >= ?", (now - 31 * 86400,))
        _, by_mac = self._name_maps()
        windows = {"24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
        per_app = {w: {} for w in windows}
        per_client = {w: {} for w in ("24h", "7d")}
        daily: dict[tuple, list] = {}
        days: dict[int, str] = {}    # every app of a 10-minute row shares its timestamp: format each one once
        last_ts = 0
        for mac, app, tx, rx, ts in rows:
            try:
                tx, rx, ts = int(tx or 0), int(rx or 0), int(ts)
            except (TypeError, ValueError):
                self.reg.rejected += 1
                continue
            mac = norm_mac(mac) or str(mac)
            app = str(app or "others")[:64]
            last_ts = max(last_ts, ts)
            age = now - ts
            for w, sec in windows.items():
                if age <= sec:
                    a = per_app[w].setdefault(app, [0, 0])
                    a[0] += tx
                    a[1] += rx
                    if w in per_client:
                        c = per_client[w].setdefault((mac, app), [0, 0])
                        c[0] += tx
                        c[1] += rx
            day = days.get(ts)
            if day is None:
                day = days[ts] = time.strftime("%Y-%m-%d", time.localtime(ts))
            d = daily.setdefault((day, app), [0, 0])
            d[0] += tx
            d[1] += rx
        if last_ts:
            self.g("asus_router_app_history_last_timestamp_seconds", "Newest 10-minute row in the Traffic Analyzer history.", last_ts)
        top_n = int(self.cfg["app_history_top_apps"])
        for w, apps in per_app.items():
            ranked = sorted(apps.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
            rest = [0, 0]
            for i, (app, (tx, rx)) in enumerate(ranked):
                if i >= top_n:
                    rest[0] += tx
                    rest[1] += rx
                    continue
                self.g("asus_router_app_history_bytes", "Traffic Analyzer bytes per application over a window (rx = download).", rx, {"app": app, "window": w, "direction": "download"})
                self.g("asus_router_app_history_bytes", "Traffic Analyzer bytes per application over a window (rx = download).", tx, {"app": app, "window": w, "direction": "upload"})
            if rest != [0, 0]:
                self.g("asus_router_app_history_bytes", "Traffic Analyzer bytes per application over a window (rx = download).", rest[1], {"app": "(rest)", "window": w, "direction": "download"})
                self.g("asus_router_app_history_bytes", "Traffic Analyzer bytes per application over a window (rx = download).", rest[0], {"app": "(rest)", "window": w, "direction": "upload"})
        # Daily totals for the main applications of the last 30 days.
        top_daily = {a for a, _ in sorted(per_app["30d"].items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:int(self.cfg["app_history_daily_apps"])]}
        agg: dict[tuple, list] = {}
        for (day, app), (tx, rx) in daily.items():
            k = (day, app if app in top_daily else "(rest)")
            a = agg.setdefault(k, [0, 0])
            a[0] += tx
            a[1] += rx
        for (day, app), (tx, rx) in agg.items():
            self.g("asus_router_app_daily_bytes", "Traffic Analyzer bytes per application and local day (rx = download).", rx, {"date": day, "app": app, "direction": "download"})
            self.g("asus_router_app_daily_bytes", "Traffic Analyzer bytes per application and local day (rx = download).", tx, {"date": day, "app": app, "direction": "upload"})
        self._client_month(rows, now, by_mac)
        # Per client: top applications per window.
        cn = int(self.cfg["app_history_client_apps"])
        for w, d in per_client.items():
            by_c: dict[str, list] = {}
            for (mac, app), v in d.items():
                by_c.setdefault(mac, []).append((app, v))
            for mac, lst in by_c.items():
                _, name = by_mac.get(mac, (mac, mac))
                for app, (tx, rx) in sorted(lst, key=lambda x: -(x[1][0] + x[1][1]))[:cn]:
                    lbl = {"mac": mac, "name": name, "app": app, "window": w}
                    self.g("asus_router_client_app_history_bytes", "Traffic Analyzer bytes per client and application over a window.", rx, dict(lbl, direction="download"))
                    self.g("asus_router_client_app_history_bytes", "Traffic Analyzer bytes per client and application over a window.", tx, dict(lbl, direction="upload"))

    def _client_month(self, rows, now: int, by_mac: dict) -> None:
        """Per-client totals for the current and previous calendar month, accumulated in a state file.

        Only 10-minute buckets older than the newest one in the database are added (the newest may still be
        written), each exactly once (last_ts). The month rolls over to "previous" on the first run of a new month.
        """
        path = self.cfg["client_month_file"]
        try:
            with open(path) as f:
                st = json.load(f)
        except (OSError, ValueError):
            st = {}
        lt = time.localtime(now)
        key = f"{lt.tm_year:04d}-{lt.tm_mon:02d}"
        month_start = int(time.mktime((lt.tm_year, lt.tm_mon, 1, 0, 0, 0, 0, 0, -1)))
        clean = []
        for mac, _app, tx, rx, ts in rows:
            try:
                clean.append((norm_mac(mac) or str(mac), int(tx or 0), int(rx or 0), int(ts)))
            except (TypeError, ValueError):
                continue
        newest = max((r[3] for r in clean), default=0)

        def add(blk: dict, lo: int, hi: int) -> int:
            """Add complete buckets lo < ts < hi (and older than the newest bucket) to blk; return the count."""
            n = 0
            for mac, tx, rx, ts in clean:
                if lo < ts < hi and ts < newest:
                    c = blk["clients"].setdefault(mac, [0, 0])
                    c[0] += tx
                    c[1] += rx
                    blk["since"] = min(blk.get("since") or ts, ts)
                    n += 1
            return n

        changed = 0
        rolled = st.get("month") != key
        if rolled:
            prev = st.get("previous")
            if st.get("month"):
                # Close the old month first: its last buckets may not have been added yet.
                st.setdefault("clients", {})
                changed += add(st, int(st.get("last_ts", 0)), month_start)
                prev = {"month": st["month"], "clients": st["clients"], "since": st.get("since")}
            st = {"month": key, "clients": {}, "last_ts": max(int(st.get("last_ts", 0)), month_start - 1), "since": None,
                  "previous": prev}
        last = int(st.get("last_ts", 0))
        changed += add(st, max(last, month_start - 1), 1 << 62)
        done = [r[3] for r in clean if last < r[3] < newest]
        if done:
            st["last_ts"] = max(done)
        if changed or rolled or done:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            write_atomic(path, json.dumps(st))
        for period, blk in (("current", st), ("previous", st.get("previous") or {})):
            for mac, (tx, rx) in (blk.get("clients") or {}).items():
                _, name = by_mac.get(mac, (mac, mac))
                for direction, v in (("download", rx), ("upload", tx)):
                    self.g("asus_router_client_month_bytes", "Traffic Analyzer bytes per client and calendar month.", v,
                           {"mac": mac, "name": name, "period": period, "month": blk.get("month", ""), "direction": direction})
        if st.get("since"):
            self.g("asus_router_client_month_since_timestamp_seconds", "First 10-minute bucket counted in the current month.", st["since"])

    # -- own service classification -----------------------------------------
    def _dns_names_by_ip(self, now: int) -> dict:
        rows = self._sqlite_query(self.cfg["service_dns_db"],
                                  "SELECT resolve_ip, name FROM dns_query WHERE is_v4 = 1 AND timestamp >= ?", (now - 24 * 3600,),
                                  immutable_first=True)
        names: dict[str, set] = {}
        for rip, name in rows:
            ip = ip_from_le_int(rip)
            if ip and name:
                names.setdefault(ip, set()).add(str(name))
        return names

    def _dns_log_names(self, state: dict) -> dict:
        """New lines of the dnsmasq query log since the last run (offset kept in the state)."""
        path = self.cfg["service_dns_log"]
        cap = int(self.cfg["service_dns_log_max_read"])
        try:
            st = os.stat(path)
        except OSError:
            return {}
        pos = state.get("log_pos")
        if not pos or pos[0] != st.st_ino or pos[1] > st.st_size:
            pos = [st.st_ino, max(0, st.st_size - cap // 2), []]
        start = max(pos[1], st.st_size - cap)
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                data = fh.read(st.st_size - start)
        except OSError:
            return {}
        end = data.rfind(b"\n") + 1   # keep a partial last line for the next run
        lines = data[:end].decode("utf-8", "replace").splitlines()
        if start != pos[1] and lines:
            lines = lines[1:]           # started mid-line
        mapping, chain = parse_dns_log(lines, pos[2] if start == pos[1] else None)
        state["log_pos"] = [st.st_ino, start + end, chain[-8:]]
        return mapping

    def collect_service_traffic(self) -> None:
        if not getattr(self, "ct_lines", None):
            raise SourceError("no conntrack lines (conntrack source disabled or failed)")
        now = int(time.time())
        path = self.cfg["service_state_file"]
        try:
            with open(path) as fh:
                state = json.load(fh)
            if not isinstance(state, dict) or state.get("v") != 1:
                raise ValueError
        except (OSError, ValueError):
            state = None
        first_run = state is None
        if first_run:
            state = {"v": 1, "flows": {}, "totals": {}, "ipsvc": {}, "since": now}
        ipsvc = state["ipsvc"]
        for k in [k for k in state["totals"] if k.endswith("|Unresolved")]:
            del state["totals"][k]   # label used before 2026-12-03, replaced by the per-protocol ones
        names: dict[str, set] = {}
        try:
            names = self._dns_names_by_ip(now)
        except SourceError as exc:
            log.info("service_traffic: dns_query.db unavailable (%s)", exc)
        for ip, n in self._dns_log_names(state).items():
            names.setdefault(ip, set()).update(n)
        for ip, n in names.items():
            svc = classify_names(n)
            # A bare CDN answer never replaces a service already learned for that address.
            if svc and not (is_weak_service(svc) and ip in ipsvc and not is_weak_service(ipsvc[ip][0])):
                ipsvc[ip] = [svc, now]
        for ip in [k for k, v in ipsvc.items() if now - int(v[1]) > 2 * 86400]:
            del ipsvc[ip]
        labels = parse_ip_labels(self.cfg.get("service_ip_labels", ""))
        by_ip, _ = self._name_maps()
        old_flows = state["flows"]
        new_flows: dict[str, list] = {}
        totals = state["totals"]
        for ln in self.ct_lines:
            f = parse_ct_flow(ln)
            if not f:
                continue
            key, proto, src, dst, dport, up, down = f
            if src not in by_ip or is_private_ipv4(dst):
                continue
            prev = old_flows.get(key)
            if prev and up >= prev[0] and down >= prev[1]:
                d_up, d_down, svc = up - prev[0], down - prev[1], prev[2]
                if is_weak_service(svc):   # the DNS answer may arrive after the flow started
                    svc = (ipsvc.get(dst) or [""])[0] or fallback_service(proto, dport)
            else:
                svc = (ipsvc.get(dst) or [""])[0] or fallback_service(proto, dport)
                d_up, d_down = (0, 0) if first_run else (up, down)
            if dst in labels:
                svc = labels[dst]
            new_flows[key] = [up, down, svc]
            if d_up or d_down:
                mac, _ = by_ip[src]
                t = totals.setdefault(f"{mac}|{svc}", [0, 0])
                t[0] += d_up
                t[1] += d_down
        state["flows"] = new_flows
        state["ts"] = now
        # Bound the number of exported series: fold the smallest pairs into "Other" per client.
        limit = int(self.cfg["service_max_series"])
        if len(totals) > limit:
            ranked = sorted(totals.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
            keep = dict(ranked[:limit - 50])
            for k, (u, d) in ranked[limit - 50:]:
                mac = k.split("|", 1)[0]
                o = keep.setdefault(f"{mac}|Other", [0, 0])
                o[0] += u
                o[1] += d
            totals = state["totals"] = keep
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(state, fh, separators=(",", ":"))
        os.replace(tmp, path)
        _, by_mac = self._name_maps()
        self.g("asus_router_service_state_since_timestamp_seconds", "Start of the current service counters (state reset on reboot).", state.get("since", now))
        self.g("asus_router_service_flows", "Client-to-Internet conntrack flows tracked for service attribution.", len(new_flows))
        for k, (u, d) in totals.items():
            mac, svc = k.split("|", 1)
            _, name = by_mac.get(mac, (mac, mac))
            lbl = {"mac": mac, "name": name, "service": svc}
            self.c("asus_router_service_receive_bytes_total", "Bytes downloaded per client and service (conntrack + DNS attribution).", d, lbl)
            self.c("asus_router_service_transmit_bytes_total", "Bytes uploaded per client and service (conntrack + DNS attribution).", u, lbl)

    # -- Pi-hole per client ----------------------------------------------------
    def collect_speedtest(self) -> None:
        """Newest speed test, from the dashboard service or the ASUS web UI (read-only JFFS)."""
        recs = []
        try:
            with open(self.cfg["speedtest_results_file"]) as f:
                recs += [r for r in json.load(f).get("history", []) if isinstance(r, dict) and r.get("ts")]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            log.warning("speedtest results unreadable: %s", e)
        try:
            with open(self.cfg["speedtest_asus_history"]) as f:
                recs += read_ookla_history(f.read(), "asus_ui")
        except FileNotFoundError:
            pass
        n = len(recs)
        self.g("asus_router_speedtest_results", "Speed test results available (dashboard + ASUS web UI).", n)
        if not recs:
            return
        last = max(recs, key=lambda r: r["ts"])
        self.g("asus_router_speedtest_timestamp_seconds", "Unix time of the newest speed test.", last["ts"])
        self.g("asus_router_speedtest_download_bps", "Newest speed test download (bits/s).", last.get("download_bps"))
        self.g("asus_router_speedtest_upload_bps", "Newest speed test upload (bits/s).", last.get("upload_bps"))
        if last.get("latency_ms") is not None:
            self.g("asus_router_speedtest_latency_seconds", "Newest speed test idle latency.", float(last["latency_ms"]) / 1000)
        if last.get("jitter_ms") is not None:
            self.g("asus_router_speedtest_jitter_seconds", "Newest speed test jitter.", float(last["jitter_ms"]) / 1000)
        if last.get("packet_loss") is not None:
            self.g("asus_router_speedtest_packet_loss_ratio", "Newest speed test packet loss (0-1).", float(last["packet_loss"]) / 100)
        self.g("asus_router_speedtest_info", "Newest speed test server and origin.", 1,
               {"server": last.get("server", ""), "location": last.get("location", ""), "isp": last.get("isp", ""),
                "source": last.get("source", ""), "url": last.get("url", "")})
        # Latency under load: only dashboard tests measure it (asus_speedtest.py pings during the test).
        bloat = [r for r in recs if r.get("bufferbloat_ms") is not None]
        if bloat:
            b = max(bloat, key=lambda r: r["ts"])
            self.g("asus_router_speedtest_bufferbloat_timestamp_seconds", "Unix time of the newest test with latency "
                   "under load.", b["ts"])
            self.g("asus_router_speedtest_bufferbloat_seconds", "Extra latency under load (bufferbloat) in the newest "
                   "dashboard speed test: worst loaded median minus idle median.", float(b["bufferbloat_ms"]) / 1000,
                   {"grade": b.get("bufferbloat_grade", ""), "target": b.get("bloat_target", "")})
            for direction, key in (("idle", "idle_latency_ms"), ("download", "loaded_latency_download_ms"),
                                   ("upload", "loaded_latency_upload_ms")):
                if b.get(key) is not None:
                    self.g("asus_router_speedtest_loaded_latency_seconds", "Median ping during the newest dashboard "
                           "speed test: idle (before the download), download and upload.", float(b[key]) / 1000,
                           {"direction": direction})

    def collect_pihole_clients(self) -> None:
        cache = self.cfg["pihole_cache_file"]
        now = int(time.time())
        data = None
        try:
            if now - os.path.getmtime(cache) < float(self.cfg["pihole_cache_seconds"]):
                with open(cache) as fh:
                    data = json.load(fh)
                if "blocked_l" not in data:
                    data = None      # cache written by an older collector
        except (OSError, ValueError):
            data = None
        if data is None:
            db = self.cfg["pihole_db"]
            since = now - 86400
            # One pass over the last 24 h (three GROUP BY scans before: 0.66 s and three reads of the USB database).
            try:
                rows = self._sqlite_query(db, "SELECT client, domain, status, list_id, COUNT(*) FROM queries WHERE timestamp >= ? "
                                              "GROUP BY client, domain, status, list_id", (since,))
            except SourceError:      # a query table without list_id (older FTL): same counts, list unknown
                rows = [(c, dom, st, None, k) for c, dom, st, k in self._sqlite_query(
                    db, "SELECT client, domain, status, COUNT(*) FROM queries WHERE timestamp >= ? "
                        "GROUP BY client, domain, status", (since,))]
            adl, dlt, threat = {}, {}, set()
            try:
                for i, addr, comment in self._sqlite_query(self.cfg["pihole_gravity_db"], "SELECT id, address, comment FROM adlist"):
                    adl[int(i)] = pihole_adlist_name(addr, comment)
                    if pihole_is_threat_list(addr, comment, self.cfg["pihole_threat_lists"]):
                        threat.add(adl[int(i)])
                dlt = {int(i): to_int(t, -1) for i, t in self._sqlite_query(self.cfg["pihole_gravity_db"],
                                                                             "SELECT id, type FROM domainlist")}
            except SourceError:
                pass
            counts_d: dict[tuple, int] = {}
            tops_d: dict[tuple, int] = {}
            blocked_d: dict[tuple, int] = {}
            blocked_l: dict[tuple, int] = {}
            for c, dom, st, lid, k in rows:
                k = int(k)
                blocked = int(st or 0) in PIHOLE_BLOCKED_STATUS
                counts_d[(c, blocked)] = counts_d.get((c, blocked), 0) + k
                tops_d[(c, dom)] = tops_d.get((c, dom), 0) + k
                if blocked:
                    blocked_d[(c, dom)] = blocked_d.get((c, dom), 0) + k
                    lab = pihole_list_label(lid, adl, dlt) or PIHOLE_UNLISTED_BLOCK.get(int(st or 0), "Other blocking")
                    blocked_l[(c, dom, lab)] = blocked_l.get((c, dom, lab), 0) + k
            tops = [(c, dom, k) for (c, dom), k in tops_d.items()]
            blocked_tops = [(c, dom, k) for (c, dom), k in blocked_d.items()]
            n = int(self.cfg["pihole_top_domains"])
            def topn(rows):
                out: dict[str, list] = {}
                for c, dom, k in rows:
                    out.setdefault(str(c), []).append([str(dom)[:120], int(k)])
                return {c: sorted(v, key=lambda x: -x[1])[:n] for c, v in out.items()}
            agg: dict[str, list] = {}
            for (c, blocked), k in counts_d.items():
                agg.setdefault(str(c), [0, 0])[1 if blocked else 0] += k
            try:
                pnames = {str(ip): str(nm)[:64] for ip, nm in self._sqlite_query(
                    db, "SELECT ip, name FROM network_addresses WHERE name IS NOT NULL AND name != ''")}
            except SourceError:
                pnames = {}
            # Blocked per client, domain and list: the client's top ones plus every block by a threat feed.
            bl_out: dict[str, list] = {}
            for (c, dom, lab), k in sorted(blocked_l.items(), key=lambda x: -x[1]):
                lst = bl_out.setdefault(str(c), [])
                if lab in threat or len(lst) < n:
                    lst.append([str(dom)[:120], lab, 1 if lab in threat else 0, int(k)])
            data = {"counts": agg, "top": topn(tops), "blocked": topn(blocked_tops), "blocked_l": bl_out, "names": pnames,
                    "ts": now}
            tmp = cache + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(data, fh, separators=(",", ":"))
            os.replace(tmp, cache)
        by_ip, _ = self._name_maps()
        pnames = data.get("names", {})
        def ident(ip):
            # Same name as the rest of the dashboard: router name > Pi-hole's own name > IP.
            mac, name = by_ip.get(ip, ("", ""))
            if not name or name == mac:
                name = pnames.get(ip) or ip
            return {"client_ip": ip, "mac": mac, "name": name}
        self.g("asus_router_pihole_clients_cache_timestamp_seconds", "When the per-client Pi-hole stats were computed.", data.get("ts", now))
        for ip, (allowed, blocked) in data["counts"].items():
            self.g("asus_router_pihole_client_queries_24h", "Pi-hole queries per client in the last 24 h.", allowed, dict(ident(ip), status="allowed"))
            self.g("asus_router_pihole_client_queries_24h", "Pi-hole queries per client in the last 24 h.", blocked, dict(ident(ip), status="blocked"))
        for key, metric, helptext in (("top", "asus_router_pihole_client_domain_queries_24h", "Top domains queried per client in the last 24 h."),
                                      ("blocked", "asus_router_pihole_client_blocked_domain_queries_24h", "Top blocked domains per client in the last 24 h.")):
            for ip, lst in data[key].items():
                for dom, k in lst:
                    self.g(metric, helptext, k, dict(ident(ip), domain=dom))
        for ip, lst in data["blocked_l"].items():
            for dom, lab, thr, k in lst:
                self.g("asus_router_pihole_client_blocked_list_queries_24h", "Blocked queries per client, domain and the list "
                       "that matched, last 24 h (top ones per client plus every threat-feed block).", k,
                       dict(ident(ip), domain=dom, list=lab, threat=str(thr)))

    def collect_pihole_insights(self) -> None:
        """Last 24 h from Pi-hole's own databases: DNSSEC outcome, which list blocked, upstream reply times,
        failed lookups (NXDOMAIN) per device, the subscribed lists and Pi-hole's diagnosis messages.
        Computed every pihole_cache_seconds (~0.6 s of SQLite on the SSD) and cached in RAM in between."""
        cache = self.cfg["pihole_insights_cache_file"]
        now = int(time.time())
        data = None
        try:
            if now - os.path.getmtime(cache) < float(self.cfg["pihole_cache_seconds"]):
                with open(cache) as fh:
                    data = json.load(fh)
                if "groups" not in data:
                    data = None      # cache written by an older collector
        except (OSError, ValueError):
            data = None
        if data is None:
            db, gdb, since = self.cfg["pihole_db"], self.cfg["pihole_gravity_db"], now - 86400
            adl, dlt = {}, {}
            lists = []
            try:
                for i, addr, comment, enabled, number, status, updated in self._sqlite_query(
                        gdb, "SELECT id, address, comment, enabled, number, status, date_updated FROM adlist"):
                    nm = pihole_adlist_name(addr, comment)
                    adl[int(i)] = nm
                    lists.append({"list": nm, "enabled": to_int(enabled, 0), "domains": to_int(number, 0),
                                  "status": PIHOLE_ADLIST_STATUS.get(to_int(status, 0), "unknown"),
                                  "updated": to_int(updated, 0),
                                  "threat": 1 if pihole_is_threat_list(addr, comment, self.cfg["pihole_threat_lists"]) else 0})
                dlt = {int(i): to_int(t, -1) for i, t in self._sqlite_query(gdb, "SELECT id, type FROM domainlist")}
            except SourceError:
                pass
            dnssec, by_list = {}, {}
            for status, sec, lid, k in self._sqlite_query(
                    db, "SELECT status, dnssec, list_id, COUNT(*) FROM queries WHERE timestamp >= ? "
                        "GROUP BY status, dnssec, list_id", (since,)):
                k = int(k)
                res = PIHOLE_DNSSEC.get(to_int(sec, 0), "unknown")
                dnssec[res] = dnssec.get(res, 0) + k
                if to_int(status, 0) in PIHOLE_BLOCKED_STATUS:
                    lab = pihole_list_label(lid, adl, dlt) or PIHOLE_UNLISTED_BLOCK.get(to_int(status, 0), "Other blocking")
                    by_list[lab] = by_list.get(lab, 0) + k
            case = " ".join(f"WHEN reply_time < {ub} THEN {i}" for i, (ub, _) in enumerate(PIHOLE_REPLY_BUCKETS) if ub)
            buckets = {PIHOLE_REPLY_BUCKETS[int(b)][1]: int(k) for b, k in self._sqlite_query(
                db, f"SELECT CASE {case} ELSE {len(PIHOLE_REPLY_BUCKETS) - 1} END, COUNT(*) FROM queries "
                    "WHERE timestamp >= ? AND status = 2 AND reply_time > 0 GROUP BY 1", (since,))}
            slow = [[str(d)[:120], float(a), int(k)] for d, a, k in self._sqlite_query(
                db, "SELECT domain, AVG(reply_time), COUNT(*) FROM queries WHERE timestamp >= ? AND status = 2 "
                    "AND reply_time > 0 GROUP BY domain HAVING COUNT(*) >= 3 ORDER BY 2 DESC LIMIT 8", (since,))]
            nx = {str(c): int(k) for c, k in self._sqlite_query(
                db, "SELECT client, COUNT(*) FROM queries WHERE timestamp >= ? AND reply_type = 2 GROUP BY client",
                (since,))}
            try:
                msgs = [list(r) for r in self._sqlite_query(
                    db, "SELECT id, timestamp, type, message, CAST(blob1 AS TEXT), CAST(blob2 AS TEXT), "
                        "CAST(blob3 AS TEXT) FROM message ORDER BY id DESC LIMIT 10")]
            except SourceError:
                msgs = []
            groups = []
            try:
                cnt = lambda tbl: {int(g): int(k) for g, k in self._sqlite_query(gdb, f"SELECT group_id, COUNT(*) FROM {tbl} GROUP BY group_id")}
                ncl, nls, ndm = cnt("client_by_group"), cnt("adlist_by_group"), cnt("domainlist_by_group")
                for gid, gname, gen, gdesc in self._sqlite_query(gdb, 'SELECT id, name, enabled, description FROM "group"'):
                    groups.append({"group": str(gname)[:40], "enabled": to_int(gen, 0), "description": str(gdesc or "")[:80],
                                   "clients": ncl.get(int(gid), 0), "lists": nls.get(int(gid), 0), "domains": ndm.get(int(gid), 0)})
                members = [[str(c)[:40], str(cm or "")[:40], str(gn)[:40]] for c, cm, gn in self._sqlite_query(
                    gdb, 'SELECT c.ip, c.comment, g.name FROM client c JOIN client_by_group cg ON cg.client_id = c.id '
                         'JOIN "group" g ON g.id = cg.group_id')]
            except SourceError:
                members = []
            data = {"dnssec": dnssec, "by_list": by_list, "buckets": buckets, "slow": slow, "nx": nx,
                    "lists": lists, "msgs": msgs, "groups": groups, "members": members, "ts": now}
            tmp = cache + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(data, fh, separators=(",", ":"))
            os.replace(tmp, cache)
        by_ip, _ = self._name_maps()
        def ident(ip):
            mac, name = by_ip.get(ip, ("", ""))
            return {"client_ip": ip, "mac": mac, "name": name if name and name != mac else ip}
        for res, k in data["dnssec"].items():
            self.g("asus_router_pihole_dnssec_queries_24h", "Pi-hole queries in the last 24 h by DNSSEC outcome.", k, {"result": res})
        for lab, k in data["by_list"].items():
            self.g("asus_router_pihole_list_blocked_24h", "Queries blocked in the last 24 h, by the list that matched.", k, {"list": lab})
        for lab, k in data["buckets"].items():
            self.g("asus_router_pihole_upstream_reply_24h", "Forwarded queries in the last 24 h by upstream reply time.", k, {"le": lab})
        for dom, avg, k in data["slow"]:
            self.g("asus_router_pihole_slow_domain_reply_seconds_24h", "Slowest forwarded domains (average reply, 3+ queries, 24 h).",
                   round(avg, 4), {"domain": dom, "queries": str(k)})
        for ip, k in data["nx"].items():
            self.g("asus_router_pihole_client_nxdomain_24h", "Failed lookups (NXDOMAIN) per client in the last 24 h.", k, ident(ip))
        for l in data["lists"]:
            lab = {"list": l["list"], "status": l["status"], "enabled": "yes" if l["enabled"] else "no"}
            self.g("asus_router_pihole_adlist_domains", "Domains in a subscribed Pi-hole list.", l["domains"], lab)
            if l["updated"]:
                self.g("asus_router_pihole_adlist_updated_timestamp_seconds", "When a subscribed list was last updated.",
                       l["updated"], {"list": l["list"]})
            self.g("asus_router_pihole_list_threat", "1 when a subscribed list is a threat feed (pihole_threat_lists).",
                   l.get("threat", 0), {"list": l["list"]})
        for gr in data.get("groups", []):
            lab = {"group": gr["group"], "enabled": "yes" if gr["enabled"] else "no", "description": gr["description"]}
            self.g("asus_router_pihole_group_info", "Pi-hole group (filtering policy) and whether it is on.", 1, lab)
            for what in ("clients", "lists", "domains"):
                self.g(f"asus_router_pihole_group_{what}", f"Pi-hole {what} assigned to a group.", gr[what], {"group": gr["group"]})
        for cl, cm, gn in data.get("members", []):
            self.g("asus_router_pihole_client_group", "Client configured in Pi-hole (MAC, IP or subnet) and its group.", 1,
                   {"client": cl, "comment": cm, "group": gn})
        for mid, ts, mtype, msg, b1, b2, b3 in data["msgs"]:
            nm = ident(str(msg))["name"] if mtype == "RATE_LIMIT" else ""
            self.g("asus_router_pihole_message_timestamp_seconds", "Pi-hole diagnosis messages (newest 10).", to_int(ts, 0),
                   {"id": str(mid), "type": str(mtype), "text": pihole_message_text(mtype, msg, b1, b2, b3, nm)})

    def collect_dns_protection(self) -> None:
        """Pi-hole DNSSEC switch and the DNS failover state (both tiny files; the failover one lives in RAM)."""
        try:
            v = parse_pihole_dnssec(read_text(self.cfg["pihole_toml"]))
        except OSError:
            v = None
        if v is not None:
            self.g("asus_router_pihole_dnssec_enabled", "1 when Pi-hole validates DNSSEC (pihole.toml dns.dnssec).", v)
        try:
            st = parse_failover_state(read_text(self.cfg["dns_failover_state_file"]))
        except OSError:
            st = None
        if st is None:
            return
        self.g("asus_router_dns_failover_active", "1 while the DNS failover sends clients to the router's own DNS "
               "(Pi-hole or its upstream not answering).", 1 if st["active"] else 0)
        self.g("asus_router_dns_failover_last_check_timestamp_seconds", "When the DNS failover script last ran its check.",
               st["checked"])
        if st["active"] and st["since"]:
            self.g("asus_router_dns_failover_active_since_timestamp_seconds", "When the current DNS failover started.",
                   st["since"])

    def collect_pihole_config(self) -> None:
        """Pi-hole settings as its web UI shows them (pihole.toml, read only): blocking, query log, rate limit, cache,
        privacy, retention, NTP and DHCP switches, and how many local DNS records exist."""
        try:
            parsed = parse_pihole_settings(read_text(self.cfg["pihole_toml"]))
        except OSError as exc:
            raise SourceError(f"pihole.toml: {exc.strerror}")
        if parsed is None:
            raise SourceError("pihole.toml not parsable")
        nums, info, recs = parsed
        for key, v in sorted(nums.items()):
            self.g("asus_router_pihole_setting", "Pi-hole setting (pihole.toml; switches as 0/1).", v, {"setting": key})
        for key, v in sorted(info.items()):
            if v:
                self.g("asus_router_pihole_setting_info", "Pi-hole text setting (pihole.toml).", 1, {"setting": key, "value": v})
        for typ, k in sorted(recs.items()):
            self.g("asus_router_pihole_local_dns_records", "Local DNS records configured in Pi-hole.", k, {"type": typ})

    def collect_router_config(self) -> None:
        """Router settings for the read-only Settings pages: WiFi per SSID and per radio, DDNS, QoS, NTP, SNMP, remote
        syslog, port forwarding and management access. Non-secret nvram keys only, cached in RAM."""
        cache, now = self.cfg["router_config_cache_file"], int(time.time())
        nv = None
        try:
            if now - os.path.getmtime(cache) < float(self.cfg["router_config_cache_seconds"]):
                with open(cache) as fh:
                    nv = json.load(fh)
        except (OSError, ValueError):
            nv = None
        ifaces = self._sys_ifaces()
        bss = [i for i in ifaces if WL_BSS_RE.match(i) and self.nv.get(f"{i}_bss_enabled") == "1"]
        radios = [i for i in ifaces if WL_RADIO_RE.match(i)]
        if nv is None:
            keys = list(ROUTER_SETTINGS) + list(ROUTER_TEXT) + list(ROUTER_COUNTS) + ["vts_rulelist", "sdn_rl", "subnet_rl", "vlan_rl"]
            keys += [f"apg{i}_ssid" for i in range(1, 6)] + [f"dnsfilter_rulelist{i}" for i in range(1, 6)]
            keys += [f"{i}_{k}" for i in bss for k in list(ROUTER_BSS_SETTINGS) + list(ROUTER_BSS_TEXT)]
            keys += [f"{r}_{k}" for r in radios for k in ROUTER_RADIO_SETTINGS]
            nv = self._nvram_get(keys)
            tmp = cache + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(nv, fh, separators=(",", ":"))
            os.replace(tmp, cache)
        for i in bss:
            base = {"ifname": i, "ssid": self.nv.get(f"{i}_ssid", "")[:64]}
            for key, lab in ROUTER_BSS_SETTINGS.items():
                v = router_setting_value(key, nv.get(f"{i}_{key}", ""))
                if v is not None:
                    self.g("asus_router_wifi_bss_setting", "WiFi network (SSID) setting from the router (switches as 0/1; "
                           "pmf 0 off, 1 optional, 2 required).", v, dict(base, setting=lab))
            sec = {k.replace("_x", ""): nv.get(f"{i}_{k}", "")[:32] for k in ROUTER_BSS_TEXT}
            self.g("asus_router_wifi_bss_security_info", "WiFi network security mode (no keys).", 1, dict(base, **sec))
        for r in radios:
            for key, lab in ROUTER_RADIO_SETTINGS.items():
                v = router_setting_value(key, nv.get(f"{r}_{key}", ""))
                if v is not None:
                    self.g("asus_router_wifi_radio_setting", "WiFi radio setting from the router (roaming_assistant_dbm 0 = off).",
                           v, {"radio": r, "setting": lab})
        for key, lab in ROUTER_SETTINGS.items():
            v = router_setting_value(key, nv.get(key, ""))
            if v is not None:
                self.g("asus_router_setting", "Router setting (switches as 0/1).", v, {"setting": lab})
        self.g("asus_router_setting", "Router setting (switches as 0/1).", 1 if nv.get("log_ipaddr", "").strip() else 0,
               {"setting": "remote_syslog"})
        for key, lab in ROUTER_TEXT.items():
            v = nv.get(key, "").strip()
            if v:
                self.g("asus_router_setting_info", "Router text setting.", 1, {"setting": lab, "value": v[:80]})
        for key, lab in ROUTER_COUNTS.items():
            text = nv.get(key, "") + ("".join(nv.get(f"{key}{i}", "") for i in range(1, 6)) if key == "dnsfilter_rulelist" else "")
            self.g("asus_router_setting", "Router setting (switches as 0/1).",
                   count_nvram_list(text, ">" if key.startswith("MULTIFILTER") else "<"), {"setting": lab})
        for net in parse_sdn_networks(nv.get("sdn_rl", ""), nv.get("subnet_rl", ""), nv.get("vlan_rl", ""), nv):
            self.g("asus_router_network_info", "Custom network (Guest Network Pro / SDN): VLAN, subnet, DHCP and DNS.", 1, net)
        rules = parse_vts_rulelist(nv.get("vts_rulelist", ""))
        self.g("asus_router_port_forward_rules", "Manual port forwarding rules configured.", len(rules))
        for rl in rules:
            self.g("asus_router_port_forward_info", "Manual port forwarding rule (value 1).", 1, rl)

    def collect_pihole_rate(self) -> None:
        """Pi-hole queries per client in the last 5 minutes, every run (DNS flood alert).
        Uses FTL's timestamp index (~0.2 s); FTL writes its database once a minute, so the newest minute may be
        missing. Queries refused by the rate limit (dns.rateLimit) may not all be stored."""
        now = int(time.time())
        rows = self._sqlite_query(self.cfg["pihole_db"],
                                  "SELECT client, COUNT(*) FROM queries WHERE timestamp >= ? GROUP BY client", (now - 300,))
        by_ip, _ = self._name_maps()
        for ip, k in rows:
            ip = str(ip)
            mac, name = by_ip.get(ip, ("", ""))
            if not name or name == mac:
                name = ip
            self.g("asus_router_pihole_client_queries_5m", "Pi-hole queries per client in the last 5 minutes.", int(k),
                   {"client_ip": ip, "mac": mac, "name": name})
        # The same window by how Pi-hole answered (activity chart) and the mean upstream reply time (DoT via stubby).
        try:
            st = self._sqlite_query(self.cfg["pihole_db"],
                                    "SELECT status, COUNT(*), SUM(CASE WHEN reply_time > 0 THEN reply_time END), "
                                    "COUNT(CASE WHEN reply_time > 0 THEN 1 END) FROM queries WHERE timestamp >= ? "
                                    "GROUP BY status", (now - 300,))
        except SourceError:
            st = None           # older FTL schema: per-client counts are still valid
        if st is not None:
            cat = {"blocked": 0, "cache": 0, "forwarded": 0, "other": 0}
            fsum = fcnt = 0.0
            for status, k, rsum, rcnt in st:
                c = pihole_status_category(to_int(status, 0))
                cat[c] += int(k)
                if c == "forwarded" and rcnt:
                    fsum += float(rsum or 0)
                    fcnt += int(rcnt)
            for c, k in cat.items():
                self.g("asus_router_pihole_queries_5m", "Pi-hole queries in the last 5 minutes by how they were answered.",
                       k, {"answer": c})
            if fcnt:
                self.g("asus_router_pihole_forward_reply_seconds_5m", "Mean reply time of the queries Pi-hole forwarded "
                       "upstream in the last 5 minutes.", round(fsum / fcnt, 6))

    def _app_traffic_keepalive(self) -> None:
        """Signal dns_dpi_check like httpd's get_dns_traffic_hook does (SIGUSR1)."""
        if self.cfg["app_traffic_keepalive"] != "yes":
            return
        try:
            with open(self.cfg["app_traffic_keepalive_pidfile"]) as fh:
                pid = int(fh.read().strip() or 0)
            with open(f"/proc/{pid}/comm") as fh:
                comm = fh.read().strip()
        except (OSError, ValueError):
            log.info("app_traffic keepalive: dns_dpi_check not running")
            return
        if pid > 1 and comm == "dns_dpi_check":
            try:
                os.kill(pid, signal.SIGUSR1)
            except OSError as exc:
                log.info("app_traffic keepalive failed: %s", type(exc).__name__)
        # dnsqd only writes bw_mon_trf.json while nvram dns_dpi_bwmon_calc=1. The firmware resets it to 0 when
        # dns_dpi_check restarts (restart_wireless, reboot) and sets it again only from the web UI's traffic page,
        # so the file went stale after a Wi-Fi restart (verified 2026-12-03). Set it in RAM (no commit), as the UI does.
        try:
            rc, out = run_cmd(["nvram", "get", "dns_dpi_bwmon_calc"], float(self.cfg["command_timeout_seconds"]))
            if rc == 0 and out.strip() != "1":
                run_cmd(["nvram", "set", "dns_dpi_bwmon_calc=1"], float(self.cfg["command_timeout_seconds"]))
                log.warning("app_traffic keepalive: dns_dpi_bwmon_calc was %r, set to 1", out.strip())
        except SourceError as exc:
            log.info("app_traffic keepalive: nvram unavailable (%s)", exc)

    def collect_app_traffic(self) -> None:
        """ASUS Traffic Analyzer counters written by dnsqd (rx = to client, tx = from client)."""
        path = self.cfg["app_traffic_file"]
        self._app_traffic_keepalive()
        try:
            st = os.stat(path)
        except OSError:
            raise SourceError("file absent (Traffic Analyzer disabled?)")
        data = load_json_retry(path)
        if not isinstance(data, dict) or not isinstance(data.get("contents"), list):
            raise SourceError("unexpected format")
        ts = data.get("ts")
        self.g("asus_router_app_traffic_file_mtime_seconds", "Modification time of the dnsqd traffic file.", st.st_mtime)
        if isinstance(ts, (int, float)):
            self.g("asus_router_app_traffic_timestamp_seconds", "Timestamp written by dnsqd in the traffic file.", ts)
        if time.time() - st.st_mtime > float(self.cfg["app_traffic_max_age_seconds"]):
            raise SourceError("file stale")
        # Map every known MAC (link and MLD) to a display name and medium.
        names: dict[str, tuple[str, str]] = {}
        for mac, cl in self.clients.items():
            v = (cl.get("hostname") or mac, cl.get("medium", "unknown"))
            names[mac] = v
            if cl.get("mld_mac"):
                names.setdefault(cl["mld_mac"], v)
        agg: dict[tuple, list] = {}
        for e in data["contents"]:
            if not isinstance(e, dict):
                continue
            mac = norm_mac(e.get("mac"))
            app = str(e.get("app") or "others")[:64]
            try:
                tx, rx = int(e.get("tx", 0)), int(e.get("rx", 0))
            except (TypeError, ValueError):
                self.reg.rejected += 1
                continue
            if not mac or tx < 0 or rx < 0:
                self.reg.rejected += 1
                continue
            k = (mac, app)
            a = agg.setdefault(k, [0, 0])
            a[0] += tx
            a[1] += rx
        limit = int(self.cfg["app_traffic_max_series"])
        top = sorted(agg.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
        self.g("asus_router_app_traffic_series_dropped", "Client/app pairs not exported because app_traffic_max_series was reached.", max(0, len(top) - limit))
        for (mac, app), (tx, rx) in top[:limit]:
            name, medium = names.get(mac, (mac, "unknown"))
            lbl = {"mac": mac, "name": name, "medium": medium, "app": app}
            self.c("asus_router_app_receive_bytes_total", "Bytes received by the client per application (download), dnsqd cumulative.", rx, lbl)
            self.c("asus_router_app_transmit_bytes_total", "Bytes sent by the client per application (upload), dnsqd cumulative.", tx, lbl)

    # -- ping runs in parallel with the rest -------------------------------
    def start_ping(self) -> list:
        procs = []
        if self.cfg["ping_enabled"] != "yes":
            return procs
        count = str(int(self.cfg["ping_count"]))
        tmo = str(int(float(self.cfg["ping_timeout_seconds"])))
        gw = self.nv.get("wan0_gateway", "")
        env = dict(os.environ, PATH=SYS_PATH, LC_ALL="C")
        for pair in self.cfg["ping_targets"].split(","):
            name, _, target = pair.strip().partition("=")
            target = target.strip() or name
            if target == "gateway":
                target = gw
            if not IPV4_RE.match(target or ""):
                continue
            try:
                p = subprocess.Popen(["/bin/ping", "-q", "-c", count, "-W", tmo, target],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
            except OSError:
                continue
            procs.append((name.strip(), target, p))
        return procs

    def finish_ping(self, procs) -> None:
        if not procs:
            return
        deadline = time.monotonic() + float(self.cfg["ping_count"]) * float(self.cfg["ping_timeout_seconds"]) + 5
        any_ok = False
        for name, target, p in procs:
            try:
                out, _ = p.communicate(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
                p.communicate()
                out = b""
            r = parse_ping(out.decode("utf-8", "replace"))
            lbl = {"target": target, "name": name}
            if "loss_ratio" not in r:
                continue
            any_ok = True
            self.g("asus_router_ping_up", "1 when at least one echo reply was received.", 1 if r.get("received", 0) > 0 else 0, lbl)
            self.g("asus_router_ping_packet_loss_ratio", "ICMP packet loss (0-1).", r["loss_ratio"], lbl)
            if "rtt_avg_seconds" in r:
                self.g("asus_router_ping_rtt_seconds", "ICMP round-trip time average.", r["rtt_avg_seconds"], lbl)
                self.g("asus_router_ping_rtt_max_seconds", "ICMP round-trip time maximum.", r["rtt_max_seconds"], lbl)
        self.sources["ping"] = 1 if any_ok else 0

    # -- orchestration ----------------------------------------------------
    def run(self) -> int:
        t0 = time.monotonic()
        if not self.source("nvram", self.collect_nvram):
            return 2
        procs = self.start_ping()
        self.source("system", self.collect_system)
        self.source("wan", self.collect_wan)
        self.source("wl_radio", self.collect_radios)
        self.source("wl_bss", self.collect_bss)
        self.source("wl_sta", self.collect_stations)
        self.source("allwclientlist", self.collect_networkmap_wifi)
        self.source("clientlist", self.collect_networkmap_ip)
        self.source("networkmap_db", self.collect_networkmap_db)
        self.source("dhcp_leases", self.collect_leases)
        self.source("arp", self.collect_arp)
        self.source("arp_table", self.collect_arp_table)
        self.source("dhcp_pool", self.collect_dhcp_pool)
        self.source("system_info", self.collect_system_info)
        self.source("bridge_fdb", self.collect_fdb)
        self.source("custom_clientlist", self.collect_custom_names)
        self.source("clients", self.build_clients)
        self.source("clients_emit", self.emit_clients)
        if self.cfg["client_registry_enabled"] == "yes":
            self.source("client_registry", self.collect_client_registry)
        self.source("interfaces", self.collect_interfaces)
        self.source("ports", self.collect_ports)
        self.source("conntrack", self.collect_conntrack)
        if self.cfg["firewall_enabled"] == "yes" and os.path.exists(self.cfg["iptables_binary"]):
            self.source("firewall", self.collect_firewall)
        if self.cfg["extra_enabled"] == "yes":
            self.source("extra", self.collect_extra)
        if self.cfg["http_probe_urls"].strip() and os.path.exists(self.cfg["curl_binary"]):
            self.source("http_probe", self.collect_http_probe)
        if self.cfg["rstats_enabled"] == "yes":
            self.source("rstats", self.collect_rstats)
        if self.cfg["app_traffic_enabled"] == "yes":
            self.source("app_traffic", self.collect_app_traffic)
        if self.cfg["app_history_enabled"] == "yes":
            self.source("app_history", self.collect_app_history)
        if self.cfg["service_traffic_enabled"] == "yes":
            self.source("service_traffic", self.collect_service_traffic)
        if self.cfg["pihole_clients_enabled"] == "yes":
            self.source("pihole_clients", self.collect_pihole_clients)
            self.source("pihole_rate", self.collect_pihole_rate)
        if self.cfg["pihole_insights_enabled"] == "yes":
            self.source("pihole_insights", self.collect_pihole_insights)
        if self.cfg["dns_protection_enabled"] == "yes":
            self.source("dns_protection", self.collect_dns_protection)
        if self.cfg["pihole_config_enabled"] == "yes":
            self.source("pihole_config", self.collect_pihole_config)
        if self.cfg["router_config_enabled"] == "yes":
            self.source("router_config", self.collect_router_config)
        if self.cfg["speedtest_enabled"] == "yes":
            self.source("speedtest", self.collect_speedtest)
        if self.cfg["syslog_events_enabled"] == "yes":
            self.source("syslog_events", self.collect_syslog_events)
        if self.cfg["upnp_enabled"] == "yes":
            self.source("upnp", self.collect_upnp)
        if self.cfg["processes_enabled"] == "yes":
            self.source("processes", self.collect_processes)
        if self.cfg["usb_disk_enabled"] == "yes":
            self.source("usb_disk", self.collect_usb_disk)
        if self.cfg["usb_smart_enabled"] == "yes" and os.path.exists(self.cfg["usb_smart_binary"]):
            self.source("usb_smart", self.collect_usb_smart)
        if self.cfg["aiprotection_enabled"] == "yes" and os.path.exists(self.cfg["aiprotection_binary"]):
            self.source("aiprotection", self.collect_aiprotection)
        self.finish_ping(procs)

        for name, ok in sorted(self.sources.items()):
            self.g("asus_router_collector_source_up", "1 when the data source was read successfully.", ok, {"source": name})
        for name, (wall, cpu) in sorted(self.timings.items()):
            self.g("asus_router_collector_source_duration_seconds", "Wall time spent reading the data source.", round(wall, 4),
                   {"source": name})
            self.g("asus_router_collector_source_cpu_seconds", "CPU time spent reading the data source, including the "
                   "commands it ran.", round(cpu, 4), {"source": name})
        failed = [n for n, ok in self.sources.items() if not ok]
        self.g("asus_router_collector_scrape_duration_seconds", "Collector run duration.", time.monotonic() - t0)
        self.g("asus_router_collector_last_success_timestamp_seconds", "Unix time of the last run that wrote metrics.", time.time())
        self.g("asus_router_collector_rejected_samples", "Samples dropped for NaN/Inf/non-numeric values.", self.reg.rejected)
        if failed:
            log.warning("sources failed: %s", ",".join(sorted(failed)))
        return 1 if failed else 0


# --------------------------------------------------------------------------
# Output, config, main
# --------------------------------------------------------------------------

def link_into(link: str, target: str) -> None:
    """Make link a symlink to target (atomically replacing a regular file or another link); no-op when it already is."""
    try:
        if os.readlink(link) == target:
            return
    except OSError:
        pass
    tmp = f"{link}.{os.getpid()}.lnk"
    try:
        os.symlink(target, tmp)
        os.replace(tmp, link)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def write_atomic(path: str, content: str) -> None:
    d = os.path.dirname(path) or "."
    tmp = os.path.join(d, f".{os.path.basename(path)}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load_config(path: str | None) -> dict:
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        cp = configparser.ConfigParser()
        cp.read(path)
        if cp.has_section("main"):
            for k, v in cp.items("main"):
                if k in cfg:
                    cfg[k] = v.strip()
    for k in ("recent_threshold_seconds", "ping_count", "max_clients", "conntrack_max_lines"):
        if to_int(cfg[k]) is None or int(cfg[k]) < 0:
            raise ValueError(f"invalid integer for {k}")
    for k in ("ping_timeout_seconds", "command_timeout_seconds"):
        float(cfg[k])
    return cfg


def setup_logging(cfg: dict, verbose: bool, stderr_only: bool) -> None:
    log.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    if verbose or stderr_only or sys.stderr.isatty():
        h = logging.StreamHandler(sys.stderr)
        h.setLevel(logging.DEBUG if verbose else logging.WARNING)
        h.setFormatter(fmt)
        log.addHandler(h)
    if not stderr_only and cfg.get("log_file"):
        try:
            os.makedirs(os.path.dirname(cfg["log_file"]), exist_ok=True)
            fh = logging.handlers.RotatingFileHandler(cfg["log_file"], maxBytes=256 * 1024, backupCount=1)
            fh.setLevel(getattr(logging, cfg["log_level"].upper(), logging.WARNING))
            fh.setFormatter(fmt)
            log.addHandler(fh)
        except OSError:
            pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ASUS RT-BE92U textfile collector")
    ap.add_argument("--config", default="/opt/etc/asus_exporter.conf")
    ap.add_argument("--stdout", action="store_true", help="print metrics instead of writing the .prom file")
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except (ValueError, configparser.Error) as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 64
    setup_logging(cfg, args.verbose, args.stdout)

    lock_fh = None
    if not args.stdout:
        try:
            os.makedirs(os.path.dirname(cfg["lock_file"]), exist_ok=True)
            lock_fh = open(cfg["lock_file"], "w")
            fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.warning("another instance is running")
            return 3
        except OSError as exc:
            log.warning("lock unavailable: %s", type(exc).__name__)

    col = Collector(cfg)
    try:
        rc = col.run()
    except Exception:
        log.exception("fatal collector error")
        return 2
    if rc == 2 or col.reg.sample_count() < 5:
        log.error("no usable data; previous metrics file left untouched")
        return 2

    content = col.reg.render()
    if args.stdout:
        sys.stdout.write(content)
    else:
        out = os.path.join(cfg["output_dir"], cfg["output_file"])
        try:
            os.makedirs(cfg["output_dir"], exist_ok=True)
            ram = cfg.get("output_ram_dir", "")
            if ram:
                real = os.path.join(ram, cfg["output_file"])
                os.makedirs(ram, exist_ok=True)
                write_atomic(real, content)
                link_into(out, real)
            else:
                write_atomic(out, content)
        except OSError as exc:
            log.error("cannot write metrics: %s", type(exc).__name__)
            return 2
    if args.verbose:
        ok = sum(col.sources.values())
        print(f"sources ok {ok}/{len(col.sources)}, samples {col.reg.sample_count()}, rejected {col.reg.rejected}, rc={rc}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
