#!/usr/bin/env python3
"""Generates the six section dashboards of the "ASUS Network Command Center" (the seventh, Home Network, is the
summary built by tools/build_summary.py):

  tools/build_sections.py [out_dir]      (default: grafana/)

  asus-net-topology.json   Network Topology       map Internet -> ISP -> router -> networks -> bands -> devices; SSIDs,
                                                  ports; every device with traffic, apps, DNS; new devices; presence
  asus-net-wireless.json   Wireless Analytics     radios and airtime, signal ladder, link quality, events, RF charts
  asus-net-traffic.json    Network Traffic        WAN availability, latency, outages, speed tests, throughput, traffic
                                                  by segment, top talkers and applications
  asus-net-pihole.json     Pi-hole Intelligence   DNS filtering: indicators, devices, domains, query and reply types
  asus-net-router.json     Router Performance     CPU, memory, temperatures, load, connections, processes, collector
  asus-net-storage.json    Storage Health         SSD SMART, wear and temperature, space, I/O, Prometheus, backups
  asus-net-device.json     Devices                one device ($client): who it is, traffic, apps, Wi-Fi diagnosis, DNS,
                                                  services and presence; every device name on the other pages opens it

Same card renderer as the summary (grafana/ui/common.js + summary.js, plus grafana/ui/sections.js). No native Grafana
panels: charts, top lists, donuts, tables and timelines are drawn by sections.js in the UniFi / Aruba card style, with
switchable views per card; device-name joins reuse the Overview's expressions (tools/build_dashboard.py). A tab bar at the top of the
seven dashboards moves between them keeping the time range. The user's Overview is not touched.
"""
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_dashboard as bd  # noqa: E402
import build_summary as bs  # noqa: E402
from build_summary import T, R, OUTAGE_START  # noqa: E402

SECTIONS_JS = open(os.path.join(HERE, "..", "grafana", "ui", "sections.js")).read()
BRAND = "ASUS Network Command Center"
DASHES = {
    "asus-net-topology": ("Network Topology", "Live map of the network (Internet, ISP gateway, router, networks, Wi-Fi "
                          "bands, devices), SSIDs and ports, and every device with its traffic, apps and DNS.", "topology"),
    "asus-net-wireless": ("Wireless Analytics", "Radios and how their airtime is used, signal and link quality per "
                          "device, connection events, channel load, interference and noise.", "wireless"),
    "asus-net-traffic": ("Network Traffic", "Internet availability, latency, outages and speed tests; WAN throughput, "
                         "traffic by segment, the biggest users and applications.", "traffic"),
    "asus-net-pihole": ("Pi-hole Intelligence", "DNS filtering with Pi-hole: queries, blocking, cache, devices, top "
                        "domains, query and reply types, upstream response time.", "pihole"),
    "asus-net-router": ("Router Performance", "RT-BE92U hardware: CPU, memory, temperatures, load, connection table, "
                        "processes and the monitoring collector.", "router"),
    "asus-net-storage": ("Storage Health", "The USB SSD: SMART health, wear, temperature, space and I/O; Prometheus "
                         "data, the Pi-hole database and backups.", "storage"),
    "asus-net-device": ("Devices", "One device at a time: connection, traffic and applications, Wi-Fi diagnosis, DNS "
                        "and blocking, services and presence. Pick it in the Device menu or click a name anywhere.", "device"),
}
# Pages that use the $client variable (the device page only); the others must not depend on any variable.
CLIENT_PAGES = {"asus-net-device"}
KINDS = T("max by (name, kind) (asus_router_client_device_info)", "K", True)
CLIENTS = T("max by (mac, name, ip, medium, network, band) (asus_router_client_info)", "A", True)
RSSI = T("max by (mac) (asus_router_wifi_client_rssi_dbm)", "B", True)
RATE = T("sum by (mac) (rate(asus_router_app_receive_bytes_total[5m]) + rate(asus_router_app_transmit_bytes_total[5m])) * 8", "C", True)
CHECK_NO_VARS = ("$client", "$iface")


def scard(x, y, w, h, targets, cfg, **extra):
    """A card drawn by grafana/ui/sections.js (through the summary dispatcher)."""
    p = bd.bt("summary", x, y, w, h, targets, pre="const CFG = " + json.dumps(cfg) + ";\n" + SECTIONS_JS + "\n", **extra)
    p["id"] = bs.nid()
    return bs.slim(p, cfg["card"])


def tabs(uid):
    """Tab bar shared by the five dashboards (2 grid rows, full width)."""
    return scard(0, 0, 24, 2, [T("vector(1)", "A")], {"card": "tabs", "uid": uid})


def kpis(x, y, w, h, items):
    """Strip of indicator tiles (sections.js xKpis). items: (label, {ref: expr}, options); the first ref is the
    value, the others feed the detail line ({REF:format} tokens)."""
    targets, cfg = {}, []
    for label, exprs, opt in items:
        for ref, expr in exprs.items():
            assert targets.get(ref, expr) == expr, f"ref {ref} used for two queries"
            targets[ref] = expr
        cfg.append(dict(k=label, ref=next(iter(exprs)), **opt))
    return scard(x, y, w, h, [T(e, r) for r, e in targets.items()], {"card": "kpis", "items": cfg})


def health(x, y, w, h, title, icon, ok, main, checks, okd="", warn=None, bad=None, extra=None):
    """Health header (sections.js xHealth): verdict + key numbers + compact checks. main/checks: kpis() items.
    extra: {ref: expr} for refs used only in the okd sentence."""
    targets = dict(extra or {})
    spark, items = {}, []
    for i, (label, exprs, opt) in enumerate(main):
        opt = dict(opt)
        if "sp" in opt:             # trend line under the number: a range query over the dashboard period
            ref = f"SP{i}"
            spark[ref] = opt.pop("sp")
            opt["spr"] = ref
        items.append((label, exprs, opt))
    cfg = {"card": "health", "title": title, "icon": icon, "ok": ok, "okd": okd,
           "main": _refs(items, targets), "checks": _refs(checks, targets)}
    if warn:
        cfg["warn"] = warn
    if bad:
        cfg["bad"] = bad
    return scard(x, y, w, h, [T(e, r) for r, e in targets.items()] + [R(e, r) for r, e in spark.items()], cfg)


def _card_name(p):
    m = re.search(r"const CFG = (\{.*?\});\n", p.get("options", {}).get("afterRender", ""))
    if not m:
        return p.get("title", "")
    c = json.loads(m.group(1))
    return c.get("title") or c.get("card", "")


def relayout(P, sizes):
    """Resize panels by card title (sizes: title -> dict of x, w, h) and stack the rows again from the top, so a
    taller chart pushes everything below it down. Every row must keep one height (asserted)."""
    for p in P:
        p["gridPos"].update(sizes.get(_card_name(p), {}))
    rows = {}
    for p in P:
        rows.setdefault(p["gridPos"]["y"], []).append(p)
    y = 0
    for _, row in sorted(rows.items()):
        hs = {p["gridPos"]["h"] for p in row}
        assert len(hs) == 1, f"row with mixed heights: {[(_card_name(p), p['gridPos']) for p in row]}"
        for p in row:
            p["gridPos"]["y"] = y
        y += hs.pop()
    return P


def shift(P, from_y, dy):
    """Move every panel at or below grid row from_y by dy rows (after a header changed height)."""
    for p in P:
        if p["gridPos"]["y"] >= from_y:
            p["gridPos"]["y"] += dy
    return P


_SUMMARY = []


def from_summary(card, x, y, w, h):
    """A card of the summary dashboard, same queries, placed here."""
    if not _SUMMARY:
        _SUMMARY.extend(bs.build()["panels"])
    p = next(p for p in _SUMMARY if f'"card": "{card}"' in p["options"].get("afterRender", ""))
    return dict(json.loads(json.dumps(p)), id=bs.nid(), gridPos={"x": x, "y": y, "w": w, "h": h})


def clone(row, title, x, y, w, h, **kw):
    p = bs.clone(row, title, x, y, w, h, **kw)
    blob = json.dumps(p)
    assert not any(v in blob for v in CHECK_NO_VARS), f"{title} uses a variable this dashboard does not have"
    return p


DEVLIST = [
    CLIENTS, RSSI, RATE, KINDS,
    T('sum by (mac) (asus_router_client_app_history_bytes{window="24h"})', "D", True),
    T('topk by (mac) (1, sum by (mac, app) (asus_router_client_app_history_bytes{window="24h"}))', "E", True),
    T('sum by (mac) (asus_router_client_month_bytes{period="current"})', "F", True),
    T("sum by (mac, status) (asus_router_pihole_client_queries_24h)", "G", True),
    T("max by (mac) (asus_router_wifi_client_connected_seconds)", "H", True),
    T("max by (mac, wifi_generation) (asus_router_wifi_client_info)", "I", True),
    T("max by (mac) (asus_router_client_first_seen_timestamp_seconds)", "J", True),
    T("max by (mac) (asus_router_client_connections)", "L", True),
    # name of every address ever seen: the history of a rotating private MAC is summed under the device's name
    T("max by (mac, name) (topk by (mac) (1, asus_router_client_current_name @ end()))", "NM", True)]


# Retransmission share: retries can outnumber the frames of a device that barely talked (1,563 frames and 2,151
# retries read 138 %). Below a minimum sample the share is not shown, and it never reads above 100 %.
RETRY_MIN = {"1h": 300, "24h": 5000}


def _retry_ok(expr, win):
    old = f"increase(asus_router_wifi_client_transmit_packets_total[{win}]) > 0)"
    assert old in expr, expr
    return "clamp_max(" + expr.replace(old, old.replace("> 0)", f"> {RETRY_MIN[win]})")) + ", 1)"


def presence(x, y, w, h):
    pres = clone("Connected Clients", "Presence · range", x, y, w, h, new_title="Presence · selected period",
                 desc="Who was online and when. Only devices seen during the selected period are listed.")
    # Only devices seen in the selected period (the Overview's version lists every device ever registered).
    seen = ("max by (mac) (asus_router_client_last_seen_timestamp_seconds) and on(mac) "
            "(max by (mac) (asus_router_client_last_seen_timestamp_seconds @ end()) > ${__from:date:seconds} - 300)")
    for t in pres["targets"]:
        assert t["expr"].count("max by (mac) (asus_router_client_last_seen_timestamp_seconds)") == 2
        t["expr"] = t["expr"].replace("max by (mac) (asus_router_client_last_seen_timestamp_seconds)", f"({seen})")
    return pres


# ---------------------------------------------------------------- generic cards (grafana/ui/sections.js xChart, xTop, ...)
# Colours: the categorical order validated with the dataviz palette checker on the dark card surface.
XP = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef"]
BLOCKED = "#eb6263"   # Pi-hole's own convention: blocked is red (the series red, not the alarm red #f04a4a)
DN, UP = XP[0], XP[1]
BANDC = {"2.4GHz": "#d28e05", "5GHz": "#338ced", "6GHz": "#e24d8b", "2.4 GHz": "#d28e05", "5 GHz": "#338ced", "6 GHz": "#e24d8b"}
# Colour follows the entity on every page: download/read blue, upload/write orange, bands as above, and grey for
# context (headroom, "other", unclassified) so the series that matters stands out.
GREY = "#6f7378"
# Ping targets: the ISP gateway is context (grey); the two Internet targets keep their own hues.
PING_COLORS = {"cloudflare": XP[0], "google": XP[2], "gateway": GREY}
IFS = 'device=~"eth0|eth1|br0|br57|wl0|wl1|wl2"'
RI = "[$__rate_interval]"
_UID = [""]
# Throughput views: spikes far above the usual level are clipped (sections.js view.clip) so one burst does not
# flatten the rest of the day; a caret marks each clipped point and the tooltip keeps the real value.
CLIP = {"clip": 0.99}
# Samples taken right after a new speed test (the gauges hold the last result between tests); the window is the
# query step, so each test is counted once whatever step Grafana picks for the panel width
NEWTEST = "and on() (changes(asus_router_speedtest_timestamp_seconds[$__interval]) > 0)"


def _refs(items, targets):
    out = []
    for label, exprs, opt in items:
        for ref, expr in exprs.items():
            assert targets.get(ref, expr) == expr, f"ref {ref} used for two queries"
            targets[ref] = expr
        out.append(dict(k=label, ref=next(iter(exprs)), **opt))
    return out


def chart(x, y, w, h, title, views, meta=None, hero=(), side=(), stats=(), time_from=None):
    """Chart card with switchable views. views: (name, format, kind, series[, opts]); series: (expr, name[, opts]).
    kind: area, line, bars, stack, stackbars. hero/side/stats: indicator items like kpis() (side also {"h": text})."""
    rng, cv, n, inst = [], [], 0, {}
    for v in views:
        name, f, kind, series = v[:4]
        o = dict(v[4]) if len(v) > 4 else {}
        step = o.pop("i", None)
        ss = []
        for s in series:
            so = dict(s[2]) if len(s) > 2 else {}
            n += 1
            ref = f"S{n}"
            rng.append(bd.tgt(s[0], ref=ref, interval=so.pop("i", step)))
            ss.append(dict(r=ref, n=s[1], **so))
        if step:                  # bar width when a view has a single point
            o["st"] = int(step[:-1]) * {"m": 60, "h": 3600, "d": 86400}[step[-1]] * 1000
        cv.append(dict(n=name, f=f, k=kind, s=ss, **o))
    cfg = {"card": "chart", "uid": _UID[0], "title": title, "views": cv}
    if meta:
        cfg["meta"] = meta
    if hero:
        cfg["hero"] = _refs(hero, inst)
    if side:
        cfg["side"] = [s if isinstance(s, dict) else _refs([s], inst)[0] for s in side]
    if stats:
        cfg["stats"] = _refs(stats, inst)
    p = scard(x, y, w, h, rng + [T(e, r) for r, e in inst.items()], cfg)
    if time_from:
        p.update(timeFrom=time_from, hideTimeOverride=True)
    return p


def top(x, y, w, h, title, expr, key, f="n", meta="", **o):
    return scard(x, y, w, h, [T(expr, "A", True)], dict(card="top", title=title, key=key, f=f, meta=meta, **o))


def donut(x, y, w, h, title, expr, key, f="n", meta="", **o):
    return scard(x, y, w, h, [T(expr, "A", True)], dict(card="donut", title=title, key=key, f=f, meta=meta, **o))


def table(x, y, w, h, title, key, cols, names=None, sub=None, meta="", **o):
    """cols: (header, expr, opts); opts lab=<label> shows a label of that query instead of its value."""
    targets, cc = [], []
    for i, (hd, e, *op) in enumerate(cols, 1):
        targets.append(T(e, f"C{i}", True))
        cc.append(dict(h=hd, r=f"C{i}", **(op[0] if op else {})))
    cfg = dict(card="table", title=title, key=key, cols=cc, meta=meta, **o)
    for ref, spec in (("NM", names), ("SB", sub)):
        if spec:
            targets.append(T(spec[0], ref, True))
            cfg["names" if ref == "NM" else "sub"] = [ref, spec[1]]
    return scard(x, y, w, h, targets, cfg)


def timeline(x, y, w, h, title, expr, key, **o):
    return scard(x, y, w, h, [R(expr, "A")], dict(card="timeline", title=title, key=key, **o))


def changes(x, y, w, h, keys, title="What changed", meta="compared with the last 7 days", okt="Nothing unusual"):
    """Strip of chips (sections.js xChanges): each check returns rows only when something differs from the usual."""
    targets, cfg = {}, []
    lib = change_checks()
    for i, k in enumerate(keys, 1):
        it = dict(lib[k])
        ref = f"W{i}"
        targets[ref] = it.pop("q")
        o = dict(ref=ref, **{kk: v for kk, v in it.items() if kk != "q2"})
        if "q2" in it:
            targets[ref + "b"] = it["q2"]
            o["ref2"] = ref + "b"
        cfg.append(o)
    p = scard(x, y, w, h, [T(e, r, True) for r, e in targets.items()],
              {"card": "changes", "title": title, "meta": meta, "okt": okt, "items": cfg})
    return no_router([p])[0]


def change_checks():
    """Checks of the "What changed" strips. q returns rows only when the check fires (value shown as {v}); q2 is the
    number shown as {v2}; key = label used as {k}; dev: {k} is a device name (link to its page)."""
    d24 = 'sum by (name) (asus_router_client_app_history_bytes{window="24h"})'
    d7 = '(sum by (name) (asus_router_client_app_history_bytes{window="7d"}) / 7)'
    rx, tx = 'node_network_receive_bytes_total{device="eth0"}', 'node_network_transmit_bytes_total{device="eth0"}'
    wan = lambda r: f"(sum(increase({rx}[{r}])) + sum(increase({tx}[{r}])))"
    wr = lambda r: f'sum(increase(node_disk_written_bytes_total{{device="sda"}}[{r}]))'
    rd = lambda r: f'sum(increase(node_disk_read_bytes_total{{device="sda"}}[{r}]))'
    cf = lambda r: f'max(avg_over_time(asus_router_ping_rtt_seconds{{name="cloudflare"}}[{r}]))'
    disc = lambda r: f'sum(increase(asus_router_wifi_events_total{{event="disconnect"}}[{r}]))'
    rty = lambda r: (f"(sum(increase(asus_router_wifi_client_transmit_retries_total[{r}])) / "
                     f"sum(increase(asus_router_wifi_client_transmit_packets_total[{r}])))")
    q24 = "sum by (name) (asus_router_pihole_client_queries_24h)"
    swap = "(node_memory_SwapTotal_bytes - node_memory_SwapFree_bytes)"
    load = lambda r: f"max(avg_over_time(node_load1[{r}]))"
    return {
        "outages": dict(q="count(asus_router_wan_outage_start_timestamp_seconds > time() - 86400) > 0", sev="bad",
                        t="{v} Internet outage{s} in the last 24 h"),
        "loss": dict(q='max(avg_over_time(asus_router_ping_packet_loss_ratio{name!="gateway"}[1h])) > 0.01', f="pct",
                     sev="warn", t="Packet loss {v} in the last hour"),
        "latency": dict(q=f"({cf('1h')} / {cf('7d')} > 1.5) and ({cf('1h')} > 0.02)", q2=cf("1h"), f="x", f2="ms",
                        sev="warn", t="Internet latency {v2} in the last hour · {v} the weekly average"),
        "wan_spike": dict(q=f"({wan('1d')} / ({wan('7d')} / 7) > 1.8) and ({wan('1d')} > 5e9)", q2=wan("1d"), f="x",
                          f2="bytes", sev="info", t="Internet traffic {v2} in 24 h · {v} the daily average"),
        "dev_spike": dict(q=f"({d24} / {d7} > 3) and on(name) ({d24} > 1e9)", q2=d24, key="name", dev=True, f="x",
                          f2="bytes", sev="info", max=3, more="more devices above their usual",
                          t="{k} moved {v2} in 24 h · {v} its daily average"),
        "new_dev": dict(q="max(asus_router_clients_new_24h) > 0", sev="info", t="{v} new device{s} joined in 24 h"),
        "weak": dict(q="count(max by (mac) (asus_router_wifi_client_rssi_dbm) < -75) > 0", sev="warn",
                     t="{v} Wi-Fi device{s} with very weak signal"),
        "disc_spike": dict(q=f"({disc('24h')} / ({disc('7d')} / 7) > 2) and ({disc('24h')} > 20)", q2=disc("24h"),
                           f="x", f2="n", sev="warn", t="{v2} Wi-Fi disconnections in 24 h · {v} the daily average"),
        "retry_up": dict(q=f"({rty('1h')} / {rty('7d')} > 1.5) and ({rty('1h')} > 0.1)", q2=rty("1h"), f="x", f2="pct",
                         sev="warn", t="Wi-Fi retransmissions {v2} in the last hour · {v} the weekly average"),
        "busy": dict(q='max by (band) (avg_over_time(asus_router_wifi_channel_utilization_ratio{type="busy"}[1h])) > 0.6',
                     key="band", f="pct", sev="warn", t="{k} channel busy {v} of the time in the last hour"),
        "failover": dict(q="max(asus_router_dns_failover_active) > 0", sev="bad",
                         t="DNS failover on: devices use the router's own DNS, without ad blocking"),
        "failover_24h": dict(q="(max(max_over_time(asus_router_dns_failover_active[24h])) > 0) "
                               "unless (max(asus_router_dns_failover_active) > 0)", sev="warn",
                             t="DNS failover was on at some point in the last 24 h"),
        "flood": dict(q="max by (name) (max_over_time(asus_router_pihole_client_queries_5m[24h])) > 1200", key="name",
                      dev=True, sev="bad", max=3, more="more devices flooding",
                      t="{k} sent {v} DNS queries in 5 minutes (flood)"),
        "dns_spike": dict(q=f"({q24} / sum by (name) (avg_over_time(asus_router_pihole_client_queries_24h[7d])) > 2) "
                            f"and on(name) ({q24} > 2000)", q2=q24, key="name", dev=True, f="x", f2="k", sev="info",
                          max=3, more="more devices asking more than usual", t="{k} asked {v2} DNS queries in 24 h · {v} its usual"),
        "blocked_up": dict(q="max(pihole_ads_percentage) / max(avg_over_time(pihole_ads_percentage[7d])) > 1.5",
                           q2="max(pihole_ads_percentage) / 100", f="x", f2="pct", sev="info",
                           t="Pi-hole blocking {v2} of the queries · {v} the weekly average"),
        "reboots": dict(q="round(sum(increase(asus_router_boots_total[24h]))) > 0", sev="warn",
                        t="Router restarted {v} time{s} in the last 24 h"),
        "collector": dict(q="count(asus_router_collector_source_up == 0) > 0", sev="bad",
                          t="{v} monitoring source{s} failing"),
        "mem_low": dict(q="max(node_memory_MemAvailable_bytes) < 120e6", f="bytes", sev="bad",
                        t="Only {v} of memory available"),
        "load_up": dict(q=f"({load('1h')} / {load('7d')} > 1.5) and ({load('1h')} > 1)", q2=load("1h"), f="x", f2="dec",
                        sev="warn", t="Load {v2} in the last hour · {v} the weekly average"),
        "swap_up": dict(q=f"(max({swap}) / max(avg_over_time({swap}[7d:15m])) > 2) and (max({swap}) > 200e6)",
                        q2=f"max({swap})", f="x", f2="bytes", sev="warn", t="Swap in use {v2} · {v} the weekly average"),
        "temp_up": dict(q="max(node_thermal_zone_temp) - max(avg_over_time(node_thermal_zone_temp[7d])) > 8",
                        q2="max(node_thermal_zone_temp)", f="c", f2="c", sev="warn",
                        t="Processor at {v2} · {v} above its weekly average"),
        "ssd_writes": dict(q=f"({wr('1d')} / ({wr('7d')} / 7) > 1.8) and ({wr('1d')} > 3e9)", q2=wr("1d"), f="x",
                           f2="bytes", sev="warn", t="SSD wrote {v2} in 24 h · {v} its daily average"),
        "ssd_reads": dict(q=f"({rd('1d')} / ({rd('7d')} / 7) > 1.8) and ({rd('1d')} > 100e9)", q2=rd("1d"), f="x",
                          f2="bytes", sev="warn", t="SSD read {v2} in 24 h · {v} its daily average"),
        "unsafe": dict(q="max(asus_router_usb_disk_unsafe_shutdowns_total) - "
                         "max(asus_router_usb_disk_unsafe_shutdowns_total offset 24h) > 0", sev="warn",
                       t="SSD lost power without a clean stop {v} time{s} in 24 h"),
    }


def ov(row, title, ref="A"):
    """Expression of an Overview panel (one source of truth for the device-name joins)."""
    return next(t["expr"] for t in bs.OV[(row, title)]["targets"] if t["refId"] == ref)


def dev_name(expr):
    """Per-device series by name: the Overview's mac -> current name join."""
    return ov("Bandwidth by Client & Application", "Download by Client").replace(
        "sum by (mac) (rate(asus_router_app_receive_bytes_total[$__rate_interval]))", expr)


BAND_OF_RADIO = "* on(radio) group_left(band) max by (radio, band) (asus_router_wifi_radio_info)"
# MAC addresses of the device picked in the $client menu (device page): the Overview's own join.
DEVM = 'group by (mac) (asus_router_client_current_name{name="$client"} @ end())'


def topology():
    P = [tabs("asus-net-topology")]
    # Layout from the user's save in Grafana (v12, Dec 14): presence right after the device list (h13), then networks
    # and ports, clients over time, DHCP/ARP, new devices and link changes. Earlier saves: topology 21. Order: live state first, the
    # mostly static or usually empty cards (networks, ports, DHCP, ARP, new devices, link changes) at the end.
    P.append(scard(0, 2, 24, 21, [
        CLIENTS, RSSI, RATE, KINDS,
        T("max by (radio, band, ssid, bridge, ifname) (asus_router_wifi_bss_info{enabled=\"1\"})", "D", True),
        T("asus_router_wan_info", "E", True),
        T("max by (name, target) (asus_router_ping_rtt_seconds)", "F", True),
        T("max by (name) (asus_router_ping_packet_loss_ratio)", "G", True),
        T("max by (port, label, role) (asus_router_port_link_speed_mbps)", "H", True),
        T('1 - avg(rate(node_cpu_seconds_total{mode="idle"}[3m]))', "I"),
        T("max(node_thermal_zone_temp)", "J"),
        T("asus_router_speedtest_info", "M", True),
        T("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", "N", True),
        # Wi-Fi diagnosis on the map (problem edge + tooltip): retries in the last hour and disconnects in 24 h
        T("clamp_max(sum by (mac) (increase(asus_router_wifi_client_transmit_retries_total[1h])) / "
          f"sum by (mac) (increase(asus_router_wifi_client_transmit_packets_total[1h]) > {RETRY_MIN['1h']}), 1)", "Y", True),
        T('sum by (mac) (increase(asus_router_wifi_events_total{event="disconnect"}[24h]))', "DC", True)],
        {"card": "topology"}))
    P.append(scard(0, 55, 14, 9, [
        T("max by (radio, band, ssid, bridge, ifname) (asus_router_wifi_bss_info{enabled=\"1\"})", "D", True),
        T("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", "N", True),
        T("max by (ifname) (asus_router_wifi_bss_associated_clients)", "O", True),
        T("max by (ifname) (asus_router_wifi_bss_up)", "U", True)],
        {"card": "ssids"}))
    P.append(scard(14, 55, 10, 9, [
        T("max by (port, label, role) (asus_router_port_link_speed_mbps)", "PS", True),
        T("max by (port) (asus_router_port_max_speed_mbps)", "PM", True),
        T("asus_router_wan_info", "E", True),
        T('rate(node_network_receive_bytes_total{device="eth0"}[3m]) * 8', "S1"),
        T('rate(node_network_transmit_bytes_total{device="eth0"}[3m]) * 8', "S2")],
        {"card": "ports"}))
    names = T("max by (mac, name) (asus_router_client_info)", "NM", True)
    P.append(scard(0, 72, 12, 10, [
        T("max(asus_router_dhcp_pool_addresses)", "PA"), T("max(asus_router_dhcp_pool_used)", "PU"),
        T("max(asus_router_dhcp_lease_time_seconds)", "LT"), T("max(asus_router_dhcp_reservations)", "RS"),
        T("max by (mac, ip, network) (asus_router_dhcp_lease_remaining_seconds)", "LR", True), names],
        {"card": "dhcp"}))
    P.append(scard(12, 72, 12, 10, [
        T("max by (device, state) (asus_router_arp_entries)", "A", True),
        T("max(asus_router_arp_ip_mac_changes_total)", "C"),
        T("max(asus_router_arp_last_change_timestamp_seconds)", "L")],
        {"card": "arp"}))
    P.append(scard(0, 23, 24, 4, [
        CLIENTS,
        T("max(asus_router_clients_new_24h)", "D"),
        T("max(asus_router_clients_unnamed_24h)", "E"),
        T("count(asus_router_client_last_seen_timestamp_seconds > time() - 30 * 86400)", "F")],
        {"card": "devstats"}))
    P.append(scard(0, 27, 24, 13, DEVLIST, {"card": "devlist"}, links=[bs.go("Clients", bs.OVERVIEW)]))
    P.append(scard(0, 82, 12, 6, [
        T("max by (mac, name, ip, network, connection, vendor, os) (asus_router_client_new_info)", "A", True),
        T("max by (mac) (asus_router_client_first_seen_timestamp_seconds)", "J", True), KINDS],
        {"card": "newdev"}))
    P.append(chart(0, 64, 24, 8, "Clients over time", [
        ("By connection", "n", "stack", [("sum by (medium) (asus_router_clients)", "{medium}")],
         {"map": {"wifi": "Wi-Fi", "wired": "Wired", "unknown": "Not classified"},
          "cmap": {"Wi-Fi": XP[0], "Wired": XP[2], "Not classified": GREY}}),
        ("Wi-Fi by band", "n", "stack", [('sum by (band) (asus_router_wifi_clients_detected{state="associated"})', "{band}")],
         {"cmap": BANDC}),
    ], meta="devices connected"))
    pres = presence(0, 0, 1, 1)["targets"][0]["expr"]
    P.append(timeline(0, 42, 24, 13, "Presence · selected period", pres, "name", icon="dev"))
    P.append(chart(12, 82, 12, 6, "Link state changes", [
        ("Per hour", "n", "stackbars", [
            ("max by (label) (changes(asus_router_port_up[1h]))", "{label}"),
            (f"max by (radio) (changes(asus_router_wifi_radio_up[1h])) {BAND_OF_RADIO}", "Wi-Fi {band}")],
         {"i": "1h", "empty": "No port or radio went down in this period"}),
    ], meta="ports and radios going up or down"))
    P.append(changes(0, 1, 24, 2, ["new_dev", "weak", "disc_spike", "dev_spike"]))   # new cards last: ids stay
    # Row order and sizes from the user's save v23 (2026-12-15): map, device list, networks and ports, DHCP and ARP,
    # new devices and link changes, summary tiles, clients over time and presence last. The "What changed" strip
    # sits above the map. relayout() stacks the rows in this order. Changed on request (2026-12-15): the map is
    # h23 (the wired LAN node was cut at h21) and clients over time h8 (at h3 only its legend showed).
    return relayout(P, {"What changed": dict(y=1), "topology": dict(y=2, h=23), "devlist": dict(y=3),
                        "ssids": dict(y=4), "ports": dict(y=4), "dhcp": dict(y=5), "arp": dict(y=5),
                        "newdev": dict(y=6, h=5), "Link state changes": dict(y=6, h=5), "devstats": dict(y=7),
                        "Clients over time": dict(y=8, h=8), "Presence · selected period": dict(y=9)})


def wireless():
    P = [tabs("asus-net-wireless")]
    rs = "max by (mac) (asus_router_wifi_client_rssi_dbm)"
    P.append(health(0, 2, 24, 5, "Wi-Fi", "wifi", "Wi-Fi healthy", warn="Needs attention", bad="Wi-Fi problem",
                    okd="{WR:n} radios and {WS:n} SSIDs up · every client with usable signal", main=[
        ("Wi-Fi clients", {"WC": "sum(asus_router_wifi_bss_associated_clients)",
                           "WR": "count(asus_router_wifi_radio_up == 1)", "WS": "count(asus_router_wifi_bss_up == 1)"},
         dict(f="n", d="{WR:n} radios · {WS:n} SSIDs up", sp="sum(asus_router_wifi_bss_associated_clients)")),
        ("Critical signal", {"S4": f"count({rs} < -75) or vector(0)"}, dict(f="n", warn=1, crit=3, d="clients below -75 dBm")),
        ("Average SNR", {"SN": f"avg({rs} - on(mac) max by (mac) (asus_router_wifi_client_noise_dbm))"},
         dict(f="db", warn=25, crit=15, low=True, d="signal above the noise floor")),
        ("Retransmissions · 1 h", {"RT": "sum(increase(asus_router_wifi_client_transmit_retries_total[1h])) / "
                                         "sum(increase(asus_router_wifi_client_transmit_packets_total[1h]))"},
         dict(f="pct", warn=0.1, crit=0.2, d="share of frames sent again",
              sp="sum(rate(asus_router_wifi_client_transmit_retries_total[15m])) / sum(rate(asus_router_wifi_client_transmit_packets_total[15m]))")),
        ("Disconnections · 24 h", {"DC": 'sum(increase(asus_router_wifi_events_total{event="disconnect"}[24h])) or vector(0)'},
         dict(f="n", d="devices leaving the Wi-Fi", sp='sum(increase(asus_router_wifi_events_total{event="disconnect"}[1h]))')),
    ], checks=[
        ("Excellent signal", {"S1": f"count({rs} >= -55) or vector(0)"}, dict(f="n")),
        ("Good signal", {"S2": f"count(({rs} < -55) >= -67) or vector(0)"}, dict(f="n")),
        ("Weak signal", {"S3": f"count(({rs} < -67) >= -75) or vector(0)"}, dict(f="n")),
        ("Busiest channel", {"CB": 'max(asus_router_wifi_channel_utilization_ratio{type="busy"})'}, dict(f="pct", warn=0.6, crit=0.8)),
        ("Hottest radio", {"RT2": "max(asus_router_wifi_radio_temperature_celsius)"}, dict(f="c", warn=80, crit=90)),
        ("Radios up", {"RU": "count(asus_router_wifi_radio_up == 1) or vector(0)"}, dict(f="n", warn=2, crit=0, low=True)),
    ]))
    P.append(scard(0, 6, 24, 7, [
        T("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", "N", True),
        T("max by (radio, type) (asus_router_wifi_channel_utilization_ratio)", "U", True),
        T("sum by (radio) (asus_router_wifi_bss_associated_clients)", "D", True),
        T("max by (radio) (asus_router_wifi_radio_noise_dbm)", "Z", True),
        T("max by (radio) (asus_router_wifi_radio_temperature_celsius)", "T", True),
        T("max by (radio, ssid, bridge) (asus_router_wifi_bss_info{enabled=\"1\"})", "BS", True),
        T("max by (radio) (asus_router_wifi_radio_txpower_dbm)", "TX", True)],
        {"card": "radios"}))
    bopt = {"cmap": BANDC}
    P.append(chart(0, 13, 16, 10, "Radio environment", [
        ("Channel busy", "pct", "line", [('asus_router_wifi_channel_utilization_ratio{type="busy"}', "{band}")],
         dict(bopt, ref=[{"v": 0.5, "n": "Congested above"}])),
        ("Interference", "pct", "line", [('sum by (band) (asus_router_wifi_channel_utilization_ratio{type=~"obss|nocat"})', "{band}")], bopt),
        ("Noise floor", "dbm", "line", [("asus_router_wifi_radio_noise_dbm", "{band}")], dict(bopt, min="auto", max="auto")),
        ("Temperature", "c", "line", [("asus_router_wifi_radio_temperature_celsius", "{band}")], dict(bopt, min="auto", max="auto")),
        ("Channel", "n", "line", [(f"max by (radio) (asus_router_wifi_radio_channel) {BAND_OF_RADIO}", "{band}")],
         dict(bopt, min="auto", max="auto", step=True)),
    ], meta="per radio"))
    wci = T("max by (mac, name, band, wifi_generation) (asus_router_wifi_client_info)", "A", True)
    P.append(scard(16, 13, 8, 10, [wci, RSSI], {"card": "signal"}))
    band = "max by (mac, band) (asus_router_wifi_client_info)"
    thr = [(f'sum(rate(node_network_transmit_bytes_total{{device=~"wl{i}\\\\.[0-9]+"}}{RI}) + '
            f'rate(node_network_receive_bytes_total{{device=~"wl{i}\\\\.[0-9]+"}}{RI})) * 8', b, {"c": BANDC[b]})
           for i, b in ((0, "2.4 GHz"), (1, "5 GHz"), (2, "6 GHz"))]
    P.append(chart(0, 23, 16, 10, "Clients and throughput", [
        ("Clients", "n", "stack", [('sum by (band) (asus_router_wifi_clients_detected{state="associated"}) or '
                                    '(0 * max by (band) (asus_router_wifi_radio_up))', "{band}")], bopt),
        ("Throughput", "bps", "line", thr, CLIP),
        ("Retransmissions", "pct", "line", [
            (f"sum by (band) (rate(asus_router_wifi_client_transmit_retries_total{RI}) * on(mac) group_left(band) {band}) / "
             f"sum by (band) (rate(asus_router_wifi_client_transmit_packets_total{RI}) * on(mac) group_left(band) {band})",
             "{band}")], dict(bopt, clip=0.98)),
        ("Weakest signals", "dbm", "line", [(f'bottomk(5, {ov("Connected Clients", "RSSI by Client")})', "{name}")],
         {"min": "auto", "max": "auto"}),
    ], meta="by band"))
    P.append(scard(16, 23, 8, 10, [
        T("sum by (event) (increase(asus_router_wifi_events_total[24h]))", "A", True),
        T('sum by (mac) (increase(asus_router_wifi_events_total{event="disconnect"}[24h]))', "B", True),
        T("max by (mac, name) (asus_router_client_last_seen_timestamp_seconds)", "NM", True)],
        {"card": "events"}))
    P.append(scard(0, 33, 14, 10, [
        wci, RSSI,
        T("max by (mac) (asus_router_wifi_client_tx_rate_bps)", "T", True),
        T("max by (mac) (asus_router_wifi_client_rx_rate_bps)", "R", True),
        T("max by (mac) (asus_router_wifi_client_max_rate_bps)", "M", True),
        T("clamp_max(sum by (mac) (increase(asus_router_wifi_client_transmit_retries_total[1h])) / "
          f"sum by (mac) (increase(asus_router_wifi_client_transmit_packets_total[1h]) > {RETRY_MIN['1h']}), 1)", "Y", True),
        T("max by (mac) (asus_router_wifi_client_mlo_capable)", "MC", True),
        T("max by (mac) (asus_router_wifi_client_mlo_active)", "MA", True)],
        {"card": "linkq"}))
    P.append(chart(14, 33, 10, 10, "Connections and disconnections", [
        ("Per hour", "n", "stackbars", [("sum by (event) (increase(asus_router_wifi_events_total[1h]))", "{event}")],
         {"map": {"connect": "Connected", "disconnect": "Disconnected", "inactivity": "Idle timeout", "mlo_assoc_fail": "Wi-Fi 7 MLO failure"},
          "cmap": {"Connected": XP[5], "Disconnected": XP[1], "Idle timeout": GREY, "Wi-Fi 7 MLO failure": XP[4]}, "i": "1h"}),
    ], meta="Wi-Fi association events"))
    hd = ("Wireless Monitoring", "Wi-Fi Health by Device · 24 h")
    P.append(table(0, 43, 24, 13, "Wi-Fi health by device · 24 h", "name", [
        ("Band", ov(*hd, "G"), {"lab": "band", "w": "80px", "map": {"2.4GHz": "2.4 GHz", "5GHz": "5 GHz", "6GHz": "6 GHz"}}),
        ("Signal now", ov(*hd, "A"), {"f": "dbm", "warn": -67, "crit": -75, "low": True}),
        ("Signal avg", ov(*hd, "B"), {"f": "dbm", "warn": -67, "crit": -75, "low": True}),
        ("Signal min", ov(*hd, "C"), {"f": "dbm", "warn": -75, "crit": -82, "low": True}),
        ("Reconnects", ov(*hd, "D"), {"f": "n", "warn": 5, "crit": 20, "w": "110px"}),
        ("Retries", _retry_ok(ov(*hd, "E"), "24h"), {"f": "pct", "warn": 0.1, "crit": 0.2}),
        ("Failed packets", ov(*hd, "F"), {"f": "n", "warn": 50, "crit": 500, "w": "126px"}),
    ], meta="{count} devices", icon="dev", sort=1))
    # New cards last (ids of the user's cards stay): what changed, then the diagnosis, right under the header.
    P.append(changes(0, 5.8, 24, 2, ["weak", "retry_up", "disc_spike", "busy"]))
    P.append(wdiag(0, 5.9, 24, 9))
    # Row order from the user's save v24 (2026-12-15): radios, the per-device health table, the diagnosis, link
    # quality, radio environment with signal strength, clients and connection events last (v25: both 14/10).
    # v26 (2026-12-15): signal strength beside link quality; radio environment and connections share a short row.
    return relayout(shift(P, 6, 1), {
        "radios": dict(y=20), "Wi-Fi health by device · 24 h": dict(y=21), "Wi-Fi diagnosis · what to fix": dict(y=22),
        "linkq": dict(y=23), "signal": dict(y=23, x=14, w=10, h=10),
        "Radio environment": dict(y=24, w=14, h=6), "Connections and disconnections": dict(y=24, x=14, w=10, h=6),
        "Clients and throughput": dict(y=25, w=14, h=11), "events": dict(y=25, x=14, w=10, h=11)})


def wdiag(x, y, w, h, only=False):
    """Wi-Fi diagnosis (sections.js xWdiag): per device what is wrong and what to do. only: the $client device."""
    t = [T("max by (mac, name, band, wifi_generation) (asus_router_wifi_client_info)", "A", True), RSSI,
         T("clamp_max(sum by (mac) (increase(asus_router_wifi_client_transmit_retries_total[1h])) / "
           f"sum by (mac) (increase(asus_router_wifi_client_transmit_packets_total[1h]) > {RETRY_MIN['1h']}), 1)", "Y", True),
         T('sum by (mac) (increase(asus_router_wifi_events_total{event="disconnect"}[24h]))', "D", True),
         T("max by (mac) (asus_router_wifi_client_mlo_capable)", "MC", True),
         T("max by (mac) (asus_router_wifi_client_mlo_active)", "MA", True),
         T('max by (band) (avg_over_time(asus_router_wifi_channel_utilization_ratio{type="busy"}[1h]))', "U", True)]
    cfg = {"card": "wdiag", "title": "Wi-Fi diagnosis" if only else "Wi-Fi diagnosis · what to fix"}
    if only:
        t.append(T(f"{DEVM}", "ONLY", True))
        cfg["only"] = True
    return scard(x, y, w, h, t, cfg)


def traffic():
    P = [tabs("asus-net-traffic")]
    avail = bs.OV[("WAN Monitoring · eth0", "Internet Availability · 30 d")]["targets"][0]["expr"]
    outs = [T("asus_router_wan_outage_seconds", "D", True), T(OUTAGE_START, "S", True)]
    # Header: availability and quality (what no other card shows); volumes and the connection data live in the
    # Internet traffic card below. Replaces the strip of one-line tiles.
    win = lambda d: f"(asus_router_wan_outage_start_timestamp_seconds > time() - {d} * 86400)"
    down = lambda d: f"(sum(asus_router_wan_outage_seconds and on(start, end, reason) {win(d)}) or vector(0))"
    av = lambda d: f"1 - {down(d)} / ({d} * 86400)"
    nout = lambda d: f"(count({win(d)}) or vector(0))"
    cf = 'max(asus_router_ping_rtt_seconds{name="cloudflare"})'
    loss = 'max(asus_router_ping_packet_loss_ratio{name!="gateway"})'
    P.append(health(0, 2, 24, 5, "Internet", "globe", "Online", warn="Degraded", bad="Offline or unstable",
                    okd="WAN {WI2:l_ip} via {WI2:l_gateway} · link {LS2:mbps}", extra={
                        "WI2": "max by (ip, gateway) (asus_router_wan_info)",
                        "LS2": 'max(asus_router_port_link_speed_mbps{role="wan"})'}, main=[
        ("Availability · 24 h", {"A1": av(1), "A7": av(7), "O7": nout(7)},
         dict(f="avail", warn=0.999, crit=0.99, low=True, d="7 days {A7:avail} · {O7:n} outages")),
        ("Availability · 30 d", {"A30": avail, "O30": nout(30),
                                 "LG": f"max(asus_router_wan_outage_seconds and on(start, end, reason) {win(30)}) or vector(0)"},
         dict(f="avail", warn=0.999, crit=0.995, low=True, d="{O30:n} outages · longest {LG:dur}")),
        ("Internet latency", {"CF": cf}, dict(f="ms", warn=0.06, crit=0.12, d="ping to Cloudflare 1.1.1.1", sp=cf)),
        ("Packet loss", {"PL": loss},
         dict(f="pct", warn=0.01, crit=0.05, d="to the Internet, last ping round", sp=loss)),
        ("Last speed test", {"SD": "max(asus_router_speedtest_download_bps)", "SU": "max(asus_router_speedtest_upload_bps)",
                             "SA": "time() - max(asus_router_speedtest_timestamp_seconds)"},
         dict(f="bps", d="↑ {SU:bps} · {SA:ago}")),
    ], checks=[
        ("WAN", {"WC": "max(asus_router_wan_connected)"}, dict(f="state", good=1, ok="Connected", bad="Down")),
        ("Up since last outage", {"UL": "time() - max(asus_router_wan_outage_start_timestamp_seconds + on(start, end, reason) "
                                        "asus_router_wan_outage_seconds)"}, dict(f="days")),
        ("Time to recover · 30 d", {"MT": f"{down(30)} / clamp_min({nout(30)}, 1)"}, dict(f="dur")),
        ("Web check", {"HU": "min(asus_router_http_probe_up)"}, dict(f="state", good=1, ok="Passing", bad="Failing")),
        # warn/crit above the probe's own normal: the router's TLS handshake alone takes ~0.4 s (3 d median 0.37 s, p99 0.72 s)
        ("Web response", {"HS": 'max(asus_router_http_probe_seconds{scheme="https"})'}, dict(f="ms", warn=1.0, crit=2.5)),
        ("Encrypted DNS", {"DT": 'max(asus_router_service_up{service="stubby"})'}, dict(f="state", good=1, ok="Running", bad="Stopped")),
        ("Bufferbloat", {"BB": "max by (grade) (asus_router_speedtest_bufferbloat_seconds)"}, dict(f="label", label="grade")),
        ("Gateway latency", {"GW2": 'max(asus_router_ping_rtt_seconds{name="gateway"})'}, dict(f="ms", warn=0.02, crit=0.05)),
    ]))
    rx, tx = 'node_network_receive_bytes_total{device="eth0"}', 'node_network_transmit_bytes_total{device="eth0"}'
    e0 = '{device="eth0"}'
    wi = "max by (proto, state, ip, gateway, dns) (asus_router_wan_info)"
    P.append(chart(0, 6, 16, 12, "Internet traffic", [
        ("Throughput", "bps", "area", [(f"rate({rx}{RI}) * 8", "Download", {"c": DN}), (f"rate({tx}{RI}) * 8", "Upload", {"c": UP})], CLIP),
        ("Packets", "pps", "area", [(f"rate(node_network_receive_packets_total{e0}{RI})", "Received", {"c": DN}),
                                    (f"rate(node_network_transmit_packets_total{e0}{RI})", "Sent", {"c": UP})]),
        ("Errors and drops", "pps", "line", [(f"rate(node_network_{m}_total{e0}{RI})", lg) for m, lg in (
            ("receive_errs", "Receive errors"), ("transmit_errs", "Send errors"), ("receive_drop", "Receive drops"),
            ("transmit_drop", "Send drops"))]),
    ], meta="WAN port · eth0",
        hero=[("Downloaded", {"DD": f"sum(increase({rx}[$__range]))"}, dict(f="bytes", c=DN, d="selected period")),
              ("Uploaded", {"UU": f"sum(increase({tx}[$__range]))"}, dict(f="bytes", c=UP, d="selected period")),
              ("Total", {"TT": f"sum(increase({rx}[$__range])) + sum(increase({tx}[$__range]))"},
               dict(f="bytes", d="download + upload")),
              ("Now", {"WN": f"sum(rate({rx}[3m])) * 8", "WU": f"sum(rate({tx}[3m])) * 8"}, dict(f="bps", d="↓ now · ↑ {WU:bps}")),
              ("Peak · 24 h", {"PK": f"max_over_time((sum(rate({rx}[3m])) * 8)[24h:1m])",
                               "PKU": f"max_over_time((sum(rate({tx}[3m])) * 8)[24h:1m])"}, dict(f="bps", d="↓ peak · ↑ {PKU:bps}"))],
        side=[{"h": "Connection"},
              ("Type", {"WI": wi}, dict(f="label", label="proto", d="{WI:l_state}", map={"dhcp": "DHCP", "pppoe": "PPPoE", "static": "Static IP"})),
              ("WAN address", {"WI": wi}, dict(f="label", label="ip")),
              ("Gateway", {"WI": wi}, dict(f="label", label="gateway")),
              ("DNS servers", {"WI": wi}, dict(f="label", label="dns")),
              ("Link speed", {"LS": 'max(asus_router_port_link_speed_mbps{role="wan"})'}, dict(f="mbps")),
              ("MTU", {"MT": "max(asus_router_wan_mtu_bytes)"}, dict(f="n")),
              ("DHCP lease", {"LE": "max(asus_router_wan_dhcp_lease_seconds)"}, dict(f="days")),
              ("Errors + drops · 24 h", {"WE": " + ".join(f"sum(increase(node_network_{m}_total{e0}[24h]))" for m in (
                  "receive_errs", "transmit_errs", "receive_drop", "transmit_drop"))}, dict(f="n"))]))
    mb = 'asus_router_wan_month_bytes{period="%s"%s}'
    P.append(chart(16, 6, 8, 12, "Data usage", [
        ("Per day", "bytes", "stackbars", [(f"sum(increase({rx}[1d]))", "Download", {"c": DN}),
                                           (f"sum(increase({tx}[1d]))", "Upload", {"c": UP})], {"i": "1d", "avg": True}),
    ], meta="last 30 days", time_from="30d", stats=[
        ("Last 24 hours", {"D1": f"sum(increase({rx}[1d])) + sum(increase({tx}[1d]))", "D1D": f"sum(increase({rx}[1d]))",
                           "D1U": f"sum(increase({tx}[1d]))"}, dict(f="bytes", d="↓ {D1D:bytes} ↑ {D1U:bytes}")),
        ("Last 7 days", {"D7": f"sum(increase({rx}[7d])) + sum(increase({tx}[7d]))", "D7D": f"sum(increase({rx}[7d]))",
                         "D7U": f"sum(increase({tx}[7d]))"}, dict(f="bytes", d="↓ {D7D:bytes} ↑ {D7U:bytes}")),
        ("This month", {"MT": "sum(" + mb % ("current", "") + ")", "MTD": "sum(" + mb % ("current", ',direction="download"') + ")",
                        "MTU": "sum(" + mb % ("current", ',direction="upload"') + ")"}, dict(f="bytes", d="↓ {MTD:bytes} ↑ {MTU:bytes}")),
        ("Projected", {"MP": "sum(" + mb % ("current", "") + ") / max(asus_router_wan_month_elapsed_ratio > 0.02)"},
         dict(f="bytes", d="this month, at this pace")),
        ("Last month", {"LM": "sum(" + mb % ("previous", "") + ")", "LMD": "sum(" + mb % ("previous", ',direction="download"') + ")",
                        "LMU": "sum(" + mb % ("previous", ',direction="upload"') + ")"}, dict(f="bytes", d="↓ {LMD:bytes} ↑ {LMU:bytes}")),
    ]))
    P.append(chart(0, 18, 14, 10, "Internet quality", [
        ("Latency", "s", "line", [("max by (name) (asus_router_ping_rtt_seconds)", "{name}")],
         {"ref": [{"v": 0.06, "n": "Slow above"}], "clip": 0.98, "cmap": PING_COLORS}),
        ("Packet loss", "pct", "line", [("max by (name) (asus_router_ping_packet_loss_ratio)", "{name}")],
         {"smax": 0.02, "ref": [{"v": 0.01, "n": "Noticeable above"}], "cmap": PING_COLORS}),
        ("Web response", "s", "line", [('max by (scheme) (asus_router_http_probe_seconds{phase="total"})', "{scheme}")], {"clip": 0.98}),
        ("HTTPS phases", "s", "stack", [(f'max(asus_router_http_probe_seconds{{scheme="https",phase="{ph}"}})', lg) for ph, lg in (
            ("dns", "DNS lookup"), ("connect", "TCP connect"), ("tls", "TLS handshake"), ("first_byte", "Server answer"))]),
    ], meta="ping every minute · web probe every 5 min"))
    P.append(scard(14, 18, 10, 10, [
        T("max by (name, target) (asus_router_ping_rtt_seconds)", "F", True),
        T("avg by (name) (avg_over_time(asus_router_ping_rtt_seconds[24h]))", "G", True),
        T("max by (name) (quantile_over_time(0.95, asus_router_ping_rtt_seconds[24h]))", "H", True),
        T("max by (name) (stddev_over_time(asus_router_ping_rtt_seconds[1h]))", "J", True),
        T("avg by (name) (avg_over_time(asus_router_ping_packet_loss_ratio[24h]))", "L", True),
        T("max by (name) (asus_router_ping_up)", "M", True)],
        {"card": "quality"}))
    P.append(scard(0, 28, 8, 9, outs, {"card": "outages"}))
    P.append(from_summary("speed", 8, 28, 8, 9))
    P.append(chart(16, 28, 8, 9, "Speed tests", [
        ("Speed", "bps", "line", [(f"max(asus_router_speedtest_download_bps) {NEWTEST}", "Download", {"c": DN}),
                                  (f"max(asus_router_speedtest_upload_bps) {NEWTEST}", "Upload", {"c": UP})], {"i": "10m", "dots": True}),
        ("Latency", "s", "line", [(f"max(asus_router_speedtest_latency_seconds) {NEWTEST}", "Ping", {"c": XP[2]}),
                                  (f"max(asus_router_speedtest_jitter_seconds) {NEWTEST}", "Jitter", {"c": XP[6]})], {"i": "10m", "dots": True}),
    ], meta="one dot per test · last 30 days", time_from="30d"))
    seg = lambda d, dev: f'sum(rate(node_network_{d}_bytes_total{{device=~"{dev}"}}{RI})) * 8'
    P.append(chart(0, 37, 16, 10, "Traffic inside the network", [
        ("To clients", "bps", "line", [(seg("transmit", "br0|br57"), "LAN bridges"), (seg("transmit", "wl[0-9]+\\\\.[0-9]+"), "Wi-Fi"),
                                       (seg("transmit", "eth1"), "Wired ports")], CLIP),
        ("From clients", "bps", "line", [(seg("receive", "br0|br57"), "LAN bridges"), (seg("receive", "wl[0-9]+\\\\.[0-9]+"), "Wi-Fi"),
                                         (seg("receive", "eth1"), "Wired ports")], CLIP),
        ("Main network", "bps", "line", [(seg("transmit", "br0"), "To clients ↓", {"c": DN}), (seg("receive", "br0"), "From clients ↑", {"c": UP})], CLIP),
        ("Guest / IoT", "bps", "line", [(seg("transmit", "br57"), "To clients ↓", {"c": DN}), (seg("receive", "br57"), "From clients ↑", {"c": UP})], CLIP),
        ("Devices ↓", "bps", "line", [(f'topk(5, {ov("Bandwidth by Client & Application", "Download by Client")})', "{name}")], CLIP),
        ("Devices ↑", "bps", "line", [(f'topk(5, {ov("Bandwidth by Client & Application", "Upload by Client")})', "{name}")], CLIP),
        ("Multicast", "pps", "line", [(f"sum by (device) (rate(node_network_receive_multicast_total{{{IFS}}}{RI}))", "{device}")]),
    ], meta="LAN, Wi-Fi and wired ports"))
    P.append(scard(16, 37, 8, 10, [
        T('sum by (mac, name, direction) (asus_router_client_month_bytes{period="current"})', "A", True), KINDS],
        {"card": "talkers"}))
    cu = ("Bandwidth by Client & Application", "Client Usage · selected period")
    month = ov("Historical Traffic", "Clients · this month").replace("topk(10, ", "(", 1)
    P.append(table(0, 47, 16, 10, "Usage by device · selected period", "name", [
        ("Download", ov(*cu, "A"), {"f": "bytes", "bar": True, "c": DN}),
        ("Upload", ov(*cu, "B"), {"f": "bytes", "bar": True, "c": UP}),
        ("Apps", ov(*cu, "C"), {"f": "n", "w": "64px"}),
        ("This month", month, {"f": "bytes", "w": "100px"}),
    ], sub=(ov(*cu, "A"), "medium"), submap={"wifi": "Wi-Fi", "wired": "Wired", "unknown": ""}, meta="{count} devices", icon="dev"))
    P.append(from_summary("apps", 16, 47, 8, 10))
    P.append(chart(0, 57, 14, 9, "Connections", [
        ("By protocol", "n", "stack", [("asus_router_conntrack_entries_by_protocol", "{family} {protocol}")]),
        ("TCP states", "n", "stack", [("asus_router_conntrack_tcp_entries_by_state", "{state}")]),
        ("Router opens", "rate", "line", [(f"rate(node_netstat_Tcp_ActiveOpens{RI})", "Opened by the router"),
                                          (f"rate(node_netstat_Tcp_PassiveOpens{RI})", "Opened to the router"),
                                          (f"rate(node_netstat_Tcp_OutRsts{RI})", "Resets sent")]),
        ("Retransmits", "pct", "line", [(f"rate(node_netstat_Tcp_RetransSegs{RI}) / rate(node_netstat_Tcp_OutSegs{RI})", "Router TCP")]),
        ("Stack errors", "pps", "line", [(f"rate(node_netstat_{m}{RI})", lg) for m, lg in (
            ("Tcp_InErrs", "TCP bad segments"), ("Udp_InErrors", "UDP errors"), ("Udp_NoPorts", "UDP to closed port"),
            ("Udp_RcvbufErrors", "UDP buffer full"), ("Icmp_InErrors", "ICMP errors"))]),
    ], meta="connection tracking table"))
    P.append(top(14, 57, 10, 9, "Connections by device", ov("Connections Monitoring", "Connections by Client"), "name",
                 meta="open now", icon="dev"))
    ifn = {"eth0": "Internet (eth0)", "eth1": "Wired switch (eth1)", "br0": "Main network (br0)", "br57": "Guest / IoT (br57)",
           "wl0": "Wi-Fi 2.4 GHz (wl0.*)", "wl1": "Wi-Fi 5 GHz (wl1.*)", "wl2": "Wi-Fi 6 GHz (wl2.*)"}
    # Each radio's traffic runs on its SSID interfaces (wl1.1, wl1.2...); the bare wl0/wl1/wl2 carry almost none
    # (0 B received in 24 h). Sum every SSID interface into its radio.
    IFV = 'device=~"eth0|eth1|br0|br57|wl[0-2](\\\\.[0-9]+)?"'
    # label r = the radio for SSID interfaces, the device itself otherwise; sum by r, then name it device again
    # (a direct label_replace on device would leave wl1.1 and wl1.2 with the same labels: a query error).
    vif = lambda e: ('sum by (device) (label_replace(sum by (r) (label_replace(label_replace('
                     f'{e}, "r", "$1", "device", "(.*)"), "r", "$1", "device", "(wl[0-2])\\\\..*")), "device", "$1", "r", "(.*)"))')
    nb = lambda m, w: vif(f"rate(node_network_{m}_bytes_total{{{IFV}}}[{w}])") + " * 8"
    P.append(table(0, 66, 24, 12, "Interfaces", "device", [
        ("In now", nb("receive", "3m"), {"f": "bps", "w": "110px"}),
        ("Out now", nb("transmit", "3m"), {"f": "bps", "w": "110px"}),
        ("Received", vif("increase(node_network_receive_bytes_total{" + IFV + "}[$__range])"),
         {"f": "bytes", "bar": True, "c": DN}),
        ("Sent", vif("increase(node_network_transmit_bytes_total{" + IFV + "}[$__range])"),
         {"f": "bytes", "bar": True, "c": UP}),
        ("Errors · 24 h", "round(" + " + ".join(vif(f"increase(node_network_{m}_total{{{IFV}}}[24h])") for m in (
            "receive_errs", "transmit_errs", "receive_drop", "transmit_drop")) + ")", {"f": "n", "warn": 100, "crit": 10000, "w": "112px"}),
        ("Multicast", vif(f"rate(node_network_receive_multicast_total{{{IFV}}}[5m])"), {"f": "pps", "w": "90px"}),
    ], meta="received and sent in the selected period · errors include drops", nh="Interface", map=ifn, order=list(ifn)))
    # New cards last (ids stay): what changed under the header; each device against its own usual, under the usage
    # table (ASUS Traffic Analyzer counters: 24 h and 7 d windows of app_sum.db).
    P.append(changes(0, 5.5, 24, 2, ["outages", "loss", "latency", "wan_spike", "dev_spike"]))
    d24 = 'sum by (name) (asus_router_client_app_history_bytes{window="24h"})'
    d7 = '(sum by (name) (asus_router_client_app_history_bytes{window="7d"}) / 7)'
    mo = 'sum by (name) (asus_router_client_month_bytes{period="current"})'
    P.append(table(0, 50, 24, 10, "Usage against each device's normal", "name", [
        ("Last 24 h", d24, {"f": "bytes", "bar": True, "c": DN}),
        ("Daily average · 7 d", d7, {"f": "bytes", "w": "130px"}),
        ("Against normal", f"{d24} / ({d7} > 0)", {"f": "x", "warn": 2, "crit": 4, "w": "120px"}),
        ("This month", mo, {"f": "bytes", "w": "110px"}),
        ("Projected month", f"{mo} / scalar(max(asus_router_wan_month_elapsed_ratio > 0.02))", {"f": "bytes", "w": "130px"}),
    ], meta="{count} devices · 2× and more is highlighted · projection at this month's pace", icon="dev"))
    # v16 (2026-12-15): the user gave "What changed" one more row.
    return relayout(P, {"Internet quality": dict(h=9), "quality": dict(h=9), "What changed": dict(h=3)})


PIHOLE_CACHE = ('max(pihole_upstream_queries{upstream="cache"}) / sum(pihole_upstream_queries)')
UPSTREAM_NAMES = {"cache": "Cache", "blocklist": "Blocked", "other": "Other", "127.0.0.1": "Forwarded · DoT (stubby)",
                  "127.0.0.1#5453": "Forwarded · DoT (stubby)"}


ANSWER_NAMES = {"blocked": "Blocked", "cache": "From cache", "forwarded": "Forwarded (DoT)", "other": "Other"}
ANSWER_COLORS = {"Blocked": BLOCKED, "From cache": XP[2], "Forwarded (DoT)": XP[0], "Other": "#6f7378",
                 "Cache": XP[2], "Forwarded · DoT (stubby)": XP[0]}


# The router itself asks Pi-hole too (Pi-hole's own lookups come from "::", the router's from its LAN address): it
# is not a device of the network, so the Pi-hole page leaves it out of every per-device number.
ROUTER_IPS = r"::|::1|127\\..*|10\\.0\\.0\\.[23]|192\\.168\\.52\\.1|192\\.168\\.15\\.2"


def no_router(P):
    def fix(e):
        return re.sub(r"(asus_router_pihole_client_\w+)(\{([^}]*)\})?",
                      lambda m: f'{m.group(1)}{{{(m.group(3) + ", ") if m.group(3) else ""}client_ip!~"{ROUTER_IPS}"}}', e)
    for p in P:
        for t in p.get("targets", []):
            if "expr" in t:
                t["expr"] = fix(t["expr"])
    return P


def pihole():
    # Layout from the user's save v18 (2026-12-14): devices table first, top lists next, activity charts last.
    P = [tabs("asus-net-pihole")]
    P.append(health(0, 2, 24, 5, "Pi-hole DNS filter", "shield", "Protected", okd="Filtering on · {DB:k} domains on {GL:n} lists · "
                    "encrypted upstream (DoT)",
                    warn="Needs attention", bad="DNS filtering at risk", main=[
        ("Queries · 24 h", {"Q": "max(pihole_dns_queries_total)", "Q5": "sum(asus_router_pihole_queries_5m)"},
         dict(f="k", d="{Q5:n} in the last 5 min", sp="sum(asus_router_pihole_client_queries_5m)")),
        ("Blocked · 24 h", {"BP": "max(pihole_ads_percentage) / 100", "BL": "max(pihole_ads_blocked_total)"},
         dict(f="pct", c=BLOCKED, d="{BL:k} queries stopped", ring=True)),
        ("Answered from cache", {"CA": PIHOLE_CACHE, "CC": "max(pihole_queries_cached)"},
         dict(f="pct", c=XP[2], d="{CC:k} with no upstream trip", ring=True)),
        ("Upstream reply", {"FR": "max(asus_router_pihole_forward_reply_seconds_5m)", "FW": "max(pihole_queries_forwarded)"},
         dict(f="ms", warn=0.25, crit=0.8, d="{FW:k} forwarded · last 5 min",
              sp='max(pihole_upstream_response_time_seconds{upstream!~"blocklist|cache|other"})')),
        ("Devices asking", {"DV": "count(count by (name) (asus_router_pihole_client_queries_24h > 0))",
                            "UD": "max(pihole_unique_domains)"},
         dict(f="n", d="{UD:k} different domains")),
    ], checks=[
        ("Filtering", {"EN": "max(pihole_blocking_enabled)"}, dict(f="state", good=1, ok="On", bad="Off")),
        ("DNS engine (FTL)", {"FT": 'max(asus_router_service_up{service="pihole-FTL"})'}, dict(f="state", good=1, ok="Running", bad="Stopped")),
        ("Exporter / API", {"PE": "max(pihole_exporter_scrape_success)"}, dict(f="state", good=1, ok="Answering", bad="Failing")),
        ("List update", {"GS": "max(asus_router_pihole_gravity_last_run_status)"}, dict(f="state", good=1, ok="OK", bad="Failed")),
        ("Lists updated", {"LA": "time() - max(asus_router_pihole_gravity_updated_timestamp_seconds)"},
         dict(f="ago", warn=8 * 86400, crit=15 * 86400)),
        ("Blocklist domains", {"DB": "max(pihole_domains_blocked)", "GL": "max(pihole_gravity_lists_total)"}, dict(f="k")),
        ("Allow / deny rules", {"AL": "max(pihole_domains_allow_total) + max(pihole_domains_deny_total)"}, dict(f="n")),
        # pihole_system_cpu_usage_percent is the whole router's CPU, not Pi-hole's: use the pihole-FTL process.
        ("Pi-hole CPU · 5 min", {"PC": 'sum(rate(asus_router_process_cpu_seconds_total{process="pihole-FTL"}[5m]))'},
         dict(f="pct", warn=0.5, crit=0.8)),
        ("DNSSEC", {"DS": "max(asus_router_pihole_dnssec_enabled)"}, dict(f="state", good=1, ok="Validating", bad="Off")),
        ("DNS failover", {"FO": "max(asus_router_dns_failover_active)"}, dict(f="state", good=0, ok="Standby", bad="Active")),
        ("Version", {"PV": "max by (core, ftl, web) (pihole_version_info)"}, dict(f="label", label="ftl")),
        ("Uptime", {"PU": "max(pihole_system_uptime_seconds)"}, dict(f="days")),
    ]))
    a5 = "sum by (answer) (asus_router_pihole_queries_5m)"
    P.append(chart(0, 27, 16, 11, "DNS activity", [
        ("How it was answered", "n", "stack", [(a5, "{answer}")], {"map": ANSWER_NAMES, "cmap": ANSWER_COLORS}),
        ("Blocked share", "pct", "line", [('sum(asus_router_pihole_queries_5m{answer="blocked"}) / sum(asus_router_pihole_queries_5m)',
                                           "Blocked", {"c": BLOCKED})], {"max": "auto"}),
        ("Upstream reply", "s", "line", [("max(asus_router_pihole_forward_reply_seconds_5m)", "DoT upstream (mean)")], {"clip": 0.98}),
        ("By device", "n", "stack", [("topk(6, sum by (name) (asus_router_pihole_client_queries_5m))", "{name}")]),
    ], meta="queries in each 5-minute window"))
    P.append(scard(16, 27, 8, 11, [
        T("max by (upstream) (pihole_upstream_queries) > 0", "A", True),
        T("max by (type) (pihole_query_type) > 0", "B", True),
        T("max by (type) (pihole_reply_type) > 0", "C", True)], {
        "card": "mix", "title": "Anatomy of the queries", "meta": "last 24 h", "groups": [
            {"t": "How they were answered", "ref": "A", "key": "upstream", "names": UPSTREAM_NAMES, "u": "queries",
             "order": ["Cache", "Forwarded · DoT (stubby)", "Blocked"], "cmap": ANSWER_COLORS},
            {"t": "What was asked", "ref": "B", "key": "type", "u": "queries"},
            {"t": "What came back", "ref": "C", "key": "type", "u": "replies"}]}))
    P.append(scard(0, 7, 24, 11, [
        T("sum by (name, status) (asus_router_pihole_client_queries_24h)", "A", True),
        # every top domain and every top blocked domain per device: the card subtracts one from the other to show
        # the most asked domain that Pi-hole let through (the plain top was mostly the blocked one again)
        T("max by (name, domain) (asus_router_pihole_client_domain_queries_24h)", "B", True),
        T("max by (name, domain) (asus_router_pihole_client_blocked_domain_queries_24h)", "C", True)],
        {"card": "dnsclients"}))
    P.append(top(0, 18, 8, 9, "Top domains", "topk(10, max by (domain) (pihole_top_queries))", "domain", meta="whole network · 24 h"))
    P.append(top(8, 18, 8, 9, "Top blocked", "topk(10, max by (domain) (pihole_top_ads))", "domain", meta="whole network · 24 h",
                 c=BLOCKED))
    # New cards last (ids stay): what changed under the header; busiest 5 minutes per device beside the top lists.
    P.append(changes(0, 6.5, 24, 2, ["failover", "failover_24h", "flood", "dns_spike", "blocked_up"]))
    P.append(top(16, 18, 8, 9, "Query peaks", "topk(10, max by (name) (max_over_time(asus_router_pihole_client_queries_5m[$__range])))",
                 "name", meta="busiest 5 minutes per device · flood alert at 1,200", icon="dev", c=XP[3]))
    # Pi-hole's own databases (collector source pihole_insights, 24 h, refreshed every 5 min): DNSSEC outcome and
    # upstream speed, the slowest answers, failed lookups per device, the lists doing the blocking, Pi-hole's messages.
    P.append(scard(0, 38, 8, 10, [
        T("max by (result) (asus_router_pihole_dnssec_queries_24h)", "A", True),
        T("max by (le) (asus_router_pihole_upstream_reply_24h)", "B", True)], {
        "card": "mix", "title": "DNS quality · 24 h", "meta": "Pi-hole query log", "groups": [
            {"t": "DNSSEC check", "ref": "A", "key": "result", "u": "queries", "names": DNSSEC_NAMES,
             "order": list(DNSSEC_NAMES.values()), "cmap": DNSSEC_COLORS},
            {"t": "Upstream reply time (DoT)", "ref": "B", "key": "le", "u": "forwarded",
             "order": REPLY_ORDER, "cmap": dict(zip(REPLY_ORDER, REPLY_COLORS))}]}))
    P.append(top(8, 38, 8, 10, "Slowest answers", "topk(8, max by (domain) (asus_router_pihole_slow_domain_reply_seconds_24h))",
                 "domain", f="s", meta="average upstream reply · 3+ queries · 24 h", c=XP[3]))
    P.append(top(16, 38, 8, 10, "Failed lookups by device", "topk(10, max by (name) (asus_router_pihole_client_nxdomain_24h))",
                 "name", meta="NXDOMAIN (name does not exist) · 24 h", icon="dev", c=XP[4],
                 empty="No failed lookups in 24 h"))
    P.append(table(0, 48, 14, 9, "Block lists", "list", [
        ("Domains", "max by (list) (asus_router_pihole_adlist_domains)", {"f": "k", "w": "90px"}),
        ("Blocked · 24 h", "max by (list) (asus_router_pihole_list_blocked_24h)", {"f": "k", "bar": True, "c": BLOCKED}),
        ("Updated", "time() - max by (list) (asus_router_pihole_adlist_updated_timestamp_seconds)",
         {"f": "ago", "warn": 8 * 86400, "crit": 15 * 86400, "w": "100px"}),
        ("Last download", "max by (list, status) (asus_router_pihole_adlist_domains)", {"lab": "status", "w": "150px"}),
    ], meta="which list does the blocking · your own rules included", nh="List", sort=1))
    P.append(scard(14, 48, 10, 9, [T("max by (id, type, text) (asus_router_pihole_message_timestamp_seconds)", "A", True)],
                   {"card": "pimsg"}))
    return relayout(no_router(P), {})


DNSSEC_NAMES = {"secure": "Signed and valid", "insecure": "Not signed", "bogus": "Signature failed",
                "abandoned": "Check abandoned", "truncated": "Truncated", "unknown": "Not checked (cache, blocked)"}
DNSSEC_COLORS = {"Signed and valid": "#0aac23", "Not signed": "#6f7378", "Signature failed": "#f04a4a",
                 "Check abandoned": "#d28e05", "Truncated": "#e24d8b", "Not checked (cache, blocked)": "#3f4349"}
REPLY_ORDER = ["under 10 ms", "10-25 ms", "25-50 ms", "50-100 ms", "100-250 ms", "over 250 ms"]
REPLY_COLORS = ["#0aac23", "#39c45b", "#338ced", "#9887ef", "#d28e05", "#e76624"]


def router():
    P = [tabs("asus-net-router")]
    P.append(health(0, 2, 24, 5, "Router · RT-BE92U", "chip", "Running smoothly", warn="Needs attention", bad="Under stress",
                    okd="Firmware {RI:l_firmware} · kernel {UN:l_release} · up {UP:days}", extra={
                        "RI": "max by (model, firmware) (asus_router_info)", "UN": "max by (release, machine) (node_uname_info)"}, main=[
        ("CPU", {"CP": '1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))', "LD": "max(node_load1)"},
         dict(f="pct", warn=0.7, crit=0.9, d="load {LD:dec} (1 min)", sp='1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))')),
        ("Memory", {"ME": "1 - max(node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)",
                    "MA": "max(node_memory_MemAvailable_bytes)"},
         dict(f="pct", warn=0.85, crit=0.95, d="{MA:bytes} available", ring=True)),
        ("Processor temp.", {"TP": "max(node_thermal_zone_temp)", "WT": "max(asus_router_wifi_radio_temperature_celsius)"},
         dict(f="c", warn=80, crit=90, d="Wi-Fi radios {WT:c}", sp="max(node_thermal_zone_temp)")),
        ("Connection table", {"CT": "max(asus_router_conntrack_entries / asus_router_conntrack_limit)",
                              "CE": "max(asus_router_conntrack_entries)", "CL": "max(asus_router_conntrack_limit)"},
         dict(f="pct", warn=0.6, crit=0.85, d="{CE:k} of {CL:k} entries", sp="max(asus_router_conntrack_entries)")),
        ("Uptime", {"UP": "max(asus_router_uptime_seconds)",
                    "RB": "sum(increase(asus_router_boots_total[30d])) or vector(0)"},
         dict(f="days", d="{RB:n} reboots in 30 days")),
    ], checks=[
        ("Swap in use", {"SW": "1 - max(node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes)"}, dict(f="pct", warn=0.5, crit=0.8)),
        ("Collector sources failing", {"CF": "count(asus_router_collector_source_up == 0) or vector(0)"},
         dict(f="n", warn=1, crit=6)),
        ("Scrape targets", {"TU": "sum(up) / count(up)"}, dict(f="pct", warn=0.99, crit=0.8, low=True)),
        ("HW acceleration", {"HW": "min(asus_router_hw_acceleration_enabled)"}, dict(f="state", good=1, ok="On", bad="Off")),
        ("Firewall", {"FW": "max(asus_router_firewall_enabled)"}, dict(f="state", good=1, ok="On", bad="Off")),
        ("Dropped · 24 h", {"FD": "sum(increase(asus_router_firewall_dropped_packets_total[24h]))"}, dict(f="k")),
        ("Firewall rules", {"FR": "sum(asus_router_firewall_rules)"}, dict(f="n")),
        ("IPv4 routes", {"RT": "sum(asus_router_ipv4_routes)"}, dict(f="n")),
        ("Firmware built", {"FB": "max(asus_router_firmware_build_timestamp_seconds)"}, dict(f="date")),
        ("Last boot", {"BT": "time() - max(node_boot_time_seconds)"}, dict(f="ago")),
    ]))
    ncpu = "scalar(count(count by (cpu) (node_cpu_seconds_total)))"
    P.append(chart(0, 10, 16, 10, "Processor", [
        ("By kind", "pct", "stack", [(f'sum by (mode) (rate(node_cpu_seconds_total{{mode!="idle"}}{RI})) / {ncpu}', "{mode}")],
         {"map": {"user": "Programs", "system": "Kernel", "softirq": "Network and interrupts", "irq": "Hardware interrupts",
                  "iowait": "Waiting for disk", "nice": "Low priority", "steal": "Stolen"},
          "cmap": {"Programs": XP[0], "Kernel": XP[1], "Network and interrupts": XP[2], "Waiting for disk": XP[3],
                   "Hardware interrupts": XP[4], "Low priority": XP[6], "Stolen": GREY}}),
        ("Per core", "pct", "line", [(f'1 - rate(node_cpu_seconds_total{{mode="idle"}}{RI})', "Core {cpu}")], {"max": 1}),
        ("Load", "n", "line", [("node_load1", "1 min"), ("node_load5", "5 min"), ("node_load15", "15 min")]),
        ("Processes", "n", "line", [("node_procs_running", "Running"), ("node_procs_blocked", "Waiting for I/O")]),
        ("Interrupts", "rate", "line", [(f"rate(node_context_switches_total{RI})", "Context switches"),
                                        (f"rate(node_intr_total{RI})", "Interrupts")]),
    ], meta="4 cores · aarch64"))
    P.append(chart(0, 20, 16, 10, "Memory", [
        ("Usage", "bytes", "stack", [("node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes", "In use"),
                                     ("node_memory_MemAvailable_bytes", "Available", {"c": GREY})]),
        ("Breakdown", "bytes", "line", [("node_memory_Cached_bytes", "Cached"), ("node_memory_Buffers_bytes", "Buffers"),
                                        ("node_memory_Slab_bytes", "Kernel slab"), ("node_memory_MemFree_bytes", "Free")]),
        ("Monitoring stack", "bytes", "line", [(
            'asus_router_process_pss_bytes{process=~"grafana|prometheus|pihole-FTL|node_exporter|pihole-exporter.*|asus_.*"}', "{process}")]),
        ("Swap", "bytes", "area", [("node_memory_SwapTotal_bytes - node_memory_SwapFree_bytes", "Swap in use")]),
    ], meta="RAM 1 GB"))
    P.append(top(16, 20, 8, 10, "Memory by process", "sort_desc(max by (process) (asus_router_process_pss_bytes))", "process",
                 f="bytes", meta="{total} in the biggest processes"))
    P.append(chart(16, 10, 8, 10, "Temperatures", [
        ("Now", "c", "line", [("max(node_thermal_zone_temp)", "Processor", {"c": XP[2]}),
                              ("asus_router_wifi_radio_temperature_celsius", "Radio {band}")],
         {"min": "auto", "max": "auto", "cmap": {f"Radio {b}": c for b, c in BANDC.items()}}),
    ], meta="processor and Wi-Fi radios"))
    P.append(chart(0, 30, 12, 9, "Firewall", [
        ("Drops per hour", "n", "stackbars", [("sum by (chain) (increase(asus_router_firewall_dropped_packets_total[1h]))", "{chain}")],
         {"i": "1h"}),
        ("Drop rate", "pps", "line", [(f"sum by (chain) (rate(asus_router_firewall_dropped_packets_total{RI}))", "{chain}")]),
    ], meta="packets dropped by iptables chain"))
    P.append(scard(0, 39, 12, 9, [T("max by (service) (asus_router_service_up)", "A", True),
                                   T("max by (job) (up)", "B", True)], {"card": "services", "cols": 4}))
    P.append(chart(12, 30, 12, 9, "Monitoring", [
        ("Scrape time", "s", "line", [("scrape_duration_seconds", "{job}")], {"clip": 0.9}),
        ("Samples", "n", "line", [("sum by (job) (scrape_samples_scraped)", "{job}")]),
        ("Series", "n", "area", [("prometheus_tsdb_head_series", "Active series")]),
        ("Files and sockets", "n", "line", [("node_filefd_allocated", "Open files"), ("asus_router_sockets_used", "Sockets"),
                                            ("asus_router_tcp_sockets_inuse", "TCP in use"), ("asus_router_tcp_sockets_timewait", "TCP time-wait"),
                                            ("asus_router_udp_sockets_inuse", "UDP in use")]),
    ], meta="Prometheus, exporters and the kernel"))
    P.append(timeline(12, 39, 12, 9, "Collector sources", "asus_router_collector_source_up", "source", onTxt="OK", offTxt="failing",
                      grid=True))
    # New cards last (ids stay): what changed under the header; firmware comparison after services and sources.
    P.append(changes(0, 7.5, 24, 2, ["reboots", "collector", "mem_low", "load_up", "swap_up", "temp_up"]))
    fw = FW_BEFORE_END
    ncpu = "count(count by (cpu) (node_cpu_seconds_total))"   # vector, not scalar(): scalar is NaN at gaps
    cmp_rows = [
        ("Load", "avg_over_time(node_load1[{w}]{at})", "dec", True, "average of the 1-minute load"),
        ("Processor busy", f'1 - avg_over_time(avg(rate(node_cpu_seconds_total{{mode="idle"}}[5m]))[{{w}}:5m]{{at}})', "pct", True,
         "all 4 cores"),
        ("Kernel time", f'avg_over_time((sum(rate(node_cpu_seconds_total{{mode="system"}}[5m])) / {ncpu})[{{w}}:5m]{{at}})', "pct",
         True, "processor time spent in the kernel"),
        ("Kernel memory kept", "avg_over_time(node_memory_SUnreclaim_bytes[{w}]{at})", "bytes", True,
         "slab the kernel cannot give back (SUnreclaim)"),
        ("Memory available", "avg_over_time(node_memory_MemAvailable_bytes[{w}]{at})", "bytes", False,
         "for programs · also SSD tuning, no TrendMicro"),
        ("Swap in use", "avg_over_time((node_memory_SwapTotal_bytes - node_memory_SwapFree_bytes)[{w}:5m]{at})", "bytes", True,
         "memory moved to the SSD"),
    ]
    P.append(compare(0, 8.5, 12, 11, "Firmware before and after", cmp_rows, before=("7d", f" @ {fw}"), after=("2d", ""),
                     a="4.19 kernel · Dec 4–11", b="Now · last 48 h",
                     meta="Firmware {RI2:l_firmware}", extra={"RI2": "max by (firmware) (asus_router_info)"},
                     note="Before: the last 7 days on the previous firmware (kernel 4.19, stable). Now: the last 48 hours. "
                          "Green = better, orange = worse. Memory also changed for other reasons in the same days: the "
                          "TrendMicro engine left with this firmware and the SSD tuning of Dec 14."))
    P.append(chart(12, 8.5, 12, 11, "Since the firmware change", [
        ("Load", "n", "line", [("avg_over_time(node_load1[1h])", "Load (1 h average)", {"c": XP[0]})], {"i": "1h"}),
        ("Kernel memory", "bytes", "line", [("node_memory_SUnreclaim_bytes", "Kept by the kernel", {"c": XP[1]})], {"i": "1h"}),
        ("Kernel time", "pct", "line", [(f'sum(rate(node_cpu_seconds_total{{mode="system"}}[1h])) / {ncpu}', "Kernel", {"c": XP[2]})],
         {"i": "1h"}),
    ], meta="last 14 days · 1-hour points", time_from="14d"))
    # Row order from the user's save v15 (2026-12-14): services and collector sources first, then memory,
    # processor and temperatures, firewall and monitoring last (relayout stacks rows by these y values).
    return relayout(shift(P, 10, -3), {
        "services": dict(y=8), "Collector sources": dict(y=8),
        "Processor": dict(x=0, y=20, w=14, h=11), "Temperatures": dict(x=14, y=20, w=10, h=11),
        "Memory": dict(x=0, w=14, h=11), "Memory by process": dict(x=14, w=10, h=11),
        "Firewall": dict(h=10), "Monitoring": dict(h=10)})


# Firmware comparison (Router page): the previous firmware (kernel 4.19 build, Sep 23) ran until 2026-12-11 23:22 with
# 7 days of uptime; its window is the 7 days ending 2026-12-11 23:00 (-05:00), from node_uname_info history.
FW_BEFORE_END = 1797048000
# SSD tuning (2026-12-14: metrics in RAM, Grafana WAL, read-ahead 128 KB): the day before is the reference, the 24 h
# ending 2026-12-14 00:00 (-05:00): 14.7 GB written and 844 GB read.
SSD_BEFORE_END = 1797224400


def compare(x, y, w, h, title, rows, before, after, a, b, meta="", note="", extra=None):
    """Before/after table (sections.js xCompare). rows: (label, expr template with {w} window and {at}, format,
    lower_is_better, detail); before/after: (window, "@ ts" suffix or "")."""
    targets, cr = dict(extra or {}), []
    for i, (k, e, f, low, d) in enumerate(rows, 1):
        fill = lambda win, at: e.replace("{w}", win).replace("{at}", at)   # not str.format: PromQL has braces
        targets[f"A{i}"] = fill(*before)
        targets[f"B{i}"] = fill(*after)
        cr.append(dict(k=k, ra=f"A{i}", rb=f"B{i}", f=f, low=low, d=d))
    labels = set(extra or {})
    return scard(x, y, w, h, [T(e, r, r in labels) for r, e in targets.items()],
                 {"card": "compare", "title": title, "meta": meta, "a": a, "b": b, "note": note, "rows": cr})


SSD_TBW = 160e12                     # Kingston NV2 500 GB (SNV2S500G) datasheet: 160 TBW
SSD_TBW_NOTE = "Kingston NV2 500 GB: 160 TBW"
SSD_MOUNT = 'mountpoint="/tmp/mnt/asus"'


def storage():
    """What a disk page must answer: is the data safe (SMART explained, backups), will the SSD wear out or fill up
    (endurance, space and what uses it), and how hard it works (activity). Static facts go last."""
    P = [tabs("asus-net-storage")]
    health_q = bs.OV[("Disk Health", "SSD Health")]["targets"][0]["expr"]
    grow = f"-deriv(node_filesystem_avail_bytes{{{SSD_MOUNT}}}[1d]) * 86400"
    # size - free = what files use (du); free - avail = blocks ext4 reserves for root (5 GB here), not files
    used_ssd = f"max(node_filesystem_size_bytes{{{SSD_MOUNT}}} - node_filesystem_free_bytes{{{SSD_MOUNT}}})"
    rsv_ssd = f"max(node_filesystem_free_bytes{{{SSD_MOUNT}}} - node_filesystem_avail_bytes{{{SSD_MOUNT}}})"
    wd7 = 'sum(increase(node_disk_written_bytes_total{device="sda"}[7d])) / 7'
    P.append(health(0, 2, 24, 5, "USB SSD", "disk", "Healthy", warn="Needs attention", bad="Disk problem",
                    okd="{SM:l_model} · {SZ:bytes} · SMART passed · backups on time", extra={
                        "SM": "max by (model, firmware, bridge) (asus_router_usb_smart_info)",
                        "SZ": "max(asus_router_usb_disk_size_bytes)"}, main=[
        ("Wear", {"LU": "max(asus_router_usb_disk_percentage_used)",
                  "SP": "max(asus_router_usb_disk_available_spare_percent)"},
         dict(f="pct100", warn=70, crit=90, d="{SP:pct100} spare blocks", ring=True)),
        ("SSD temperature", {"ST": "max(asus_router_usb_disk_temperature_celsius)"},
         dict(f="c", warn=60, crit=70, d="throttles near 70 °C", sp="max(asus_router_usb_disk_temperature_celsius)")),
        ("Space used", {"DU": f"1 - max(node_filesystem_avail_bytes{{{SSD_MOUNT}}} / node_filesystem_size_bytes{{{SSD_MOUNT}}})",
                        "DF": f"max(node_filesystem_avail_bytes{{{SSD_MOUNT}}})"},
         dict(f="pct", warn=0.8, crit=0.9, d="{DF:bytes} free", ring=True)),
        ("Writes · 24 h", {"W1": 'sum(increase(node_disk_written_bytes_total{device="sda"}[1d]))',
                           "W7": wd7},
         dict(f="bytes", d="7-day average {W7:bytes}/day", sp='rate(node_disk_written_bytes_total{device="sda"}[5m])')),
        ("Last backup", {"NB": 'time() - max(asus_router_backup_last_success_timestamp_seconds{kind="daily"})',
                         "OF": "time() - max(asus_router_backup_offsite_last_success_timestamp_seconds)"},
         dict(f="ago", warn=36 * 3600, crit=72 * 3600, d="copy on the PC {OF:ago}")),
    ], checks=[
        ("SMART overall", {"H": health_q}, dict(f="state", good=0, ok="Passed", bad="Check")),
        ("Critical warnings", {"CW": "max(asus_router_usb_disk_critical_warning)"}, dict(f="state", good=0, ok="None", bad="Active")),
        ("Media errors", {"MD": "max(asus_router_usb_disk_media_errors_total)"}, dict(f="n", warn=1, crit=1)),
        ("Filesystem errors", {"FE": "max(asus_router_usb_fs_errors)"}, dict(f="n", warn=1, crit=1)),
        ("Read-only mounts", {"RO2": f"max(node_filesystem_readonly{{{SSD_MOUNT}}})"}, dict(f="state", good=0, ok="No", bad="Yes")),
        ("Days until full", {"DL": f"max(node_filesystem_avail_bytes{{{SSD_MOUNT}}}) / clamp_min(max({grow}), 1) * 86400"},
         dict(f="days", warn=60 * 86400, crit=14 * 86400, low=True, cap=10 * 365 * 86400, capTxt="Not filling")),
        ("Swap in use", {"SWU": "1 - max(node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes)"}, dict(f="pct", warn=0.5, crit=0.8)),
        ("NVRAM used", {"NV": "max(asus_router_nvram_used_bytes / (asus_router_nvram_used_bytes + asus_router_nvram_free_bytes))"},
         dict(f="pct", warn=0.8, crit=0.9)),
        ("Entware logs", {"EL2": "max(asus_router_entware_log_bytes)"}, dict(f="bytes", warn=200e6, crit=1e9)),
        ("Entware updates", {"EU": "max(asus_router_entware_upgradable_packages)"}, dict(f="n")),
    ]))

    # ---- SMART explained (Scrutiny-style) + endurance
    ident = [
        ("Drive", {"I1": "max by (model) (asus_router_usb_smart_info)"}, dict(f="label", label="model", d="NVMe · firmware {I2:l_firmware}")),
        ("Enclosure", {"I3": "max by (vendor, model) (asus_router_usb_disk_info)"}, dict(f="label", label="vendor", d="{I3:l_model} · USB bridge {I2:l_bridge}")),
        ("Capacity", {"I4": "max(asus_router_usb_disk_size_bytes)"}, dict(f="bytes")),
        ("Powered on", {"I5": "max(asus_router_usb_disk_power_on_hours) * 3600"}, dict(f="days", d="{I6:n} power cycles")),
        ("Lifetime I/O", {"I7": "max(asus_router_usb_disk_written_bytes_total)"}, dict(f="bytes", d="written · {I8:bytes} read")),
    ]
    rows = [
        ("Critical warning", {"R1": "max(asus_router_usb_disk_critical_warning)"},
         dict(f="state", good=0, ok="None", bad="Active", d="the drive's own alarm: spare, temperature, read-only, backup power", n="normal: none")),
        ("Available spare", {"R2": "max(asus_router_usb_disk_available_spare_percent)"},
         dict(f="pct100", warn=20, crit=10, low=True, d="reserve blocks that replace worn ones", n="fails below {R3:pct100}")),
        ("Wear (percentage used)", {"R4": "max(asus_router_usb_disk_percentage_used)"},
         dict(f="pct100", warn=70, crit=90, d="vendor estimate of rated life consumed", n="replace near 100 %")),
        ("Media and data errors", {"R5": "max(asus_router_usb_disk_media_errors_total)"},
         dict(f="n", warn=1, crit=1, d="data the drive could not read back correctly", n="normal: 0")),
        ("Time above warning temp.", {"R6": "max(asus_router_usb_disk_warning_temperature_minutes_total)"},
         dict(f="n", warn=60, crit=600, d="minutes spent too hot in its whole life", n="normal: 0 min")),
        ("Unsafe shutdowns", {"R7": "max(asus_router_usb_disk_unsafe_shutdowns_total)"},
         dict(f="n", d="power lost without notice · +4 at every router boot here", n="information")),
        ("Error log entries", {"R8": "max(asus_router_usb_disk_error_log_entries_total)"},
         dict(f="k", d="mostly commands the USB bridge does not support", n="information")),
    ]
    tg = {}
    extra_t = {"I2": "max by (firmware, bridge) (asus_router_usb_smart_info)", "I6": "max(asus_router_usb_disk_power_cycles_total)",
               "I8": "max(asus_router_usb_disk_read_bytes_total)", "R3": "max(asus_router_usb_disk_available_spare_threshold_percent)"}
    cfg = {"card": "explain", "title": "Drive health · SMART", "meta": "NVMe health log read through the USB bridge",
           "id": _refs(ident, tg), "rows": _refs(rows, tg)}
    tg.update(extra_t)
    labels = {"I1", "I2", "I3"}                     # label lookups need the table format
    P.append(scard(0, 7, 15, 11, [T(e, r, r in labels) for r, e in tg.items()], cfg))
    P.append(scard(15, 7, 9, 11, [
        # Pace: the 7-day average once 7 days have passed since the SSD tuning; until then the last 24 h (the older
        # days would still count the pre-tuning writes and make the drive look 4x shorter-lived).
        T("max(asus_router_usb_disk_written_bytes_total)", "EW"),
        T(f"({wd7} and on() (vector(time()) > {SSD_BEFORE_END + 7 * 86400})) or "
          'sum(increase(node_disk_written_bytes_total{device="sda"}[1d]))', "ED"),
        T("max(asus_router_usb_disk_percentage_used)", "EU"), T("max(asus_router_usb_disk_read_bytes_total)", "ER")],
        {"card": "endure", "title": "Endurance", "meta": "how long the flash will last", "tbw": SSD_TBW,
         "tbwNote": f"rated ({SSD_TBW_NOTE})", "paceFrom": SSD_BEFORE_END + 7 * 86400}))

    # ---- what fills the disk + backups
    P.append(scard(0, 18, 14, 9, [
        T(f"max(node_filesystem_size_bytes{{{SSD_MOUNT}}})", "SZ"), T(used_ssd, "SU"), T(rsv_ssd, "RV"),
        T("max(prometheus_tsdb_storage_blocks_bytes + prometheus_tsdb_wal_storage_size_bytes)", "P1"),
        T("max(node_memory_SwapTotal_bytes)", "P2"),
        T("sum(asus_router_backup_kept_bytes)", "P3"),
        T("max(pihole_database_size_bytes)", "P4"),
        T("max(asus_router_entware_log_bytes)", "P5"),
        T('max(node_filesystem_size_bytes{mountpoint="/jffs"} - node_filesystem_avail_bytes{mountpoint="/jffs"})', "J1"),
        T('max(node_filesystem_size_bytes{mountpoint="/jffs"})', "J2"),
        T("max(asus_router_nvram_used_bytes)", "N1"),
        T("max(asus_router_nvram_used_bytes + asus_router_nvram_free_bytes)", "N2")],
        {"card": "space", "title": "What uses the SSD", "meta": "by component, now",
         "parts": [{"n": "Swap file", "note": "memory overflow for the router", "ref": "P2", "c": "#9887ef"},
                   {"n": "Backups kept", "note": "nightly archives and weekly images", "ref": "P3", "c": "#00a888"},
                   {"n": "Metrics history", "note": "Prometheus, 31 days", "ref": "P1", "c": "#338ced"},
                   {"n": "Pi-hole query log", "note": "pihole-FTL.db", "ref": "P4", "c": "#e24d8b"},
                   {"n": "Logs", "note": "Entware services", "ref": "P5", "c": "#d28e05"}],
         "other": "Apps and the rest", "otherNote": "Entware programs, Grafana, settings",
         "flashTitle": "Router internal flash",
         "flash": [{"n": "JFFS", "note": "scripts and add-ons", "used": "J1", "size": "J2"},
                   {"n": "NVRAM", "note": "router settings", "used": "N1", "size": "N2"}]}))
    P.append(scard(14, 18, 10, 9, [
        T('max(asus_router_backup_last_success_timestamp_seconds{kind="daily"})', "B1"),
        T('max(asus_router_backup_last_status{kind="daily"})', "B2"), T('max(asus_router_backup_last_size_bytes{kind="daily"})', "B3"),
        T('max(asus_router_backup_last_duration_seconds{kind="daily"})', "B4"), T('max(asus_router_backup_archives{kind="daily"})', "B5"),
        T('max(asus_router_backup_kept_bytes{kind="daily"})', "B6"),
        T('max(asus_router_backup_last_success_timestamp_seconds{kind="system"})', "C1"),
        T('max(asus_router_backup_last_status{kind="system"})', "C2"), T('max(asus_router_backup_last_size_bytes{kind="system"})', "C3"),
        T('max(asus_router_backup_last_duration_seconds{kind="system"})', "C4"), T('max(asus_router_backup_archives{kind="system"})', "C5"),
        T('max(asus_router_backup_kept_bytes{kind="system"})', "C6"),
        T("max(asus_router_backup_offsite_last_success_timestamp_seconds)", "O1"),
        T("max(asus_router_backup_offsite_last_status)", "O2"), T("sum(asus_router_backup_offsite_archives)", "O5"),
        T("max(asus_router_backup_offsite_bytes)", "O6")],
        {"card": "backups", "title": "Backups",
         "jobs": [{"n": "Nightly settings backup", "s": "every night at 00:00", "last": "B1", "status": "B2", "size": "B3", "dur": "B4",
                   "cnt": "B5", "kept": "B6", "cntTxt": "nights kept", "warn": 30 * 3600, "crit": 50 * 3600},
                  {"n": "Weekly system image", "s": "every Sunday", "last": "C1", "status": "C2", "size": "C3", "dur": "C4",
                   "cnt": "C5", "kept": "C6", "cntTxt": "images kept", "warn": 8 * 86400, "crit": 15 * 86400},
                  {"n": "Copy to the PC", "s": "daily 01:30, when the PC is on", "last": "O1", "status": "O2",
                   "cnt": "O5", "kept": "O6", "cntTxt": "archives on the PC", "warn": 3 * 86400, "crit": 8 * 86400}],
         "foot": "Archives hold passwords: the router folder and the PC folder are readable only by their owner."}))

    sda = '{device="sda"}'
    P.append(chart(0, 27, 16, 9, "Disk activity", [
        ("Throughput", "Bps", "area", [(f"rate(node_disk_written_bytes_total{sda}{RI})", "Write", {"c": UP}),
                                       (f"rate(node_disk_read_bytes_total{sda}{RI})", "Read", {"c": DN})]),
        ("Operations", "rate", "area", [(f"rate(node_disk_writes_completed_total{sda}{RI})", "Writes", {"c": UP}),
                                        (f"rate(node_disk_reads_completed_total{sda}{RI})", "Reads", {"c": DN})]),
        ("Latency", "s", "line", [
            (f"rate(node_disk_write_time_seconds_total{sda}{RI}) / rate(node_disk_writes_completed_total{sda}{RI})", "Write", {"c": UP}),
            (f"rate(node_disk_read_time_seconds_total{sda}{RI}) / rate(node_disk_reads_completed_total{sda}{RI})", "Read", {"c": DN})],
         {"clip": 0.98}),
        ("Busy", "pct", "line", [(f"rate(node_disk_io_time_seconds_total{sda}{RI})", "Disk busy"),
                                 (f'sum(rate(node_cpu_seconds_total{{mode="iowait"}}{RI})) / {"scalar(count(count by (cpu) (node_cpu_seconds_total)))"}',
                                  "CPU waiting for disk")]),
        ("Request size", "bytes", "line", [
            (f"rate(node_disk_written_bytes_total{sda}{RI}) / rate(node_disk_writes_completed_total{sda}{RI})", "Write", {"c": UP}),
            (f"rate(node_disk_read_bytes_total{sda}{RI}) / rate(node_disk_reads_completed_total{sda}{RI})", "Read", {"c": DN})]),
    ], meta="USB SSD · sda"))
    wr = f"sum(increase(node_disk_written_bytes_total{sda}[1d]))"
    P.append(chart(16, 27, 8, 9, "Writes per day", [
        ("Per day", "bytes", "bars", [(wr, "Written", {"c": UP})], {"i": "1d", "avg": True}),
    ], meta="last 30 days", time_from="30d", stats=[
        ("Last 24 hours", {"W1": wr}, dict(f="bytes")),
        ("Last 7 days", {"W7": f"sum(increase(node_disk_written_bytes_total{sda}[7d]))"}, dict(f="bytes")),
        ("Average per day", {"WA": f"sum(increase(node_disk_written_bytes_total{sda}[30d])) / 30"}, dict(f="bytes", d="last 30 days")),
    ]))
    P.append(chart(0, 36, 12, 8, "SSD temperature", [
        ("Temperature", "c", "line", [("max(asus_router_usb_disk_temperature_celsius)", "Composite", {"c": DN}),
                                      ("max by (sensor) (asus_router_usb_disk_sensor_temperature_celsius)", "Sensor {sensor}", {"c": GREY})],
         {"min": "auto", "max": "auto", "ref": [{"v": 70, "n": "Warning"}]}),
    ], meta="composite sensor is the one the drive judges"))
    P.append(chart(12, 36, 12, 8, "Space over time", [
        ("SSD used", "bytes", "area", [(f"max(node_filesystem_size_bytes{{{SSD_MOUNT}}} - node_filesystem_avail_bytes{{{SSD_MOUNT}}})", "Used")]),
        ("Prometheus", "bytes", "area", [("max(prometheus_tsdb_storage_blocks_bytes + prometheus_tsdb_wal_storage_size_bytes)", "Prometheus data")]),
        ("Pi-hole database", "bytes", "area", [("max(pihole_database_size_bytes)", "pihole-FTL.db")]),
    ], meta="what fills the SSD"))
    fsel = 'fstype!~"tmpfs"'
    P.append(scard(0, 44, 24, 6, [
        T(f"max by (mountpoint, fstype, device) (node_filesystem_size_bytes{{{fsel}}})", "S", True),
        T(f"max by (mountpoint) (node_filesystem_avail_bytes{{{fsel}}})", "A", True),
        T(f"max by (mountpoint) (node_filesystem_files{{{fsel}}})", "F", True),
        T(f"max by (mountpoint) (node_filesystem_files_free{{{fsel}}})", "FF", True),
        T(f"max by (mountpoint) (node_filesystem_readonly{{{fsel}}})", "RO", True)],
        {"card": "fs"}))
    # New cards last (ids stay): what changed under the header; the tuning comparison and power losses after the
    # filesystems table.
    P.append(changes(0, 6.5, 24, 2, ["ssd_writes", "ssd_reads", "unsafe"]))
    io = lambda m: f'sum(increase(node_disk_{m}_bytes_total{{device="sda"}}[{{w}}]{{at}}))'
    ncpu = "count(count by (cpu) (node_cpu_seconds_total))"   # vector, not scalar(): scalar is NaN at gaps
    P.append(compare(0, 26.7, 14, 10, "SSD before and after the tuning", [
        ("Written per day", io("written"), "bytes", True, "flash wear comes from writes"),
        ("Read per day", io("read"), "bytes", True, "mostly memory refaults before the tuning"),
        ("Disk busy", 'avg_over_time(rate(node_disk_io_time_seconds_total{device="sda"}[5m])[{w}:5m]{at})', "pct", True,
         "share of time the SSD is working"),
        ("CPU waiting for disk", f'avg_over_time((sum(rate(node_cpu_seconds_total{{mode="iowait"}}[5m])) / {ncpu})[{{w}}:5m]{{at}})',
         "pct", True, "iowait, all cores"),
        ("Rated life used per year", io("written") + f" * 365 / {SSD_TBW:.0f}", "pct", True, f"at this pace · {SSD_TBW_NOTE}"),
    ], before=("1d", f" @ {SSD_BEFORE_END}"), after=("1d", ""), a="Dec 13 · before", b="Last 24 h",
        note="Tuning of 2026-12-14: metrics file in RAM, Grafana database in WAL mode, read-ahead 128 KB."))
    us = "max(asus_router_usb_disk_unsafe_shutdowns_total)"
    P.append(chart(14, 26.7, 10, 10, "Power losses", [
        ("Per day", "n", "stackbars", [(f"{us} - max(asus_router_usb_disk_unsafe_shutdowns_total offset 1d)", "SSD unsafe shutdowns",
                                        {"c": XP[1]}),
                                       ("round(sum(increase(asus_router_boots_total[1d])))", "Router boots", {"c": GREY})],
         {"i": "1d"}),
    ], meta="last 30 days · a clean stop adds none", time_from="30d", stats=[
        ("Unsafe shutdowns · 30 d", {"U30": f"{us} - min(min_over_time(asus_router_usb_disk_unsafe_shutdowns_total[30d]))"}, dict(f="n")),
        ("Router boots · 30 d", {"B30": "round(sum(increase(asus_router_boots_total[30d])))"}, dict(f="n")),
        ("Lifetime", {"UL": us}, dict(f="n", d="unsafe shutdowns")),
    ]))
    # User's save (v9, Dec 14): the filesystems table right after space and backups, before the charts.
    # User's save (v22, Dec 16): every two-card row split 15/9, like the SMART/Endurance row.
    return relayout(P, {"Disk activity": dict(h=10, w=15), "Writes per day": dict(h=10, x=15, w=9),
                        "SSD temperature": dict(h=10), "Space over time": dict(h=10), "fs": dict(y=26.5),
                        "What uses the SSD": dict(w=15), "Backups": dict(x=15, w=9),
                        "SSD before and after the tuning": dict(w=15), "Power losses": dict(x=15, w=9)})


def device():
    """One device ($client: every known device, picked in the menu or the picker card). Every query is
    joined on the device's MAC addresses (DEVM) or filtered by its name, the Overview's own expressions."""
    # Row order from the user's save v3 (2026-12-15): Wi-Fi diagnosis and the domain lists above the activity
    # charts. That save came from a page opened before the picker existed; the picker and the full Device menu stay.
    P = [tabs("asus-net-device")]
    cd = lambda title, ref="A": ov("", title, ref)
    P.append(scard(0, 2, 24, 4, [
        T('max by (mac, name, ip, medium, network, band) (asus_router_client_info{name="$client"})', "A", True),
        T('topk by (mac) (1, asus_router_client_current_name{name="$client"} @ end())', "NM", True),
        T(f"max(asus_router_wifi_client_rssi_dbm * on(mac) group_left() {DEVM})", "B"),
        T('max by (wifi_generation) (asus_router_wifi_client_info{name="$client"})', "I", True),
        T(f"max(asus_router_wifi_client_connected_seconds * on(mac) group_left() {DEVM})", "H"),
        T(cd("Download now"), "DN"), T(cd("Upload now"), "UP"),
        T('sum(asus_router_client_app_history_bytes{name="$client",window="24h"})', "D24"),
        T('sum(asus_router_client_app_history_bytes{name="$client",window="7d"})', "D7"),
        T(f'sum(asus_router_client_month_bytes{{period="current"}} * on(mac) group_left() {DEVM})', "MO"),
        T(f'sum(asus_router_client_month_bytes{{period="current"}} * on(mac) group_left() {DEVM}) / '
          f'scalar(max(asus_router_wan_month_elapsed_ratio > 0.02))', "MP"),
        T('sum(asus_router_pihole_client_queries_24h{name="$client"})', "G1"),
        T('sum(asus_router_pihole_client_queries_24h{name="$client",status="blocked"})', "G2"),
        T(f"time() - max(asus_router_client_last_seen_timestamp_seconds * on(mac) group_left() {DEVM})", "LS"),
        KINDS], {"card": "devhead"}))
    rx, tx = "asus_router_app_receive_bytes_total", "asus_router_app_transmit_bytes_total"
    on = f"* on(mac) group_left() {DEVM}"
    P.append(chart(0, 21, 16, 11, "Activity", [
        ("Throughput", "bps", "area", [(cd("Throughput · $client", "A"), "Download", {"c": DN}),
                                      (cd("Throughput · $client", "B"), "Upload", {"c": UP})], CLIP),
        ("Applications", "bps", "stack", [(f"topk(6, sum by (app) ((rate({rx}{RI}) + rate({tx}{RI})) {on}) * 8)", "{app}")]),
        ("Signal", "dbm", "line", [(f"max(asus_router_wifi_client_rssi_dbm {on})", "Signal", {"c": XP[2]})],
         {"min": "auto", "max": "auto", "ref": [{"v": -75, "n": "Weak below"}]}),
        ("Link rate", "bps", "line", [(f"max(asus_router_wifi_client_tx_rate_bps {on})", "To the device", {"c": DN}),
                                      (f"max(asus_router_wifi_client_rx_rate_bps {on})", "From the device", {"c": UP})]),
        ("Retransmissions", "pct", "line", [(f"sum(rate(asus_router_wifi_client_transmit_retries_total{RI}) {on}) / "
                                             f"sum(rate(asus_router_wifi_client_transmit_packets_total{RI}) {on})", "Frames sent again",
                                             {"c": XP[3]})], {"clip": 0.98}),
        ("DNS", "n", "area", [('sum(asus_router_pihole_client_queries_5m{name="$client"})', "Queries per 5 min", {"c": XP[6]})]),
    ], meta="this device", hero=[
        ("Downloaded", {"HD": f"sum(increase({rx}[$__range]) {on})"}, dict(f="bytes", c=DN, d="selected period")),
        ("Uploaded", {"HU": f"sum(increase({tx}[$__range]) {on})"}, dict(f="bytes", c=UP, d="selected period")),
        ("Peak", {"HP": f"max_over_time((sum(rate({rx}[5m]) {on}) * 8)[$__range:5m])"}, dict(f="bps", d="download, 5-min average")),
    ]))
    P.append(top(16, 21, 8, 11, "Applications · 7 days", cd("Applications · 7 d (ASUS)"), "app", f="bytes",
                 meta="ASUS Traffic Analyzer"))
    P.append(wdiag(0, 6, 8, 6, only=True))
    asked = 'max by (domain) (asus_router_pihole_client_domain_queries_24h{name="$client"})'
    blk = 'max by (domain) (asus_router_pihole_client_blocked_domain_queries_24h{name="$client"})'
    P.append(top(0, 12, 8, 9, "Most asked · allowed", f"topk(10, ({asked} - on(domain) {blk}) > 0 or ({asked} unless on(domain) {blk}))",
                 "domain", meta="Pi-hole let these through · 24 h"))
    P.append(top(8, 12, 8, 9, "Most blocked domains", cd("Top blocked · 24 h (Pi-hole)"), "domain", meta="Pi-hole · 24 h",
                 c=BLOCKED))
    sv = (f"sum by (service) ((increase(asus_router_service_receive_bytes_total[$__range]) + "
          f"increase(asus_router_service_transmit_bytes_total[$__range])) {on})")
    P.append(top(16, 12, 8, 9, "Services", f"topk(10, {sv})", "service", f="bytes",
                 meta="by destination · selected period", c=XP[2]))
    P.append(chart(0, 32, 24, 8, "Connections and Wi-Fi events", [
        ("Open connections", "n", "line", [(f"sum(asus_router_client_connections {on})", "Connections", {"c": XP[0]})]),
        ("Wi-Fi events", "n", "stackbars", [(f"sum by (event) (increase(asus_router_wifi_events_total[1h]) {on})", "{event}")],
         {"map": {"connect": "Connected", "disconnect": "Disconnected", "inactivity": "Idle timeout", "mlo_assoc_fail": "Wi-Fi 7 MLO failure"},
          "cmap": {"Connected": XP[5], "Disconnected": XP[1], "Idle timeout": GREY, "Wi-Fi 7 MLO failure": XP[4]}, "i": "1h",
          "empty": "No Wi-Fi events in this period"}),
    ], meta="connection tracking · Wi-Fi driver log"))
    pres = presence(0, 0, 1, 1)["targets"][0]["expr"]
    P.append(timeline(8, 6, 16, 6, "Presence · selected period",
                      f'({pres}) and on(name) group by (name) (asus_router_client_current_name{{name="$client"}})', "name", icon="dev"))
    # Device picker above the header (appended last so the ids above stay): every named device, online first.
    # Height 4 from the user's save v5 (2026-12-16).
    shift(P[1:], 2, 4)
    P.append(scard(0, 2, 24, 4, [T(DEVICES, "L", True), T("max by (name) (asus_router_client_info)", "ON", True)], {"card": "devpick"}))
    return P


# Devices for the picker and the Device menu: traffic in 24 h (ASUS Traffic Analyzer), then the ones online now,
# then every device with a real name (not a bare MAC). Value = bytes in 24 h, so sort_desc puts the busiest first.
_NAMED = "topk by (mac) (1, asus_router_client_current_name) * 0 + 1"
_MACRE = "([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}"
DEVICES = ("sort_desc(sum by (name) ((sum by (mac) (increase(asus_router_app_receive_bytes_total[24h]) + "
           f"increase(asus_router_app_transmit_bytes_total[24h]))) * on(mac) group_left(name) ({_NAMED}))"
           " or max by (name) (asus_router_client_info * 0 + 0.001)"
           f' or max by (name) (asus_router_client_current_name{{name!~"{_MACRE}"}} * 0))')


BUILDERS = {"asus-net-topology": topology, "asus-net-wireless": wireless, "asus-net-traffic": traffic,
            "asus-net-pihole": pihole, "asus-net-router": router, "asus-net-storage": storage, "asus-net-device": device}


def build(uid):
    bs._ids[0] = 0
    _UID[0] = uid
    title, desc, tag = DASHES[uid]
    panels = BUILDERS[uid]()
    for i, p in enumerate(panels, 1):      # ids unique per dashboard, in reading order
        p["id"] = i
    return {
        "uid": uid, "title": f"{BRAND} · {title}", "description": desc, "tags": ["asus", "home-network", tag],
        "timezone": "browser", "editable": True, "graphTooltip": 1, "liveNow": False,
        "refresh": "1m", "schemaVersion": 39, "version": 1, "fiscalYearStartMonth": 0,
        "time": {"from": "now-24h", "to": "now"},
        "timepicker": {"refresh_intervals": ["1m", "5m", "15m", "1h"]},
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                                  "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
                                  "name": "Annotations & Alerts", "type": "dashboard"}] + bd.EVENT_MARKS},
        "links": [{"title": "TV mode", "type": "link", "icon": "dashboard", "tooltip": "Full screen, no menus (Esc to leave)",
                   "url": f"/d/{uid}?kiosk", "keepTime": True, "includeVars": False, "targetBlank": False,
                   "asDropdown": False, "tags": []}],
        "templating": {"list": [
            {"name": "ds", "label": "Data source", "type": "datasource", "query": "prometheus",
             "current": {"selected": True, "text": "ASUS Prometheus", "value": "asus-prometheus"},
             "hide": 2, "includeAll": False, "multi": False, "options": [], "refresh": 1, "regex": ""}]
            + ([_device_var()] if uid in CLIENT_PAGES else [])},
        "panels": panels,
    }


def _client_var():
    """The Overview's $client menu (devices ordered by traffic in the last hour), one definition for both."""
    bd._id[0] = 0
    return next(v for v in bd.build()["templating"]["list"] if v["name"] == "client")


def _device_var():
    """The Overview's $client menu, listing every known device (DEVICES) instead of the last hour's busiest."""
    v = dict(_client_var(), label="Device")
    v["definition"] = f"query_result({DEVICES})"
    v["query"] = dict(v["query"], query=v["definition"])
    v["refresh"] = 2
    return v


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "grafana")
    for uid in DASHES:
        dash = build(uid)
        path = os.path.join(out_dir, uid + ".json")
        with open(path, "w") as fh:
            json.dump(dash, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        print(f"wrote {os.path.normpath(path)} ({len(dash['panels'])} panels)")


if __name__ == "__main__":
    main()
