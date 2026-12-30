#!/usr/bin/env python3
"""Generates grafana/asus-home-summary.json: one-screen "health at a glance" view of the home network.

  tools/build_summary.py [out.json]

Same visual language as the Overview cards (grafana/ui/common.js + grafana/ui/summary.js), top to bottom:
  1. Hero: overall status, a live Internet -> router -> devices path (speed, latency, CPU, temperature) and the
     eight services (green = fine, amber = look at it, red = broken).
  2. Key indicators: availability (30-day bar), latency, data today, month projection, devices, DNS.
  3. Internet Activity (the Overview chart) + devices online now (band, Wi-Fi generation, signal, rate).
  4. Wi-Fi radios, last speed test (bufferbloat grade), top apps.  5. Latency chart + DNS & privacy.
  6. Needs attention (outages, new devices, failed logins, reboots, updates) + router health and maintenance.

Native charts are cloned from tools/build_dashboard.py (same queries), so both dashboards always agree. The Overview (and the layout the user saved there) is
not touched: this is a separate dashboard with its own uid. Links lead to the detail dashboards.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_dashboard as bd  # noqa: E402
import jsbundle  # noqa: E402
from build_dashboard import tgt  # noqa: E402

UID = "asus-home-summary"
# The old "Pi-hole" dashboard (uid pihole) was deleted on Dec 12; Pi-hole links go to the Pi-hole Intelligence section.
OVERVIEW, ROUTER, PIHOLE = "asus-rt-be92u-overview", "bfxw5oh660z5sf", "asus-net-pihole"
_ids = [0]


def nid():
    _ids[0] += 1
    return _ids[0]


def overview_panels():
    """(row title, panel title) and (row title, panel title, type) -> panel, from a fresh build of the Overview."""
    bd._id[0] = 0
    dash = bd.build()
    out = {}
    for p in dash["panels"]:
        if p["type"] == "row":
            for q in p.get("panels", []):
                out[(p["title"], q.get("title", ""))] = q
                out[(p["title"], q.get("title", ""), q["type"])] = q
        else:
            out[("", p.get("title", ""))] = p
    return out


OV = overview_panels()


def clone(row, title, x, y, w, h, new_title=None, desc=None, link=None, ptype=None):
    p = copy.deepcopy(OV[(row, title, ptype) if ptype else (row, title)])
    for k in ("_row", "_later"):
        p.pop(k, None)
    p["id"], p["gridPos"] = nid(), {"x": x, "y": y, "w": w, "h": h}
    if new_title is not None:
        p["title"] = new_title
    if desc is not None:
        p["description"] = desc
    if link:
        p["links"] = [link]
    return p


def own(p, link=None):
    """A panel built here: give it an id from this dashboard's sequence."""
    p["id"] = nid()
    if link:
        p["links"] = [link]
    return p


def go(title, uid, anchor=""):
    return {"title": title, "url": f"/d/{uid}?${{__url_time_range}}{anchor}", "targetBlank": False}


def card(name, x, y, w, h, targets, cfg, **extra):
    """console-style card (grafana/ui/summary.js), same renderer and look as the Overview cards."""
    p = bd.bt("summary", x, y, w, h, targets, pre="const CFG = " + json.dumps(cfg) + ";\n", **extra)
    p["id"] = nid()
    return slim(p, cfg["card"])


SECTIONS_JS = open(os.path.join(HERE, "..", "grafana", "ui", "sections.js")).read()


def xcard(x, y, w, h, targets, cfg, **extra):
    """A card drawn by grafana/ui/sections.js, placed on the summary."""
    p = bd.bt("summary", x, y, w, h, targets, pre="const CFG = " + json.dumps(cfg) + ";\n" + SECTIONS_JS + "\n", **extra)
    p["id"] = nid()
    return slim(p, cfg["card"])


def slim(p, card):
    """Keep only the code this card runs (tools/jsbundle.py): 75-115 KB of shared renderer -> about 20 KB."""
    p["options"]["afterRender"] = jsbundle.bundle(p["options"]["afterRender"], card)
    return p


T = lambda expr, ref, table=False: tgt(expr, ref=ref, fmt="table" if table else "time_series", instant=True)
R = lambda expr, ref: tgt(expr, ref=ref)          # range query (sparklines)
OUTAGE_START = "asus_router_wan_outage_start_timestamp_seconds"


def build():
    P = []
    y = 0

    # ---- Hero: overall status, live Internet -> router -> devices path, the eight services
    P.append(card("summary", 0, y, 24, 6, [
        T("asus_router_info", "A", True),
        T("max(asus_router_uptime_seconds)", "B"),
        T("min(asus_router_wan_connected)", "C"),
        T('max(asus_router_ping_up{name!="gateway"})', "D"),
        T('avg(asus_router_ping_rtt_seconds{name!="gateway"})', "E"),
        T("max(pihole_blocking_enabled)", "F"),
        T("max(pihole_exporter_scrape_success)", "G"),
        T("sum(asus_router_wifi_radio_up)", "I"),
        T("count(asus_router_wifi_radio_up)", "J"),
        T("max(asus_router_aiprotection_engine_running)", "L"),
        T('min(asus_router_aiprotection_feature_enabled{feature=~"malicious_sites|ips"})', "M"),
        T("max(asus_router_aiprotection_feature_enabled)", "M2"),
        T("clamp_max((1 - max(asus_router_usb_smart_passed)) + max(asus_router_usb_disk_critical_warning) "
          "+ max(asus_router_usb_disk_media_errors_total), 1)", "N"),
        T("min(asus_router_backup_last_status)", "P"),
        T('time() - max(asus_router_backup_last_success_timestamp_seconds{kind="daily"})', "Q"),
        T("(count(asus_router_collector_source_up == 0) or vector(0)) + (count(up == 0) or vector(0)) "
          "+ (time() - max(asus_router_collector_last_success_timestamp_seconds) > bool 300)", "R"),
        T('rate(node_network_receive_bytes_total{device="eth0"}[3m]) * 8', "S1"),
        T('rate(node_network_transmit_bytes_total{device="eth0"}[3m]) * 8', "S2"),
        T('1 - avg(rate(node_cpu_seconds_total{mode="idle"}[3m]))', "T1"),
        T("max(node_thermal_zone_temp)", "T2"),
        T("sum(asus_router_clients)", "W"),
        T('sum(asus_router_clients{network!="br0"}) or vector(0)', "W2"),
        T("max(asus_router_clients_new_24h)", "W4"),
        T("asus_router_speedtest_info", "X", True),
        # Physical ports, from the firmware's own port diagnostics: link, negotiated speed, port capacity.
        T("max by (port, label, role) (asus_router_port_link_speed_mbps)", "PS", True),
        T("max by (port, label, role) (asus_router_port_max_speed_mbps)", "PM", True),
        ],
        {"card": "hero"}))
    y += 6

    # ---- Key indicators
    avail = OV[("WAN Monitoring · eth0", "Internet Availability · 30 d")]["targets"][0]["expr"]
    P.append(card("summary", 0, y, 4, 5, [
        T(avail, "A"), T("asus_router_wan_outage_seconds", "D", True), T(OUTAGE_START, "S", True)],
        {"card": "kpi", "id": "avail", "label": "Availability · 30 d"}))
    P.append(card("summary", 4, y, 4, 5, [
        T('avg(asus_router_ping_rtt_seconds{name!="gateway"})', "A"),
        T('avg(asus_router_ping_rtt_seconds{name="gateway"})', "B"),
        T('max(asus_router_ping_packet_loss_ratio{name!="gateway"})', "C"),
        R('avg(asus_router_ping_rtt_seconds{name!="gateway"})', "S")],
        {"card": "kpi", "id": "latency", "label": "Internet latency"}, maxDataPoints=120))
    P.append(card("summary", 8, y, 4, 5, [
        T('increase(node_network_receive_bytes_total{device="eth0"}[$__range])', "A"),
        T('increase(node_network_transmit_bytes_total{device="eth0"}[$__range])', "B"),
        R('rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8', "S")],
        {"card": "kpi", "id": "today", "label": "Data used today"},
        timeFrom="now/d", hideTimeOverride=True, maxDataPoints=120))
    P.append(card("summary", 12, y, 4, 5, [
        T('sum(asus_router_wan_month_bytes{period="current"}) / max(asus_router_wan_month_elapsed_ratio > 0.02)', "A"),
        T('sum(asus_router_wan_month_bytes{period="current"})', "B"),
        T('sum(asus_router_wan_month_bytes{period="previous"})', "C"),
        T("max(asus_router_wan_month_elapsed_ratio)", "E")],
        {"card": "kpi", "id": "month", "label": "Projected this month"}))
    P.append(card("summary", 16, y, 4, 5, [
        T("sum(asus_router_clients)", "A"),
        T('sum(asus_router_clients{network!="br0"}) or vector(0)', "B"),
        T("max(asus_router_clients_new_24h)", "C"),
        R("sum(asus_router_clients)", "S")],
        {"card": "kpi", "id": "devices", "label": "Devices online"}, maxDataPoints=120))
    P.append(card("summary", 20, y, 4, 5, [
        T("max(pihole_dns_queries_total)", "A"),
        T("max(pihole_ads_percentage)", "B"),
        T("max(pihole_ads_blocked_total)", "C"),
        R("max(pihole_query_frequency)", "S")],
        {"card": "kpi", "id": "dns", "label": "DNS · last 24 h"}, maxDataPoints=120))
    y += 5

    # ---- Activity: Internet traffic (the section pages' chart engine) and who is online now
    import build_sections as sec   # here, not at the top: build_sections imports this module
    sec._UID[0] = UID
    def sp(p, link):
        p["id"] = nid()
        p["links"] = [link]
        return p
    rx, tx = 'node_network_receive_bytes_total{device="eth0"}', 'node_network_transmit_bytes_total{device="eth0"}'
    # User save v29 (2026-12-14): Wi-Fi and the speed test sit beside "Online now"; Internet activity one row lower,
    # beside Top apps. Panels keep their creation order (ids); only the rows are swapped.
    P.append(sp(sec.chart(0, y + 9, 16, 9, "Internet activity", [
        ("Throughput", "bps", "area", [(f"rate({rx}{sec.RI}) * 8", "Download", {"c": sec.DN}),
                                       (f"rate({tx}{sec.RI}) * 8", "Upload", {"c": sec.UP})], sec.CLIP),
        ("Devices ↓", "bps", "line", [(f'topk(5, {sec.ov("Bandwidth by Client & Application", "Download by Client")})', "{name}")], sec.CLIP),
        ("Devices ↑", "bps", "line", [(f'topk(5, {sec.ov("Bandwidth by Client & Application", "Upload by Client")})', "{name}")], sec.CLIP),
    ], meta="WAN port · eth0", hero=[
        ("Now", {"WN": f"sum(rate({rx}[3m])) * 8", "WU": f"sum(rate({tx}[3m])) * 8"}, dict(f="bps", c=sec.DN, d="↓ now · ↑ {WU:bps}")),
        ("Peak · 24 h", {"PK": f"max_over_time((sum(rate({rx}[3m])) * 8)[24h:1m])",
                         "PKU": f"max_over_time((sum(rate({tx}[3m])) * 8)[24h:1m])"}, dict(f="bps", d="↓ peak · ↑ {PKU:bps}"))]),
        go("Internet detail", "asus-net-traffic")))
    P.append(card("summary", 16, y, 8, 9, [
        T("max by (mac, name, medium, network, band) (asus_router_client_info)", "A", True),
        T("max by (mac) (asus_router_wifi_client_rssi_dbm)", "B", True),
        T("sum by (mac) (rate(asus_router_app_receive_bytes_total[5m]) + rate(asus_router_app_transmit_bytes_total[5m])) * 8", "C", True),
        T("max by (mac, wifi_generation) (asus_router_wifi_client_info)", "G", True),
        T("max by (name, kind) (asus_router_client_device_info)", "K", True)],
        {"card": "online", "max": 5}, links=[go("Clients", OVERVIEW)]))
    y += 9

    # ---- Wi-Fi, speed test, applications
    P.append(card("summary", 0, y - 9, 8, 9, [
        T("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", "A", True),
        T('max by (radio) (asus_router_wifi_channel_utilization_ratio{type="busy"})', "B", True),
        T("max by (radio) (asus_router_wifi_radio_temperature_celsius)", "C", True),
        T("sum by (radio) (asus_router_wifi_bss_associated_clients)", "D", True),
        T('min by (band) (asus_router_wifi_client_rssi_dbm * on(mac) group_left(band) max by (mac, band) (asus_router_client_info{band!=""}))', "E", True),
        T('sum by (radio) (label_replace(rate(node_network_transmit_bytes_total{device=~"wl[0-9].*"}[3m]), "radio", "$1", "device", "(wl[0-9]).*")) * 8', "F", True)],
        {"card": "wifi"}, links=[go("Wi-Fi detail", OVERVIEW)]))
    P.append(card("summary", 8, y - 9, 8, 9, [
        T("max(asus_router_speedtest_download_bps)", "A"),
        T("max(asus_router_speedtest_upload_bps)", "B"),
        T("max(asus_router_speedtest_latency_seconds)", "C"),
        T("max(asus_router_speedtest_timestamp_seconds)", "E"),
        T("asus_router_speedtest_info", "F", True),
        T("max by (direction) (asus_router_speedtest_loaded_latency_seconds)", "G", True),
        T("asus_router_speedtest_bufferbloat_seconds", "H", True),
        R("max(asus_router_speedtest_download_bps)", "S")],
        {"card": "speed"}, timeFrom="30d", hideTimeOverride=True, maxDataPoints=90, links=[go("Speed tests", OVERVIEW)]))
    P.append(card("summary", 16, y, 8, 9, [
        T('topk(6, sum by (app) (asus_router_app_history_bytes{window="24h"}))', "A", True)],
        {"card": "apps", "max": 6}, links=[go("Applications", OVERVIEW)]))
    y += 9  # 9 rows: user resize in Grafana (summary version 9)

    # ---- Internet quality and DNS
    # 9 rows high: the user enlarged this chart in Grafana (summary version 4, Dec 12 23:11).
    # Same views as the Traffic page's "Internet quality" (slow line at 60 ms, rare peaks clipped).
    P.append(sp(sec.chart(0, y, 12, 9, "Internet quality", [
        ("Latency", "s", "line", [("max by (name) (asus_router_ping_rtt_seconds)", "{name}")],
         {"ref": [{"v": 0.06, "n": "Slow above"}], "clip": 0.98, "cmap": sec.PING_COLORS}),
        ("Packet loss", "pct", "line", [("max by (name) (asus_router_ping_packet_loss_ratio)", "{name}")],
         {"smax": 0.02, "ref": [{"v": 0.01, "n": "Noticeable above"}], "cmap": sec.PING_COLORS}),
    ], meta="ping every minute · gateway = ISP router"), go("WAN detail", "asus-net-traffic")))
    P.append(card("summary", 12, y, 12, 9, [
        T("max(pihole_dns_queries_total)", "A"),
        T("max(pihole_ads_blocked_total)", "B"),
        T("max(pihole_queries_cached)", "C"),
        T("max(pihole_queries_forwarded)", "D"),
        # Most blocked domains from the per-device lists (the router's own lookups left out, as on the Pi-hole page)
        T("topk(5, sum by (domain) (asus_router_pihole_client_blocked_domain_queries_24h))", "E", True),
        T('topk(3, sum by (name) (asus_router_pihole_client_queries_24h{status="blocked"}))', "F", True)],
        {"card": "dns"}, links=[go("Pi-hole", PIHOLE)]))
    sec.no_router(P[-1:])   # the router is not a device: left out of "Most blocked devices", as on the Pi-hole page
    y += 9

    # ---- What to look at, and the router itself
    P.append(card("summary", 0, y, 12, 9, [
        T("asus_router_wan_outage_seconds and on(start, end, reason) "
          f"({OUTAGE_START} > time() - 7 * 86400)", "A", True),
        T(OUTAGE_START, "S", True),
        T("max by (mac, name, ip, reasons, private_mac) (asus_router_client_attention)", "B", True),
        T('sum by (service, source) (increase(asus_router_logins_total{result="failed"}[24h])) > 0.5', "C", True),
        T("sum(increase(asus_router_boots_total[7d]))", "D"),
        T("asus_router_firmware_update_available", "E", True),
        T("max(asus_router_entware_upgradable_packages)", "F"),
        T("max(pihole_messages_total)", "G"),
        T("max(pihole_blocking_enabled)", "H"),
        T("asus_router_collector_source_up == 0", "I", True)],
        {"card": "attention"}))
    P.append(card("summary", 12, y, 12, 9, [
        T('1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))', "A"),
        T("1 - max(node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)", "B"),
        T("max(node_thermal_zone_temp)", "C"),
        T("max(asus_router_wifi_radio_temperature_celsius)", "D"),
        T("max(asus_router_usb_disk_temperature_celsius)", "E"),
        T('1 - max(node_filesystem_avail_bytes{mountpoint="/tmp/mnt/asus"} / node_filesystem_size_bytes{mountpoint="/tmp/mnt/asus"})', "F"),
        T("max(asus_router_conntrack_entries / asus_router_conntrack_limit)", "G"),
        T('time() - max(asus_router_backup_last_success_timestamp_seconds{kind="daily"})', "H"),
        T("time() - max(asus_router_pihole_gravity_updated_timestamp_seconds)", "I"),
        T("time() - min(prometheus_tsdb_lowest_timestamp_seconds)", "J"),
        T("prometheus_tsdb_storage_blocks_bytes + prometheus_tsdb_wal_storage_size_bytes", "L"),
        T("asus_router_firmware_update_available", "E2", True)],
        {"card": "router"}))
    y += 9

    # ---- What happened lately, and whether every service runs (cards of grafana/ui/sections.js)
    P.append(xcard(0, y, 12, 10, [
        T("max(node_boot_time_seconds)", "BT"),
        T("asus_router_wan_outage_seconds", "D", True), T(OUTAGE_START, "S", True),
        T("max by (mac, name, ip, vendor) (asus_router_client_new_info)", "NW", True),
        T("max by (mac) (asus_router_client_first_seen_timestamp_seconds)", "J", True),
        T("max(asus_router_usb_fs_last_error_timestamp_seconds)", "FE"),
        T("max(asus_router_arp_last_change_timestamp_seconds)", "AC"),
        T("max(asus_router_pihole_gravity_updated_timestamp_seconds)", "GV"),
        T("max(asus_router_speedtest_timestamp_seconds)", "SP"),
        T('max(asus_router_backup_last_success_timestamp_seconds{kind="daily"})', "BK"),
        T('sum(increase(asus_router_wifi_events_total{event="disconnect"}[24h]))', "WD", True),
        T("max by (device) (label_replace(changes(asus_router_port_up[24h]), \"device\", \"$1\", \"label\", \"(.*)\"))", "LK", True),
        T('sum(increase(asus_router_logins_total{result="failed"}[24h]))', "LG", True),
        T("asus_router_collector_source_up == 0", "SF", True)],
        {"card": "recent"}))
    P.append(xcard(12, y, 12, 10, [T("max by (service) (asus_router_service_up)", "A", True),
                                    T("max by (job) (up)", "B", True)], {"card": "services"}))
    y += 10

    # "What changed" strip under the hero (added last so the ids of the user's cards stay): everything below the
    # hero moves down 3 rows.
    for p in P:
        if p["gridPos"]["y"] >= 6:
            p["gridPos"]["y"] += 3
    # Outages, new devices, reboots and failing sources are already in "Needs attention": not repeated here.
    P.append(sec.changes(0, 6, 24, 3, ["failover", "failover_24h", "flood", "loss", "latency", "mem_low", "weak",
                                       "unsafe", "ssd_writes", "wan_spike", "dev_spike"]))

    # Tab bar shared with the section dashboards (tools/build_sections.py) on top; everything else 2 rows down.
    for p in P:
        p["gridPos"]["y"] += 2
    tabbar = bd.bt("summary", 0, 0, 24, 2, [T("vector(1)", "A")],
                   pre="const CFG = " + json.dumps({"card": "tabs", "uid": UID}) + ";\n" + SECTIONS_JS + "\n")
    tabbar["id"] = nid()
    P.insert(0, slim(tabbar, "tabs"))

    links = [{"title": t, "type": "link", "icon": "dashboard", "tooltip": tip, "url": f"/d/{u}",
              "keepTime": True, "includeVars": False, "targetBlank": False, "asDropdown": False, "tags": []}
             for t, u, tip in (("Network Overview", OVERVIEW, "Detail of clients, Wi-Fi, traffic and history"),
                               ("Router ASUS", ROUTER, "Router hardware, interfaces and SSD"),
                               ("Pi-hole", PIHOLE, "DNS filtering detail"))]
    links.append({"title": "TV mode", "type": "link", "icon": "dashboard", "tooltip": "Full screen, no menus "
                  "(Esc to leave)", "url": f"/d/{UID}?kiosk", "keepTime": True, "includeVars": False,
                  "targetBlank": False, "asDropdown": False, "tags": []})
    return {
        "uid": UID,
        "title": "ASUS Network Command Center · Home Network",
        "description": "Health of the home network at a glance: status, key indicators and what needs attention. "
                       "Detail lives in the linked dashboards.",
        "tags": ["asus", "summary"],
        "timezone": "browser", "editable": True, "graphTooltip": 1, "liveNow": False,
        "refresh": "1m", "schemaVersion": 39, "version": 1, "fiscalYearStartMonth": 0,
        "time": {"from": "now-24h", "to": "now"},
        "timepicker": {"refresh_intervals": ["1m", "5m", "15m", "1h"]},
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                                  "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
                                  "name": "Annotations & Alerts", "type": "dashboard"}] + bd.EVENT_MARKS},
        "links": links,
        "templating": {"list": [
            {"name": "ds", "label": "Data source", "type": "datasource", "query": "prometheus",
             "current": {"selected": True, "text": "ASUS Prometheus", "value": "asus-prometheus"},
             "hide": 2, "includeAll": False, "multi": False, "options": [], "refresh": 1, "regex": ""}]},
        "panels": P,
    }


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "grafana", "asus-home-summary.json")
    dash = build()
    with open(out, "w") as fh:
        json.dump(dash, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {os.path.normpath(out)} ({len(dash['panels'])} panels)")


if __name__ == "__main__":
    main()
