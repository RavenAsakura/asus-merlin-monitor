#!/usr/bin/env python3
"""Generate grafana/asus-rt-be92u-network-overview.json (Grafana 10.4 schema).

Layout inspired by the UniFi Network dashboard: left identity/health column,
donut cards, active clients, signal, active channels and an "Internet
Activity" chart; followed by one row per monitoring area.

Traffic rules (verified on the router, see README):
  * WAN download = eth0 RX, upload = eth0 TX.
  * LAN: br0 / br57 TX = towards clients, RX = from clients. Bridges do not overlap.
  * Wi-Fi: BSS interfaces wlX.Y carry the traffic; radio parents wlX ~0.
  * bcmsw is a switch aggregate and is never summed with anything.
"""

import json
import os
import sys

DS = {"type": "prometheus", "uid": "${ds}"}
RI = "$__rate_interval"
# console-style palette shared with the Overview cards (grafana/ui/common.js):
# download blue, upload purple and the green/amber/red used for states.
BLUE, PURPLE, GREEN, YELLOW, ORANGE, RED, GREY = (
    "#4797ff", "#b07cff", "#39c45b", "#e9c53a", "#f5a623", "#f04a4a", "#8b8e94")
# NOTE: Grafana's "palette-classic-by-name" hashes the field name, which is "Value" for every Prometheus
# series, so it paints everything one colour (verified on 10.4.19). Clients get fixed colours instead.
BY_NAME = "palette-classic"
# One colour per known client, applied to every chart whose legend is the client name and to the
# Overview cards. A device not listed here gets an automatic colour; add it here to pin one.
CLIENT_COLORS = {
    "Work-Laptop": "#4797ff", "ThinkPad": "#b07cff", "TV-Living": "#39c45b", "Kids-iPad": "#f5a623",
    "Android-Phone": "#41c6f2", "Alex-iPhone": "#ff6b8b", "TV-Bedroom": "#e9c53a",
    "iPhone-Alex": "#d1d5db", "iPhone-Sam": "#7db6ff", "iPhone": "#f04a4a",
}
# One series per MAC with its current name, safe for group_left joins.
HOST = 'topk by (mac) (1, max by (mac, name) (asus_router_wifi_client_info))'
CHOST = 'topk by (mac) (1, max by (mac, name) (asus_router_client_info))'

_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


def tgt(expr, legend="", ref="A", instant=False, fmt="time_series", interval=None):
    t = {"datasource": DS, "expr": expr, "legendFormat": legend or "__auto", "refId": ref,
         "range": not instant, "instant": instant, "format": fmt, "editorMode": "code"}
    if interval:
        t["interval"] = interval
    return t


def base(ptype, title, x, y, w, h, targets, desc="", unit=None, overrides=None, **extra):
    p = {
        "id": nid(), "type": ptype, "title": title, "description": desc,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "datasource": DS,
        "targets": targets, "interval": "2m",
        "fieldConfig": {"defaults": {}, "overrides": overrides or []},
        "options": {},
    }
    if unit:
        p["fieldConfig"]["defaults"]["unit"] = unit
    p.update(extra)
    return p


def thresholds(*steps):
    """steps: (value_or_None, color)"""
    return {"mode": "absolute", "steps": [{"value": v, "color": c} for v, c in steps]}


def stat(title, x, y, w, h, targets, unit=None, desc="", text_mode="auto", color_mode="value",
         graph=False, steps=None, mappings=None, decimals=None, orientation="auto", overrides=None,
         calcs=("lastNotNull",), fixed_color=None, **extra):
    p = base("stat", title, x, y, w, h, targets, desc, unit, overrides, **extra)
    d = p["fieldConfig"]["defaults"]
    d["thresholds"] = thresholds(*(steps or [(None, BLUE)]))
    d["color"] = {"mode": "fixed", "fixedColor": fixed_color} if fixed_color else {"mode": "thresholds"}
    if mappings:
        d["mappings"] = mappings
    if decimals is not None:
        d["decimals"] = decimals
    p["options"] = {
        "reduceOptions": {"calcs": list(calcs), "fields": "", "values": False},
        "orientation": orientation, "textMode": text_mode, "colorMode": color_mode,
        "graphMode": "area" if graph else "none", "justifyMode": "auto",
        "wideLayout": True, "showPercentChange": False,
    }
    return p


def timeseries(title, x, y, w, h, targets, unit="bps", desc="", stack=False, fill=18,
               overrides=None, draw="line", legend_calcs=("mean", "max", "lastNotNull"),
               legend_mode="table", legend_place="bottom", min_=None, max_=None, steps=None,
               color_mode=BY_NAME, **extra):
    p = base("timeseries", title, x, y, w, h, targets, desc, unit, overrides, **extra)
    d = p["fieldConfig"]["defaults"]
    d["color"] = {"mode": color_mode}
    d["custom"] = {
        "drawStyle": draw, "lineWidth": 2 if draw == "line" else 1, "fillOpacity": fill,
        "gradientMode": "opacity", "lineInterpolation": "smooth", "showPoints": "never",
        "spanNulls": 180000, "axisBorderShow": False, "axisCenteredZero": False,
        "stacking": {"mode": "normal" if stack else "none", "group": "A"},
        "thresholdsStyle": {"mode": "off"}, "barAlignment": 0,
    }
    if min_ is not None:
        d["min"] = min_
    if max_ is not None:
        d["max"] = max_
    if steps:
        d["thresholds"] = thresholds(*steps)
    p["options"] = {
        "legend": {"showLegend": True, "displayMode": legend_mode, "placement": legend_place,
                   "calcs": list(legend_calcs)},
        "tooltip": {"mode": "multi", "sort": "desc"},
    }
    return p


def piechart(title, x, y, w, h, targets, unit=None, desc="", legend_values=("value", "percent"), overrides=None):
    p = base("piechart", title, x, y, w, h, targets, desc, unit, overrides)
    p["fieldConfig"]["defaults"]["color"] = {"mode": BY_NAME}
    p["options"] = {
        "pieType": "donut", "displayLabels": [],
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "legend": {"showLegend": True, "displayMode": "table", "placement": "right",
                   "values": list(legend_values)},
        "tooltip": {"mode": "single", "sort": "none"},
    }
    return p


def bargauge(title, x, y, w, h, targets, unit=None, desc="", min_=None, max_=None, steps=None,
             mode="gradient", color_mode="thresholds", overrides=None, show_unfilled=True, compact=False):
    p = base("bargauge", title, x, y, w, h, targets, desc, unit, overrides)
    d = p["fieldConfig"]["defaults"]
    d["thresholds"] = thresholds(*(steps or [(None, BLUE)]))
    d["color"] = {"mode": color_mode}
    if min_ is not None:
        d["min"] = min_
    if max_ is not None:
        d["max"] = max_
    p["options"] = {
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "orientation": "horizontal", "displayMode": mode, "showUnfilled": show_unfilled,
        "valueMode": "color", "namePlacement": "left", "sizing": "auto", "minVizHeight": 16,
        "maxVizHeight": 26,
    }
    if compact:
        # Lists with long labels and few rows (Pi-hole domains): fixed bar height and text size, label left of the
        # bar. With "auto" a client with 1-2 domains got giant bars and text in a narrow panel. Label above the bar
        # needed 30 px rows (12-16 px clipped the names) and then only ~5 of 10 rows fitted in a 9-high panel; on
        # the left a 20 px row holds the 12 px text and all 10 rows fit (long domains are shortened with "...").
        p["options"].update({"sizing": "manual", "minVizHeight": 20, "maxVizHeight": 20, "namePlacement": "left",
                             "text": {"titleSize": 12, "valueSize": 12}})
    return p


def gauge(title, x, y, w, h, targets, unit="percentunit", desc="", steps=None, min_=0, max_=1):
    p = base("gauge", title, x, y, w, h, targets, desc, unit)
    d = p["fieldConfig"]["defaults"]
    d["min"], d["max"] = min_, max_
    d["thresholds"] = thresholds(*(steps or [(None, GREEN), (0.7, YELLOW), (0.9, RED)]))
    d["color"] = {"mode": "thresholds"}
    p["options"] = {
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "showThresholdMarkers": True, "showThresholdLabels": False, "orientation": "auto",
        "sizing": "auto", "minVizHeight": 75, "minVizWidth": 75,
    }
    return p


def table(title, x, y, w, h, targets, transformations, overrides=None, desc="", unit=None, sort_by=None):
    p = base("table", title, x, y, w, h, targets, desc, unit, overrides)
    d = p["fieldConfig"]["defaults"]
    d["custom"] = {"align": "auto", "cellOptions": {"type": "auto"}, "inspect": False, "filterable": True}
    d["thresholds"] = thresholds((None, GREEN))
    d["color"] = {"mode": "thresholds"}
    p["transformations"] = transformations
    p["options"] = {"showHeader": True, "cellHeight": "sm",
                    "footer": {"show": False, "reducer": ["sum"], "countRows": False, "fields": ""}}
    if sort_by:
        p["options"]["sortBy"] = [{"displayName": sort_by[0], "desc": sort_by[1]}]
    return p


def state_timeline(title, x, y, w, h, targets, mappings, desc="", **extra):
    p = base("state-timeline", title, x, y, w, h, targets, desc, None, None, **extra)
    d = p["fieldConfig"]["defaults"]
    d["mappings"] = mappings
    d["color"] = {"mode": "thresholds"}
    d["thresholds"] = thresholds((None, RED), (1, GREEN))
    d["custom"] = {"fillOpacity": 85, "lineWidth": 0}
    p["options"] = {"showValue": "never", "rowHeight": 0.85, "mergeValues": True, "alignValue": "center",
                    "legend": {"showLegend": False, "displayMode": "list", "placement": "bottom"},
                    "tooltip": {"mode": "single", "sort": "none"}}
    return p


def barchart(title, x, y, w, h, targets, transformations, unit="decbytes", desc="", xfield="date", overrides=None):
    p = base("barchart", title, x, y, w, h, targets, desc, unit, overrides)
    p["fieldConfig"]["defaults"]["color"] = {"mode": BY_NAME}
    p["fieldConfig"]["defaults"]["custom"] = {"fillOpacity": 80, "gradientMode": "hue", "lineWidth": 0,
                                              "axisBorderShow": False}
    p["transformations"] = transformations
    p["options"] = {
        "xField": xfield, "orientation": "vertical", "groupWidth": 0.75, "barWidth": 0.9,
        "showValue": "never", "stacking": "none", "xTickLabelRotation": -45, "xTickLabelSpacing": 0,
        "legend": {"showLegend": True, "displayMode": "list", "placement": "bottom", "calcs": ["sum"]},
        "tooltip": {"mode": "multi", "sort": "none"}, "fullHighlight": False,
    }
    return p


# Newest name per MAC, taken at the end of the range for every step (Prometheus @ modifier): a renamed or
# re-identified device keeps one series. Counters are first summed by MAC so the join is one-to-one.
# Value forced to 1: the series value is a timestamp (used by topk to pick the newest name), never a factor.
NAMES = "(topk by (mac) (1, asus_router_client_current_name @ end()) * 0 + 1)"


def named(inner, by="name"):
    """sum by (<by>) of a per-MAC vector, labelled with the newest client name (MAC when unknown)."""
    return (f"sum by ({by}) ((({inner}) * on(mac) group_left(name) {NAMES})"
            f' or label_replace(({inner}) unless on(mac) {NAMES}, "name", "$1", "mac", "(.*)"))')


# MACs whose newest name is the selected $client.
CLMACS = 'group by (mac) (asus_router_client_current_name{name="$client"} @ end())'
CLIENT_VAR_QUERY = ("query_result(sort_desc(" + named("sum by (mac) (increase(asus_router_app_receive_bytes_total[1h])"
                    " + increase(asus_router_app_transmit_bytes_total[1h]))") + "))")
# Technical rows that open folded; their panels are nested inside the row as Grafana expects.
# Every row except Overview and Client Detail opens folded: Grafana only queries a folded row's panels when it is
# opened, which keeps the 1-minute refresh light on a router with 1 GB of RAM.
COLLAPSED_ROWS = ("Bandwidth by Client & Application", "Application History · ASUS Traffic Analyzer",
                  "WAN Monitoring · eth0", "LAN Monitoring · br0 / br57", "Wireless Monitoring", "Connected Clients",
                  "Network Traffic", "System Monitoring", "Connections Monitoring", "Historical Traffic",
                  "Interface Statistics", "DNS · Pi-hole", "Speedtest", "Router & Monitoring Health",
                  "Wi-Fi Events & Security", "Disk Health")


def pin_client_colors(panels):
    """Fixed colour overrides for every chart whose series are named after clients."""
    for p in panels:
        if p["type"] not in ("timeseries", "barchart", "piechart"):
            continue
        if any("{{name}}" in (t.get("legendFormat") or "") for t in p.get("targets", [])):
            have = {o["matcher"].get("options") for o in p["fieldConfig"]["overrides"]}
            p["fieldConfig"]["overrides"] += [color_override(n, c) for n, c in CLIENT_COLORS.items() if n not in have]


def fold_rows(panels):
    out, cur, rows, pending = [], None, {}, []
    for p in panels:
        if "_row" in p:      # a panel added later to a row (see later() in build()); the row may be built after it
            pending.append(p)
            continue
        if p["type"] == "row":
            rows[p["title"]] = p
            cur = p if p["title"] in COLLAPSED_ROWS else None
            if cur:
                p["collapsed"] = True
            out.append(p)
        elif cur is not None:
            cur["panels"].append(p)
        else:
            out.append(p)
    for p in pending:
        title = p.pop("_row")
        p["_later"] = True
        rows[title]["panels"].append(p)
    return out


def row(title, y, collapsed=False):
    return {"id": nid(), "type": "row", "title": title, "collapsed": collapsed,
            "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "panels": []}


UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "grafana", "ui")


def _ui(name):
    with open(os.path.join(UI_DIR, name + ".js"), encoding="utf-8") as fh:
        return fh.read()


with open(os.path.join(UI_DIR, "router.png"), "rb") as _fh:
    ROUTER_JS = 'const ROUTER_IMG = "data:image/png;base64,' + __import__("base64").b64encode(_fh.read()).decode() + '";\n'


# Cards that draw device icons also receive the collector's device family per client (refId K).
ICON_CARDS = ("clients", "signal", "wifilink")


def bt(name, x, y, w, h, targets, pre="", **extra):
    """Business Text panel whose afterRender JS draws a console-style card."""
    if name in ICON_CARDS:
        targets = targets + [tgt("max by (name, kind) (asus_router_client_device_info)", ref="K", fmt="table", instant=True)]
    p = {
        "id": nid(), "type": "marcusolsson-dynamictext-panel", "title": "", "description": "",
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "datasource": DS, "targets": targets,
        "interval": "2m", "fieldConfig": {"defaults": {}, "overrides": []},
        "options": {
            "renderMode": "data", "editors": ["afterRender"],
            "editor": {"format": "auto", "language": "html"},
            "content": "<div></div>", "defaultContent": "<div></div>",
            "helpers": "", "styles": "", "wrap": False, "contentPartials": [], "externalStyles": [],
            "afterRender": ROUTER_JS + "const CLIENT_COLORS = " + json.dumps(CLIENT_COLORS) + ";\n" + pre
                           + _ui("common") + "\n" + _ui(name) + ("\n" + _ui("speedtest") if name == "sidebar" else ""),
        },
        "pluginVersion": "5.7.0",
    }
    p.update(extra)
    return p


def color_override(name, color, **props):
    o = {"matcher": {"id": "byName", "options": name},
         "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": color}}]}
    for k, v in props.items():
        o["properties"].append({"id": k, "value": v})
    return o


def regex_override(regex, props):
    return {"matcher": {"id": "byRegexp", "options": regex},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


def name_override(name, props):
    return {"matcher": {"id": "byName", "options": name},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


ONOFF = [{"type": "value", "options": {"1": {"text": "Online", "color": GREEN, "index": 0},
                                       "0": {"text": "Offline", "color": RED, "index": 1}}}]
UPDOWN = [{"type": "value", "options": {"1": {"text": "Up", "color": GREEN, "index": 0},
                                        "0": {"text": "Down", "color": RED, "index": 1}}}]
RSSI_STEPS = [(None, RED), (-80, ORANGE), (-70, YELLOW), (-60, GREEN)]
NEG_Y = {"custom.transform": "negative-Y"}


def join(field, mode="outer"):
    return {"id": "joinByField", "options": {"byField": field, "mode": mode}}


def organize(rename, exclude=(), order=None):
    o = {"id": "organize", "options": {"renameByName": rename,
                                       "excludeByName": {k: True for k in exclude},
                                       "indexByName": {k: i for i, k in enumerate(order or [])},
                                       "includeByName": {}}}
    return o


def build():
    P = []
    y = 0

    # ------------------------------------------------------------------ 1 Overview (UniFi style)
    P.append(row("Overview", y)); y += 1
    ov = y
    P.append(bt("sidebar", 0, ov, 5, 23, [
        tgt("asus_router_info", ref="A", fmt="table", instant=True),
        tgt("asus_router_wan_info", ref="B", fmt="table", instant=True),
        tgt("asus_router_uptime_seconds", ref="C", instant=True),
        tgt('rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8', ref="D", instant=True),
        tgt('rate(node_network_transmit_bytes_total{device="eth0"}[5m]) * 8', ref="E", instant=True),
        tgt("asus_router_ping_rtt_seconds", ref="F", fmt="table", instant=True),
        tgt('avg_over_time((max(asus_router_ping_up{name!="gateway"}))[24h:1m])', ref="G", instant=True),
        tgt('max(asus_router_ping_up{name!="gateway"})', ref="H", interval="15m"),
        tgt("asus_router_wan_connected", ref="I", instant=True),
        # Newest speed test (dashboard button or ASUS web UI); the card also reads the live service.
        tgt("asus_router_speedtest_download_bps", ref="J", instant=True),
        tgt("asus_router_speedtest_upload_bps", ref="K", instant=True),
        tgt("asus_router_speedtest_latency_seconds", ref="L", instant=True),
        tgt("asus_router_speedtest_jitter_seconds", ref="M", instant=True),
        tgt("asus_router_speedtest_timestamp_seconds", ref="N", instant=True),
        tgt("asus_router_speedtest_info", ref="O", fmt="table", instant=True)],
        timeFrom="24h", hideTimeOverride=True, maxDataPoints=96))
    # Middle / right split of the top rows: 9 + 10 columns (set by the user in Grafana, version 53).
    P.append(bt("traffic", 5, ov, 9, 7, [
        tgt("sum by (service) (increase(asus_router_service_receive_bytes_total[$__range]))", ref="A", fmt="table", instant=True),
        tgt("sum by (service) (increase(asus_router_service_transmit_bytes_total[$__range]))", ref="B", fmt="table", instant=True),
        tgt('increase(node_network_receive_bytes_total{device="eth0"}[$__range])', ref="C", instant=True),
        tgt('increase(node_network_transmit_bytes_total{device="eth0"}[$__range])', ref="D", instant=True),
        tgt("count by (service) (max_over_time(asus_router_service_receive_bytes_total[$__range]))", ref="E", fmt="table", instant=True)]))
    GEN = "topk by (mac) (1, max by (mac, wifi_generation, band) (asus_router_wifi_client_info))"
    P.append(bt("wifitech", 14, ov, 10, 7, [
        tgt(f"count by (wifi_generation, band) ({GEN} * on(mac) group_left() (asus_router_wifi_client_associated == 1))", ref="A", fmt="table", instant=True),
        tgt(f"avg by (wifi_generation, band) (max by (mac) (asus_router_wifi_client_rssi_dbm) * on(mac) group_left(wifi_generation, band) {GEN})", ref="B", fmt="table", instant=True),
        tgt(f"sum by (wifi_generation, band) ((rate(asus_router_wifi_client_transmit_bytes_total[5m]) + rate(asus_router_wifi_client_receive_bytes_total[5m])) * 8 * on(mac) group_left(wifi_generation, band) {GEN})", ref="C", fmt="table", instant=True)]))
    P.append(bt("clients", 5, ov + 7, 9, 5, [
        tgt("topk(10, " + named("sum by (mac) (rate(asus_router_app_receive_bytes_total[5m]) + rate(asus_router_app_transmit_bytes_total[5m]))") + " * 8)", ref="A", fmt="table", instant=True),
        tgt("count(count by (mac) (asus_router_client_info))", ref="B", instant=True)]))
    P.append(bt("signal", 14, ov + 7, 10, 5, [
        tgt("avg(asus_router_wifi_client_rssi_dbm * on(mac) group_left() (asus_router_wifi_client_associated == 1))", ref="A", instant=True),
        tgt('sum(asus_router_wifi_clients_detected{state="associated"})', ref="B", instant=True),
        tgt("min(asus_router_wifi_client_rssi_dbm * on(mac) group_left() (asus_router_wifi_client_associated == 1))", ref="C", instant=True),
        tgt("max by (name, band) (asus_router_wifi_client_rssi_dbm * on(mac) group_left(name, band) topk by (mac) (1, max by (mac, name, band) (asus_router_wifi_client_info)) * on(mac) group_left() (asus_router_wifi_client_associated == 1))", ref="D", fmt="table", instant=True)]))
    P.append(bt("channels", 5, ov + 12, 19, 4, [
        tgt("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", ref="A", fmt="table", instant=True),
        tgt('max by (radio) (asus_router_wifi_channel_utilization_ratio{type="busy"})', ref="B", fmt="table", instant=True)]))
    P.append(timeseries("Internet Activity", 5, ov + 16, 19, 7, [
        tgt('sum(asus_router_wifi_clients_detected{state="associated"})', "Clients", "C"),
        tgt(f'rate(node_network_receive_bytes_total{{device="eth0"}}[{RI}]) * 8', "Download", "A"),
        tgt(f'rate(node_network_transmit_bytes_total{{device="eth0"}}[{RI}]) * 8', "Upload", "B")],
        legend_mode="list", legend_calcs=(), fill=12,
        overrides=[color_override("Download", "#4797ff", **{"custom.axisPlacement": "right", "custom.axisLabel": "Mbps", "custom.axisSoftMin": 0}),
                   color_override("Upload", "#b07cff", **{"custom.axisPlacement": "right", "custom.axisLabel": "Mbps", "custom.axisSoftMin": 0}),
                   {"matcher": {"id": "byName", "options": "Clients"}, "properties": [
                       {"id": "custom.drawStyle", "value": "bars"},
                       {"id": "custom.axisPlacement", "value": "left"},
                       {"id": "custom.fillOpacity", "value": 55},
                       {"id": "custom.gradientMode", "value": "none"},
                       {"id": "custom.lineWidth", "value": 0},
                       {"id": "unit", "value": "none"}, {"id": "decimals", "value": 0}, {"id": "min", "value": 0},
                       {"id": "custom.axisLabel", "value": "Clients"},
                       {"id": "color", "value": {"mode": "fixed", "fixedColor": "#3a3d42"}}]}],
        desc="WAN throughput (eth0, right axis) with associated Wi-Fi clients as bars (left axis)."))
    P.append(bt("pihole", 0, ov + 23, 24, 10, [
        tgt("max(pihole_dns_queries_total)", ref="A", instant=True),
        tgt("max(pihole_ads_blocked_total)", ref="B", instant=True),
        tgt("max(pihole_ads_percentage)", ref="C", instant=True),
        tgt("max(pihole_unique_clients)", ref="D", instant=True),
        tgt("max(pihole_blocking_enabled)", ref="E", instant=True),
        tgt("max by (domain) (pihole_top_queries)", ref="F", fmt="table", instant=True),
        tgt("max by (domain) (pihole_top_ads)", ref="G", fmt="table", instant=True),
        # Per-client counts from the FTL database with the dashboard's client names (router > Pi-hole > IP).
        tgt("topk(10, sum by (name) (asus_router_pihole_client_queries_24h))", ref="H", fmt="table", instant=True),
        tgt('topk(10, sum by (name) (asus_router_pihole_client_queries_24h{status="blocked"}))', ref="I", fmt="table", instant=True),
        tgt("max(pihole_queries_cached)", ref="J", instant=True),
        tgt("max(pihole_queries_forwarded)", ref="K", instant=True)]))
    # Active alerts (rules provisioned from grafana/alerting/asus_rules.yaml, folder ASUS).
    P.append({"id": nid(), "type": "alertlist", "title": "Active Alerts", "gridPos": {"x": 0, "y": ov + 33, "w": 24, "h": 5},
              "description": "Firing and pending rules of the ASUS folder: Internet, WAN, collector, latency, new devices, USB disk, radio temperature, Pi-hole.",
              "options": {"viewMode": "list", "groupMode": "default", "groupBy": [], "maxItems": 20, "sortOrder": 1,
                          "dashboardAlerts": False, "alertName": "", "alertInstanceLabelFilter": "", "showInstances": True,
                          "folder": None, "datasource": "grafana",
                          "stateFilter": {"firing": True, "pending": True, "noData": True, "normal": False, "error": True}}})
    y = ov + 38

    # ------------------------------------------------------------------ 2 WAN
    # ------------------------------------------------------------------ 1a Client detail ($client)
    P.append(row("Client Detail · $client", y)); y += 1
    CL = '{name="$client"}'
    CLMAC = 'max by (mac) (asus_router_client_info{name="$client"}) or max by (mac) (asus_router_wifi_client_info{name="$client"})'
    P.append(stat("Download now", 0, y, 4, 4, [
        tgt(f"sum(sum by (mac) (rate(asus_router_app_receive_bytes_total[5m])) * on(mac) group_left() {CLMACS}) * 8", ref="A", instant=True)], unit="bps", fixed_color=BLUE, graph=False))
    P.append(stat("Upload now", 4, y, 4, 4, [
        tgt(f"sum(sum by (mac) (rate(asus_router_app_transmit_bytes_total[5m])) * on(mac) group_left() {CLMACS}) * 8", ref="A", instant=True)], unit="bps", fixed_color=PURPLE))
    # RSSI is always negative, so the sentinels 1 (wired) and 2 (no Wi-Fi data) cannot collide with a reading.
    sig = stat("Signal", 8, y, 4, 4, [
        tgt(f"max(asus_router_wifi_client_rssi_dbm * on(mac) group_left() ({CLMAC}))"
            ' or (max(asus_router_client_info{name="$client",medium="wired"}) * 0 + 1)'
            ' or (max(asus_router_client_info{name="$client"}) * 0 + 2)', ref="A", instant=True)],
        unit="dBm", steps=RSSI_STEPS, decimals=0,
        mappings=[{"type": "value", "options": {
            "1": {"text": "Wired", "color": BLUE, "index": 0},
            "2": {"text": "No Wi-Fi data", "color": GREY, "index": 1}}}],
        desc="Smoothed RSSI from the driver. Wired clients show 'Wired'.")
    sig["fieldConfig"]["defaults"]["noValue"] = "Offline"
    P.append(sig)
    P.append(stat("Connections", 12, y, 4, 4, [
        tgt(f"sum(asus_router_client_connections * on(mac) group_left() ({CLMAC}))", ref="A", instant=True)], decimals=0))
    P.append(stat("DNS queries · 24h", 16, y, 4, 4, [
        tgt(f"sum(asus_router_pihole_client_queries_24h{CL})", ref="A", instant=True)], decimals=0, fixed_color=GREEN))
    P.append(stat("Blocked by Pi-hole · 24h", 20, y, 4, 4, [
        tgt('sum(asus_router_pihole_client_queries_24h{name="$client",status="blocked"})', ref="A", instant=True)], decimals=0, fixed_color=RED))
    y += 4
    P.append(bt("traffic", 0, y, 12, 9, [
        tgt(f"sum by (service) (sum by (mac, service) (increase(asus_router_service_receive_bytes_total[$__range])) * on(mac) group_left() {CLMACS})", ref="A", fmt="table", instant=True),
        tgt(f"sum by (service) (sum by (mac, service) (increase(asus_router_service_transmit_bytes_total[$__range])) * on(mac) group_left() {CLMACS})", ref="B", fmt="table", instant=True)],
        pre="const CARD_TITLE = 'Services · selected client';\n"))
    P.append(timeseries("Throughput · $client", 12, y, 12, 9, [
        tgt(f"sum(sum by (mac) (rate(asus_router_app_receive_bytes_total[{RI}])) * on(mac) group_left() {CLMACS}) * 8", "Download", "A"),
        tgt(f"sum(sum by (mac) (rate(asus_router_app_transmit_bytes_total[{RI}])) * on(mac) group_left() {CLMACS}) * 8", "Upload", "B")],
        overrides=[color_override("Download", "#4797ff"), color_override("Upload", "#b07cff")],
        desc="ASUS Traffic Analyzer counters for the selected client (Wi-Fi or wired)."))
    y += 9
    P.append(timeseries("Signal · $client", 0, y, 6, 9, [
        tgt(f"max(asus_router_wifi_client_rssi_dbm * on(mac) group_left() ({CLMAC}))", "RSSI", "A")],
        unit="dBm", legend_mode="list", legend_calcs=("mean", "min"), color_mode="fixed",
        overrides=[color_override("RSSI", GREEN)]))
    P.append(bargauge("Applications · 7 d (ASUS)", 6, y, 6, 9, [
        tgt('sort_desc(sum by (app) (asus_router_client_app_history_bytes{name="$client",window="7d"}))', "{{app}}", "A", instant=True)],
        unit="decbytes", compact=True,     # 1 to 10 apps per client: "auto" sizing made 1-3 apps giant
        desc="ASUS Traffic Analyzer history (10-minute rows in app_sum.db), download + upload."))
    P.append(bargauge("Top domains · 24 h (Pi-hole)", 12, y, 6, 9, [
        tgt('sort_desc(max by (domain) (asus_router_pihole_client_domain_queries_24h{name="$client"}))', "{{domain}}", "A", instant=True)],
        unit="none", steps=[(None, GREEN)], compact=True))
    P.append(bargauge("Top blocked · 24 h (Pi-hole)", 18, y, 6, 9, [
        tgt('sort_desc(max by (domain) (asus_router_pihole_client_blocked_domain_queries_24h{name="$client"}))', "{{domain}}", "A", instant=True)],
        unit="none", steps=[(None, RED)], compact=True))
    y += 9

    # ------------------------------------------------------------------ 1b Bandwidth by client / app
    P.append(row("Bandwidth by Client & Application", y)); y += 1
    APPRX = "asus_router_app_receive_bytes_total"
    APPTX = "asus_router_app_transmit_bytes_total"
    P.append(timeseries("Download by Client", 0, y, 12, 9, [
        tgt(named(f"sum by (mac) (rate({APPRX}[{RI}]))") + " * 8", "{{name}}", "A")], stack=True, fill=35,
        legend_mode="table", legend_place="right", legend_calcs=("mean", "max"),
        desc="Per-client download (ASUS Traffic Analyzer, Wi-Fi and wired), stacked."))
    P.append(timeseries("Upload by Client", 12, y, 12, 9, [
        tgt(named(f"sum by (mac) (rate({APPTX}[{RI}]))") + " * 8", "{{name}}", "A")], stack=True, fill=35,
        legend_mode="table", legend_place="right", legend_calcs=("mean", "max"),
        desc="Per-client upload (ASUS Traffic Analyzer, Wi-Fi and wired), stacked."))
    y += 9
    P.append(timeseries("Traffic by Application", 0, y, 12, 9, [
        tgt(f"sum by (app) (rate({APPRX}[{RI}]) + rate({APPTX}[{RI}])) * 8", "{{app}}", "A")], stack=True, fill=35,
        legend_mode="table", legend_place="right", legend_calcs=("mean", "max"),
        desc="Download + upload per application (dnsqd DNS-based classification), stacked."))
    P.append(table("Client Usage · selected period", 12, y, 12, 9, [
        tgt(named(f"sum by (mac, medium) (increase({APPRX}[$__range]))", "name, medium"), ref="A", fmt="table", instant=True),
        tgt(named(f"sum by (mac, medium) (increase({APPTX}[$__range]))", "name, medium"), ref="B", fmt="table", instant=True),
        tgt(named(f"count by (mac, medium) (increase({APPRX}[$__range]) > 0)", "name, medium"), ref="C", fmt="table", instant=True)],
        [join("name"), organize({"Value #A": "Download", "Value #B": "Upload", "Value #C": "Apps", "medium": "Medium", "name": "Client"},
                                exclude=("Time", "Time 1", "Time 2", "Time 3", "medium 2", "medium 3", "medium 1"))],
        unit="decbytes", sort_by=("Download", True),
        overrides=[{"matcher": {"id": "byName", "options": "Apps"}, "properties": [{"id": "unit", "value": "none"}]},
                   color_override("Download", "#4797ff", **{"custom.cellOptions": {"type": "color-text"}}),
                   color_override("Upload", "#b07cff", **{"custom.cellOptions": {"type": "color-text"}})],
        desc="Download, upload and number of apps per client in the period chosen in the time picker at the top right: 24 h by default, 7 d if you pick Last 7 days, and so on (ASUS Traffic Analyzer)."))
    y += 9

    # ------------------------------------------------------------------ 1c Application history (ASUS app_sum.db)
    P.append(row("Application History · ASUS Traffic Analyzer", y)); y += 1
    daily = barchart("Daily Traffic by Application · 30 d", 0, y, 12, 9, [
        tgt("sum by (date, app) (asus_router_app_daily_bytes)", ref="A", fmt="table", instant=True)],
        [{"id": "groupingToMatrix", "options": {"columnField": "app", "rowField": "date", "valueField": "Value"}},
         organize({"date\\app": "Date"}),
         {"id": "sortBy", "options": {"fields": {}, "sort": [{"field": "Date"}]}}],
        xfield="Date", desc="Download + upload per application and day, from the router's own 10-minute history.")
    daily["options"]["stacking"] = "normal"
    P.append(daily)
    for i, (w, label) in enumerate((("24h", "24 h"), ("7d", "7 d"), ("30d", "30 d"))):
        P.append(bargauge(f"Top Applications · {label}", 12 + 4 * i, y, 4, 9, [
            tgt(f'sort_desc(sum by (app) (asus_router_app_history_bytes{{window="{w}"}}))', "{{app}}", "A", instant=True)],
            unit="decbytes", desc="ASUS Traffic Analyzer history, download + upload."))
    y += 9

    P.append(row("WAN Monitoring · eth0", y)); y += 1
    P.append(stat("Download", 0, y, 4, 4, [tgt(f'rate(node_network_receive_bytes_total{{device="eth0"}}[{RI}]) * 8', "eth0 RX")],
                  unit="bps", graph=True, fixed_color=BLUE, desc="eth0 RX (validated: grows during downloads)."))
    P.append(stat("Upload", 4, y, 4, 4, [tgt(f'rate(node_network_transmit_bytes_total{{device="eth0"}}[{RI}]) * 8', "eth0 TX")],
                  unit="bps", graph=True, fixed_color=PURPLE))
    P.append(stat("Downloaded · selected period", 8, y, 4, 4, [tgt('increase(node_network_receive_bytes_total{device="eth0"}[$__range])', "eth0", instant=True)],
                  unit="decbytes", fixed_color=BLUE,
                  desc="Total downloaded from the Internet (eth0) in the period chosen in the time picker at the top right: 24 h by default, 7 d if you pick Last 7 days, and so on. For today and this month see the Historical Traffic row."))
    P.append(stat("Uploaded · selected period", 12, y, 4, 4, [tgt('increase(node_network_transmit_bytes_total{device="eth0"}[$__range])', "eth0", instant=True)],
                  unit="decbytes", fixed_color=PURPLE,
                  desc="Total uploaded to the Internet (eth0) in the period chosen in the time picker at the top right: 24 h by default, 7 d if you pick Last 7 days, and so on. For today and this month see the Historical Traffic row."))
    P.append(table("WAN Details", 16, y, 8, 4, [tgt("max by (ifname, proto, ip, gateway, public_ip, dns, state) (asus_router_wan_info)", fmt="table", instant=True)],
                   [organize({"ifname": "Interface", "proto": "Protocol", "ip": "WAN IP", "gateway": "Gateway",
                              "public_ip": "Public IP", "dns": "DNS", "state": "State"},
                             exclude=("Time", "Value"),
                             order=["ifname", "state", "proto", "ip", "gateway", "public_ip", "dns"])],
                   desc="From NVRAM (wan0_*). Public IP is wan0_realip_ip as detected by the firmware."))
    y += 4
    P.append(timeseries("WAN Throughput", 0, y, 12, 8, [
        tgt(f'rate(node_network_receive_bytes_total{{device="eth0"}}[{RI}]) * 8', "Download", "A"),
        tgt(f'rate(node_network_transmit_bytes_total{{device="eth0"}}[{RI}]) * 8', "Upload", "B")],
        overrides=[color_override("Download", BLUE), color_override("Upload", PURPLE, **NEG_Y)],
        desc="Upload drawn below zero."))
    P.append(timeseries("Latency", 12, y, 6, 8, [tgt("asus_router_ping_rtt_seconds", "{{name}} ({{target}})")],
                        unit="s", fill=0, legend_calcs=("mean", "max")))
    P.append(timeseries("Packet Loss", 18, y, 6, 8, [tgt("asus_router_ping_packet_loss_ratio", "{{name}}")],
                        unit="percentunit", draw="bars", fill=60, min_=0, max_=1, legend_calcs=("mean", "max")))
    y += 8
    P.append(timeseries("WAN Packets", 0, y, 12, 6, [
        tgt(f'rate(node_network_receive_packets_total{{device="eth0"}}[{RI}])', "RX pps", "A"),
        tgt(f'rate(node_network_transmit_packets_total{{device="eth0"}}[{RI}])', "TX pps", "B")],
        unit="pps", overrides=[color_override("RX pps", BLUE), color_override("TX pps", PURPLE, **NEG_Y)]))
    P.append(timeseries("WAN Errors & Drops", 12, y, 12, 6, [
        tgt(f'rate(node_network_receive_errs_total{{device="eth0"}}[{RI}])', "RX errors", "A"),
        tgt(f'rate(node_network_transmit_errs_total{{device="eth0"}}[{RI}])', "TX errors", "B"),
        tgt(f'rate(node_network_receive_drop_total{{device="eth0"}}[{RI}])', "RX drops", "C"),
        tgt(f'rate(node_network_transmit_drop_total{{device="eth0"}}[{RI}])', "TX drops", "D")],
        unit="pps", fill=0))
    y += 6

    # ------------------------------------------------------------------ 3 LAN
    P.append(row("LAN Monitoring · br0 / br57", y)); y += 1
    P.append(timeseries("LAN Bridges", 0, y, 12, 8, [
        tgt(f'rate(node_network_transmit_bytes_total{{device="br0"}}[{RI}]) * 8', "br0 → clients", "A"),
        tgt(f'rate(node_network_receive_bytes_total{{device="br0"}}[{RI}]) * 8', "br0 ← clients", "B"),
        tgt(f'rate(node_network_transmit_bytes_total{{device="br57"}}[{RI}]) * 8', "br57 → clients", "C"),
        tgt(f'rate(node_network_receive_bytes_total{{device="br57"}}[{RI}]) * 8', "br57 ← clients", "D")],
        overrides=[color_override("br0 → clients", BLUE), color_override("br0 ← clients", PURPLE, **NEG_Y),
                   color_override("br57 → clients", "#41c6f2"), color_override("br57 ← clients", ORANGE, **NEG_Y)],
        desc="Bridge TX = traffic delivered to LAN clients, RX = traffic from clients. br0 and br57 do not overlap; "
             "do not add them to eth0 or Wi-Fi counters (same traffic seen at different layers)."))
    P.append(timeseries("Wired Ports · eth1", 12, y, 12, 8, [
        tgt(f'rate(node_network_transmit_bytes_total{{device="eth1"}}[{RI}]) * 8', "eth1 TX", "A"),
        tgt(f'rate(node_network_receive_bytes_total{{device="eth1"}}[{RI}]) * 8', "eth1 RX", "B")],
        overrides=[color_override("eth1 TX", BLUE), color_override("eth1 RX", PURPLE, **NEG_Y)],
        desc="eth1 is the LAN switch uplink inside br0 (eth1.52 is its VLAN 52 in br57, already included)."))
    y += 8
    P.append(piechart("Clients by Medium", 0, y, 6, 7, [tgt("sum by (medium) (asus_router_clients)", "{{medium}}", instant=True)],
                      desc="Inventory built from driver assoclist, bridge FDB (port eth1 = wired) and ARP."))
    P.append(piechart("Clients by Network", 6, y, 6, 7, [tgt("sum by (network) (asus_router_clients)", "{{network}}", instant=True)]))
    P.append(stat("DHCP Leases", 12, y, 4, 7, [tgt("asus_router_dhcp_leases", "leases", instant=True)], color_mode="value"))
    P.append(timeseries("Clients over Time", 16, y, 8, 7, [tgt("sum by (medium) (asus_router_clients)", "{{medium}}")],
                        unit="none", stack=True, fill=30, legend_calcs=("lastNotNull", "max"),
                        desc="node_arp_entries is not exported on this firmware; inventory comes from asus_exporter."))
    y += 7

    # ------------------------------------------------------------------ 4 Wireless
    P.append(row("Wireless Monitoring", y)); y += 1
    ASSOC = "* on(mac) group_left() (max by (mac) (asus_router_wifi_client_associated) == 1)"
    P.append(bt("wifilink", 0, y, 24, 10, [
        tgt(f"max by (mac, name, band, wifi_generation) ({HOST.replace('max by (mac, name)', 'max by (mac, name, band, wifi_generation)')}) {ASSOC}",
            ref="A", fmt="table", instant=True),
        tgt(f"max by (mac) (asus_router_wifi_client_rssi_dbm) {ASSOC}", ref="B", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_tx_rate_bps)", ref="C", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_rx_rate_bps)", ref="D", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_max_rate_bps)", ref="E", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_link_bandwidth_mhz)", ref="F", fmt="table", instant=True),
        tgt("100 * sum by (mac) (rate(asus_router_wifi_client_transmit_retries_total[10m]))"
            " / clamp_min(sum by (mac) (rate(asus_router_wifi_client_transmit_packets_total[10m])), 1)", ref="G", fmt="table", instant=True),
        tgt("sum by (mac) (rate(asus_router_wifi_client_transmit_bytes_total[10m]) + rate(asus_router_wifi_client_receive_bytes_total[10m])) * 8",
            ref="H", fmt="table", instant=True)]))
    y += 10
    radio_tf = [
        join("radio"),
        organize({"band": "Band", "channel": "Channel", "width_mhz": "Width (MHz)", "Value #B": "Busy",
                  "Value #C": "Interference", "Value #D": "Temp", "Value #E": "Noise", "Value #F": "Clients",
                  "radio": "Radio"},
                 exclude=("Time", "Time 1", "Time 2", "Time 3", "Time 4", "Time 5", "Time 6", "Value #A"),
                 order=["radio", "band", "channel", "width_mhz", "Value #F", "Value #B", "Value #C", "Value #D", "Value #E"]),
    ]
    P.append(table("Radios", 0, y, 12, 6, [
        tgt("max by (radio, band, channel, width_mhz) (asus_router_wifi_radio_info)", ref="A", fmt="table", instant=True),
        tgt('max by (radio) (asus_router_wifi_channel_utilization_ratio{type="busy"})', ref="B", fmt="table", instant=True),
        tgt('sum by (radio) (asus_router_wifi_channel_utilization_ratio{type=~"obss|nocat"})', ref="C", fmt="table", instant=True),
        tgt("max by (radio) (asus_router_wifi_radio_temperature_celsius)", ref="D", fmt="table", instant=True),
        tgt("max by (radio) (asus_router_wifi_radio_noise_dbm)", ref="E", fmt="table", instant=True),
        tgt("sum by (radio) (asus_router_wifi_bss_associated_clients)", ref="F", fmt="table", instant=True)],
        radio_tf,
        # No fixed column widths: the columns share the panel width, so the table follows the panel when resized.
        overrides=[name_override("Busy", {"unit": "percentunit", "custom.cellOptions": {"type": "color-background", "mode": "gradient"},
                                          "thresholds": thresholds((None, GREEN), (0.5, YELLOW), (0.8, RED))}),
                   name_override("Interference", {"unit": "percentunit"}),
                   name_override("Temp", {"unit": "celsius", "custom.cellOptions": {"type": "color-text"},
                                          "thresholds": thresholds((None, GREEN), (75, YELLOW), (90, RED))}),
                   name_override("Noise", {"unit": "dBm"})],
        desc="Channel/width from 'wl chanspec', busy and interference (OBSS + non-Wi-Fi) from 'wl chanim_stats', "
             "PHY temperature, noise floor and driver-listed stations per radio."))
    # Grafana gives every table column at least 150 px: 9 columns would need 1350 px and overflow the panel.
    # A small minimum lets the columns share the panel width and follow it when the panel is resized.
    P[-1]["fieldConfig"]["defaults"]["custom"]["minWidth"] = 45
    P.append(table("BSS / SSIDs", 12, y, 12, 6, [
        tgt("max by (ifname, radio, band, ssid, bridge) (asus_router_wifi_bss_info)", ref="A", fmt="table", instant=True),
        tgt("max by (ifname) (asus_router_wifi_bss_up)", ref="B", fmt="table", instant=True),
        tgt("max by (ifname) (asus_router_wifi_bss_associated_clients)", ref="C", fmt="table", instant=True)],
        [join("ifname"),
         organize({"ifname": "BSS", "radio": "Radio", "band": "Band", "ssid": "SSID", "bridge": "Bridge",
                   "Value #B": "State", "Value #C": "Clients"},
                  exclude=("Time", "Time 1", "Time 2", "Time 3", "Value #A"),
                  order=["ifname", "ssid", "band", "radio", "bridge", "Value #B", "Value #C"])],
        # The AiMesh/SDN backhaul BSS has a random 32-hex-digit hidden SSID: shown as a short label so it does not
        # widen the table.
        overrides=[name_override("State", {"mappings": UPDOWN, "custom.cellOptions": {"type": "color-text"}}),
                   name_override("SSID", {"mappings": [{"type": "regex", "options": {
                       "pattern": "^[0-9A-Fa-f]{24,}$", "result": {"text": "hidden backhaul", "index": 0}}}]})],
        desc="Only interfaces that answer 'wl bss'. wlX.0 / wlX.52 are virtual netdevs without a wl adapter."))
    P[-1]["fieldConfig"]["defaults"]["custom"]["minWidth"] = 45
    y += 6
    P.append(timeseries("Channel Busy", 0, y, 8, 7, [
        tgt('asus_router_wifi_channel_utilization_ratio{type="busy"}', "{{band}}")],
        unit="percentunit", fill=10, min_=0, max_=1))
    P.append(timeseries("Interference (OBSS + non-Wi-Fi)", 8, y, 8, 7, [
        tgt('sum by (band) (asus_router_wifi_channel_utilization_ratio{type=~"obss|nocat"})', "{{band}}")],
        unit="percentunit", fill=10, min_=0))
    P.append(timeseries("Radio Temperature", 16, y, 8, 7, [
        tgt("asus_router_wifi_radio_temperature_celsius", "{{band}}")], unit="celsius", fill=0))
    y += 7
    wl_tgts, wl_ovr = [], []
    for i, (rgx, band, col) in enumerate((("wl0", "2.4 GHz", ORANGE), ("wl1", "5 GHz", BLUE), ("wl2", "6 GHz", PURPLE))):
        wl_tgts.append(tgt(f'sum(rate(node_network_transmit_bytes_total{{device=~"{rgx}\\\\.[0-9]+"}}[{RI}])) * 8', f"{band} TX", chr(65 + 2 * i)))
        wl_tgts.append(tgt(f'sum(rate(node_network_receive_bytes_total{{device=~"{rgx}\\\\.[0-9]+"}}[{RI}])) * 8', f"{band} RX", chr(66 + 2 * i)))
        wl_ovr += [color_override(f"{band} TX", col), color_override(f"{band} RX", col, **NEG_Y)]
    P.append(timeseries("Wi-Fi Throughput by Band", 0, y, 12, 8, wl_tgts, overrides=wl_ovr,
                        desc="Sum of BSS interfaces wlX.Y per radio (radio parents carry ~0 and are excluded). "
                             "TX = to Wi-Fi clients (above), RX = from clients (below)."))
    P.append(timeseries("Wi-Fi Clients by Band", 12, y, 6, 8, [
        tgt('sum by (band) (asus_router_wifi_clients_detected{state="associated"})', "{{band}}")],
        unit="none", stack=True, fill=40, legend_calcs=("lastNotNull", "max")))
    P.append(timeseries("Noise Floor", 18, y, 6, 8, [tgt("asus_router_wifi_radio_noise_dbm", "{{band}}")],
                        unit="dBm", fill=0, legend_calcs=("mean", "lastNotNull")))
    y += 8

    # ------------------------------------------------------------------ 5 Clients
    P.append(row("Connected Clients", y)); y += 1
    cstats = [
        ("Associated", 'sum(asus_router_wifi_clients_detected{state="associated"}) or vector(0)', GREEN,
         "Listed by the driver ('wl assoclist'): reliable association state."),
        ("Recent (networkmap)", 'sum(asus_router_wifi_clients_detected{state="recent"}) or vector(0)', BLUE,
         "networkmap 'ts' within the recent threshold (default 300 s). Not proof of association."),
        ("Registered (networkmap)", 'sum(asus_router_wifi_clients_detected{state="registered"}) or vector(0)', GREY,
         "Entries in /tmp/allwclientlist.json."),
        ("Wi-Fi with IP", 'sum(asus_router_wifi_clients_detected{state="with_ip"}) or vector(0)', PURPLE,
         "IP resolved from DHCP leases, ARP or clientlist.json (MLO clients via mld_mac)."),
        ("Wired", 'sum(asus_router_clients{medium="wired"}) or vector(0)', ORANGE,
         "MACs learnt on eth1 in the bridge FDB within the threshold."),
        ("Total Inventory", 'sum(asus_router_clients) or vector(0)', "#41c6f2",
         "Union of Wi-Fi, FDB and ARP. 'unknown' medium = seen in ARP only."),
    ]
    for i, (t, e, c, d) in enumerate(cstats):
        P.append(stat(t, i * 4, y, 4, 3, [tgt(e, t, instant=True)], fixed_color=c, desc=d, graph=False))
    y += 3
    P.append(stat("New devices · 24 h", 0, y, 4, 6, [tgt("max(asus_router_clients_new_24h)", ref="A", instant=True)],
                  decimals=0, steps=[(None, GREEN), (1, ORANGE)],
                  desc="Devices first seen in the last 24 h. Devices present when the registry started count as known."))
    P.append(stat("Unnamed devices · 24 h", 0, y + 3, 4, 3, [tgt("max(asus_router_clients_unnamed_24h)", ref="A", instant=True)],
                  decimals=0, steps=[(None, GREEN), (1, ORANGE)],
                  desc="Devices seen in the last 24 h with no name in custom_clientlist, networkmap or DHCP."))
    P[-2]["gridPos"]["h"] = 3
    P.append(table("New & Unnamed Devices · 24 h", 4, y, 20, 6, [
        tgt("max by (mac, name, ip, medium, reasons, private_mac) (asus_router_client_attention)", ref="A", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_client_first_seen_timestamp_seconds) * 1000 and on(mac) asus_router_client_attention",
            ref="B", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_client_last_seen_timestamp_seconds) * 1000 and on(mac) asus_router_client_attention",
            ref="C", fmt="table", instant=True),
        # New devices only: connection (SSID and band), OS from nmap or the firmware, open ports (collector + nmap).
        tgt("max by (mac, connection, os, os_source, vendor, open_ports) (asus_router_client_new_info)", ref="D", fmt="table", instant=True)],
        [join("mac"),
         organize({"name": "Device", "mac": "MAC", "ip": "Last IP", "medium": "Medium", "reasons": "Why",
                   "private_mac": "Private MAC", "Value #B": "First seen", "Value #C": "Last seen",
                   "connection": "Connection", "os": "OS", "os_source": "OS from", "vendor": "Vendor", "open_ports": "Open ports"},
                  exclude=("Value #A", "Value #D", "Time", "Time 1", "Time 2", "Time 3", "Time 4"),
                  order=["name", "reasons", "connection", "os", "os_source", "vendor", "open_ports", "mac", "ip",
                         "medium", "private_mac", "Value #B", "Value #C"])],
        sort_by=("First seen", True),
        overrides=[name_override("First seen", {"unit": "dateTimeFromNow"}),
                   name_override("Last seen", {"unit": "dateTimeFromNow"}),
                   name_override("Why", {"custom.cellOptions": {"type": "color-text"}, "color": {"mode": "fixed", "fixedColor": ORANGE}}),
                   name_override("Private MAC", {"custom.width": 100}), name_override("Medium", {"custom.width": 90})],
        desc="Devices seen in the last 24 h that appeared for the first time or have no name. New devices are scanned once "
             "with nmap from the router (OS and open ports, about a minute after they appear). Name them in the router "
             "(Network Map > client > name) so they appear with that name everywhere. 'Private MAC' = randomised address "
             "(phones and tablets use one per network)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "No new or unnamed devices in the last 24 h"
    y += 6
    ctf = [
        join("mac"),
        organize({"name": "Client", "ip": "IP", "mac": "MAC", "medium": "Medium", "interface": "Interface",
                  "band": "Band", "network": "Network", "Value #B": "RSSI", "Value #C": "Down",
                  "Value #D": "Up", "Value #E": "PHY TX", "Value #F": "PHY RX", "Value #G": "Connected",
                  "Value #H": "Idle", "Value #I": "Conns"},
                 exclude=tuple(["Value #A"] + [f"Time {i}" for i in range(1, 12)] + ["Time"]),
                 order=["name", "ip", "mac", "medium", "interface", "band", "network", "Value #B", "Value #C",
                        "Value #D", "Value #E", "Value #F", "Value #G", "Value #H", "Value #I"]),
    ]
    P.append(table("Clients", 0, y, 24, 10, [
        tgt("max by (mac, name, ip, medium, interface, band, network) (asus_router_client_info)", ref="A", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_rssi_dbm)", ref="B", fmt="table", instant=True),
        tgt("max by (mac) (rate(asus_router_wifi_client_transmit_bytes_total[5m]) * 8)", ref="C", fmt="table", instant=True),
        tgt("max by (mac) (rate(asus_router_wifi_client_receive_bytes_total[5m]) * 8)", ref="D", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_tx_rate_bps)", ref="E", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_rx_rate_bps)", ref="F", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_connected_seconds)", ref="G", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_idle_seconds)", ref="H", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_client_connections)", ref="I", fmt="table", instant=True)],
        ctf, sort_by=("Down", True),
        overrides=[
            name_override("RSSI", {"unit": "dBm", "custom.cellOptions": {"type": "color-background", "mode": "gradient"},
                                   "thresholds": thresholds(*RSSI_STEPS), "custom.width": 80}),
            name_override("Down", {"unit": "bps", "custom.cellOptions": {"type": "gauge", "mode": "basic", "valueDisplayMode": "text"},
                                   "color": {"mode": "fixed", "fixedColor": BLUE}}),
            name_override("Up", {"unit": "bps", "custom.cellOptions": {"type": "gauge", "mode": "basic", "valueDisplayMode": "text"},
                                 "color": {"mode": "fixed", "fixedColor": PURPLE}}),
            name_override("PHY TX", {"unit": "bps"}), name_override("PHY RX", {"unit": "bps"}),
            name_override("Connected", {"unit": "dtdurations", "decimals": 0}),
            name_override("Idle", {"unit": "s"}),
            name_override("Medium", {"custom.width": 90}), name_override("MAC", {"custom.width": 150}),
        ],
        desc="Down/Up = Wi-Fi station counters (AP→client / client→AP). Wired clients have no per-device counters on "
             "this router, so those cells stay empty. Conns = conntrack entries originated by the client's IPv4."))
    y += 10
    P.append(timeseries("RSSI by Client", 0, y, 12, 8, [
        tgt(f'max by (mac) (asus_router_wifi_client_rssi_dbm) * on(mac) group_left(name) {HOST}', "{{name}}")],
        unit="dBm", fill=0, min_=-95, max_=-30, legend_calcs=("min", "mean", "lastNotNull"), legend_place="right"))
    P.append(table("networkmap Registry", 12, y, 12, 8, [
        tgt(f"max by (mac, name, ifname, band, auth, wifi_generation) (asus_router_wifi_client_info)", ref="A", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_associated)", ref="B", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_recent)", ref="C", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_last_seen_timestamp_seconds) * 1000", ref="D", fmt="table", instant=True),
        tgt("max by (mac) (asus_router_wifi_client_mlo_active)", ref="E", fmt="table", instant=True)],
        [join("mac"),
         organize({"name": "Client", "mac": "MAC", "ifname": "BSS", "band": "Band", "auth": "Auth",
                   "wifi_generation": "PHY", "Value #B": "Associated", "Value #C": "Recent",
                   "Value #D": "networkmap ts", "Value #E": "MLO active"},
                  exclude=tuple(["Value #A", "Time"] + [f"Time {i}" for i in range(1, 7)]),
                  order=["name", "mac", "ifname", "band", "wifi_generation", "auth", "Value #B", "Value #C", "Value #D", "Value #E"])],
        overrides=[
            name_override("Associated", {"mappings": [{"type": "value", "options": {
                "1": {"text": "yes (driver)", "color": GREEN, "index": 0},
                "0": {"text": "no (driver)", "color": RED, "index": 1}}}],
                "custom.cellOptions": {"type": "color-text"}, "noValue": "unknown"}),
            name_override("Recent", {"mappings": [{"type": "value", "options": {
                "1": {"text": "recent", "color": BLUE, "index": 0},
                "0": {"text": "stale", "color": GREY, "index": 1}}}], "custom.cellOptions": {"type": "color-text"}}),
            name_override("networkmap ts", {"unit": "dateTimeFromNow"}),
        ],
        desc="Registered = present in allwclientlist.json; Recent = 'ts' within threshold; Associated comes only "
             "from the driver. A stale networkmap entry is not reported as a disconnection."))
    y += 8

    # ------------------------------------------------------------------ 6 Network traffic
    P.append(row("Network Traffic", y)); y += 1
    P.append(timeseries("Traffic by Segment · towards clients", 0, y, 12, 8, [
        tgt(f'rate(node_network_receive_bytes_total{{device="eth0"}}[{RI}]) * 8', "WAN download (eth0 RX)", "A"),
        tgt(f'sum(rate(node_network_transmit_bytes_total{{device=~"br0|br57"}}[{RI}])) * 8', "LAN bridges TX", "B"),
        tgt(f'sum(rate(node_network_transmit_bytes_total{{device=~"wl[0-9]+\\\\.[0-9]+"}}[{RI}])) * 8', "Wi-Fi TX (BSS)", "C"),
        tgt(f'rate(node_network_transmit_bytes_total{{device="eth1"}}[{RI}]) * 8', "Wired TX (eth1)", "D")],
        fill=0, overrides=[color_override("WAN download (eth0 RX)", BLUE), color_override("LAN bridges TX", GREEN),
                           color_override("Wi-Fi TX (BSS)", PURPLE), color_override("Wired TX (eth1)", ORANGE)],
        desc="Same traffic observed at successive layers; series overlap by design and are NOT summed. "
             "LAN bridges ≈ Wi-Fi + wired; WAN download ≈ LAN bridges for Internet traffic."))
    P.append(timeseries("Traffic by Segment · from clients", 12, y, 12, 8, [
        tgt(f'rate(node_network_transmit_bytes_total{{device="eth0"}}[{RI}]) * 8', "WAN upload (eth0 TX)", "A"),
        tgt(f'sum(rate(node_network_receive_bytes_total{{device=~"br0|br57"}}[{RI}])) * 8', "LAN bridges RX", "B"),
        tgt(f'sum(rate(node_network_receive_bytes_total{{device=~"wl[0-9]+\\\\.[0-9]+"}}[{RI}])) * 8', "Wi-Fi RX (BSS)", "C"),
        tgt(f'rate(node_network_receive_bytes_total{{device="eth1"}}[{RI}]) * 8', "Wired RX (eth1)", "D")],
        fill=0, overrides=[color_override("WAN upload (eth0 TX)", BLUE), color_override("LAN bridges RX", GREEN),
                           color_override("Wi-Fi RX (BSS)", PURPLE), color_override("Wired RX (eth1)", ORANGE)]))
    y += 8
    P.append(timeseries("Wi-Fi Client Download", 0, y, 12, 9, [
        tgt(f'rate(asus_router_wifi_client_transmit_bytes_total[{RI}]) * 8 * on(mac) group_left(name) {HOST}', "{{name}}")],
        stack=True, fill=35, legend_place="right", legend_calcs=("mean", "max"),
        desc="Per-station AP→client bytes from 'wl sta_info'."))
    P.append(timeseries("Wi-Fi Client Upload", 12, y, 12, 9, [
        tgt(f'rate(asus_router_wifi_client_receive_bytes_total[{RI}]) * 8 * on(mac) group_left(name) {HOST}', "{{name}}")],
        stack=True, fill=35, legend_place="right", legend_calcs=("mean", "max")))
    y += 9
    P.append(bargauge("Top Clients · selected period", 0, y, 24, 7, [
        tgt(f'topk(10, (increase(asus_router_wifi_client_transmit_bytes_total[$__range]) + increase(asus_router_wifi_client_receive_bytes_total[$__range])) '
            f'* on(mac) group_left(name) {HOST})', "{{name}}", instant=True)],
        unit="decbytes", color_mode="continuous-BlPu", mode="gradient",
        desc="Wi-Fi clients with the most traffic (download + upload) in the period chosen in the time picker at the top right: 24 h by default, 7 d if you pick Last 7 days, and so on."))
    y += 7

    # ------------------------------------------------------------------ 7 System
    P.append(row("System Monitoring", y)); y += 1
    P.append(gauge("CPU", 0, y, 4, 6, [tgt(f'1 - avg(rate(node_cpu_seconds_total{{mode="idle"}}[{RI}]))', "CPU")]))
    P.append(gauge("Memory", 4, y, 4, 6, [tgt("1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes", "RAM")],
                   steps=[(None, GREEN), (0.8, YELLOW), (0.92, RED)]))
    P.append(gauge("USB Storage", 8, y, 4, 6, [tgt('1 - node_filesystem_avail_bytes{mountpoint="/tmp/mnt/asus"} / node_filesystem_size_bytes{mountpoint="/tmp/mnt/asus"}', "USB")]))
    P.append(gauge("Swap", 12, y, 4, 6, [tgt("1 - node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes", "swap")],
                   steps=[(None, GREEN), (0.5, YELLOW), (0.8, RED)]))
    P.append(stat("Collector Age", 16, y, 4, 3, [tgt("time() - asus_router_collector_last_success_timestamp_seconds", "age", instant=True)],
                  unit="s", steps=[(None, GREEN), (180, YELLOW), (300, RED)], decimals=0,
                  desc="Seconds since asus_exporter.py last wrote metrics (cron runs every minute)."))
    P.append(stat("Failed Sources", 20, y, 4, 3, [tgt("count(asus_router_collector_source_up == 0) or vector(0)", "failed", instant=True)],
                  steps=[(None, GREEN), (1, RED)], decimals=0))
    P.append(stat("Collector Duration", 16, y + 3, 4, 3, [tgt("asus_router_collector_scrape_duration_seconds", "duration", instant=True)],
                  unit="s", decimals=2, steps=[(None, GREEN), (10, YELLOW), (30, RED)]))
    P.append(stat("Load (1m)", 20, y + 3, 4, 3, [tgt("node_load1", "load1", instant=True)], decimals=2,
                  steps=[(None, GREEN), (3, YELLOW), (4, RED)]))
    y += 6
    P.append(timeseries("CPU per Core", 0, y, 8, 7, [
        tgt(f'1 - rate(node_cpu_seconds_total{{mode="idle"}}[{RI}])', "cpu{{cpu}}")], unit="percentunit", fill=5, min_=0, max_=1))
    P.append(timeseries("Memory", 8, y, 8, 7, [
        tgt("node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes", "Used", "A"),
        tgt("node_memory_Cached_bytes + node_memory_Buffers_bytes", "Cache/Buffers", "B"),
        tgt("node_memory_MemAvailable_bytes", "Available", "C")], unit="bytes", fill=10))
    P.append(timeseries("Temperatures", 16, y, 8, 7, [
        tgt("node_thermal_zone_temp", "SoC {{zone}} ({{type}})", "A"),
        tgt("asus_router_wifi_radio_temperature_celsius", "Radio {{band}}", "B")], unit="celsius", fill=0))
    y += 7
    P.append(timeseries("Load Average", 0, y, 8, 6, [
        tgt("node_load1", "1m", "A"), tgt("node_load5", "5m", "B"), tgt("node_load15", "15m", "C")], unit="none", fill=5))
    P.append(state_timeline("Collector Sources", 8, y, 16, 6, [tgt("asus_router_collector_source_up", "{{source}}")],
                            mappings=UPDOWN, desc="Per-source health of asus_exporter.py."))
    y += 6

    # ------------------------------------------------------------------ 8 Connections
    P.append(row("Connections Monitoring", y)); y += 1
    P.append(gauge("Conntrack Usage", 0, y, 5, 7, [tgt("asus_router_conntrack_entries / asus_router_conntrack_limit", "usage")],
                   steps=[(None, GREEN), (0.6, YELLOW), (0.85, RED)]))
    P.append(stat("Active Connections", 5, y, 5, 7, [tgt("asus_router_conntrack_entries", "entries")], graph=True, decimals=0,
                  desc="nf_conntrack_count. Limit: asus_router_conntrack_limit."))
    P.append(timeseries("Connections by Protocol", 10, y, 14, 7, [
        tgt("asus_router_conntrack_entries_by_protocol", "{{family}} {{protocol}}")], unit="none", stack=True, fill=35))
    y += 7
    P.append(bargauge("Connections by Client", 0, y, 10, 8, [
        tgt(f"topk(10, asus_router_client_connections * on(mac) group_left(name) {CHOST})", "{{name}}", instant=True)],
        unit="none", color_mode="continuous-GrYlRd", mode="gradient",
        desc="Conntrack entries whose original source is the client's IPv4."))
    P.append(timeseries("TCP States", 10, y, 14, 8, [tgt("asus_router_conntrack_tcp_entries_by_state", "{{state}}")],
                        unit="none", stack=True, fill=30, legend_place="right"))
    y += 8

    # ------------------------------------------------------------------ 9 Historical
    P.append(row("Historical Traffic", y)); y += 1
    hist_tf = lambda key: [  # noqa: E731
        join(key),
        organize({"Value #A": "Download", "Value #B": "Upload", key: key.capitalize()},
                 exclude=("Time", "Time 1", "Time 2")),
        {"id": "sortBy", "options": {"sort": [{"field": key.capitalize(), "desc": False}]}},
    ]
    hist_ovr = [color_override("Download", BLUE), color_override("Upload", PURPLE)]
    P.append(barchart("Daily WAN Traffic · RSTATS", 0, y, 16, 9, [
        tgt('sum by (date) (asus_router_rstats_daily_bytes{direction="download"})', ref="A", fmt="table", instant=True),
        tgt('sum by (date) (asus_router_rstats_daily_bytes{direction="upload"})', ref="B", fmt="table", instant=True)],
        hist_tf("date"), xfield="Date", overrides=hist_ovr,
        desc="Firmware traffic history (Tomato RSTATS, source INTERNET), last 62 days. Saved by rstats roughly hourly."))
    P.append(barchart("Monthly WAN Traffic · RSTATS", 16, y, 8, 9, [
        tgt('sum by (month) (asus_router_rstats_monthly_bytes{direction="download"})', ref="A", fmt="table", instant=True),
        tgt('sum by (month) (asus_router_rstats_monthly_bytes{direction="upload"})', ref="B", fmt="table", instant=True)],
        hist_tf("month"), xfield="Month", overrides=hist_ovr))
    y += 9
    P.append(stat("Today", 0, y, 4, 4, [
        tgt('increase(node_network_receive_bytes_total{device="eth0"}[$__range])', "↓", "A", instant=True),
        tgt('increase(node_network_transmit_bytes_total{device="eth0"}[$__range])', "↑", "B", instant=True)],
        unit="decbytes", text_mode="value_and_name", timeFrom="now/d", hideTimeOverride=False,
        overrides=[color_override("↓", BLUE), color_override("↑", PURPLE)], orientation="horizontal"))
    P.append(stat("Last 7 days", 4, y, 4, 4, [
        tgt('increase(node_network_receive_bytes_total{device="eth0"}[7d])', "↓", "A", instant=True),
        tgt('increase(node_network_transmit_bytes_total{device="eth0"}[7d])', "↑", "B", instant=True)],
        unit="decbytes", text_mode="value_and_name",
        overrides=[color_override("↓", BLUE), color_override("↑", PURPLE)], orientation="horizontal"))
    P.append(stat("Last 30 days", 8, y, 4, 4, [
        tgt('increase(node_network_receive_bytes_total{device="eth0"}[30d])', "↓", "A", instant=True),
        tgt('increase(node_network_transmit_bytes_total{device="eth0"}[30d])', "↑", "B", instant=True)],
        unit="decbytes", text_mode="value_and_name",
        overrides=[color_override("↓", BLUE), color_override("↑", PURPLE)], orientation="horizontal",
        desc="Limited by Prometheus retention (30 days)."))
    P.append(timeseries("Daily WAN Volume · Prometheus", 12, y, 12, 8, [
        tgt('increase(node_network_receive_bytes_total{device="eth0"}[1d])', "Download", "A", interval="1d"),
        tgt('increase(node_network_transmit_bytes_total{device="eth0"}[1d])', "Upload", "B", interval="1d")],
        unit="decbytes", draw="bars", fill=70, timeFrom="30d", legend_calcs=("sum", "mean"),
        overrides=[color_override("Download", BLUE), color_override("Upload", PURPLE)],
        desc="Rolling 24 h volume sampled daily from eth0 counters (Prometheus, 30-day retention)."))
    P.append(timeseries("WAN Throughput · long range", 0, y + 4, 12, 4, [
        tgt('avg_over_time((rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8)[1h:5m])', "Download (1h avg)", "A"),
        tgt('avg_over_time((rate(node_network_transmit_bytes_total{device="eth0"}[5m]) * 8)[1h:5m])', "Upload (1h avg)", "B")],
        fill=20, timeFrom="7d", legend_mode="list", legend_calcs=(),
        overrides=[color_override("Download (1h avg)", BLUE), color_override("Upload (1h avg)", PURPLE)]))
    y += 8
    # Calendar month: totals from RSTATS (firmware, hourly saves), per client from Prometheus counters.
    MCUR = 'sum(asus_router_wan_month_bytes{period="current"})'
    P.append(stat("This month", 0, y, 4, 4, [
        tgt('sum(asus_router_wan_month_bytes{period="current",direction="download"})', "↓", "A", instant=True),
        tgt('sum(asus_router_wan_month_bytes{period="current",direction="upload"})', "↑", "B", instant=True)],
        unit="decbytes", text_mode="value_and_name", orientation="horizontal",
        overrides=[color_override("↓", BLUE), color_override("↑", PURPLE)],
        desc="Calendar month to date, WAN (RSTATS, saved by the firmware about every hour)."))
    P.append(stat("Projected this month", 4, y, 4, 4, [
        tgt(f"{MCUR} / max(asus_router_wan_month_elapsed_ratio > 0.02)", "Projected", "A", instant=True)],
        unit="decbytes", fixed_color=YELLOW,
        desc="Month to date divided by the fraction of the month elapsed (shown from the second day of the month)."))
    P.append(stat("Last month", 8, y, 4, 4, [
        tgt('sum(asus_router_wan_month_bytes{period="previous",direction="download"})', "↓", "A", instant=True),
        tgt('sum(asus_router_wan_month_bytes{period="previous",direction="upload"})', "↑", "B", instant=True)],
        unit="decbytes", text_mode="value_and_name", orientation="horizontal",
        overrides=[color_override("↓", BLUE), color_override("↑", PURPLE)]))
    P.append(stat("Daily average · this month", 0, y + 4, 6, 4, [
        tgt(f"{MCUR} / (max(asus_router_wan_month_elapsed_ratio) * max(asus_router_wan_month_days))", "Per day", "A", instant=True)],
        unit="decbytes", fixed_color=BLUE))
    P.append(stat("Projected vs last month", 6, y + 4, 6, 4, [
        tgt(f'({MCUR} / max(asus_router_wan_month_elapsed_ratio > 0.02)) / sum(asus_router_wan_month_bytes{{period="previous"}}) - 1',
            "Change", "A", instant=True)],
        unit="percentunit", decimals=0, steps=[(None, GREEN), (0.1, YELLOW), (0.3, ORANGE)],
        desc="Projected total for this month compared with last month's total."))
    P.append(bargauge("Clients · this month", 12, y, 12, 8, [
        tgt("topk(10, " + named('sum by (mac) (asus_router_client_month_bytes{period="current"})') + ")", "{{name}}", "A", instant=True)],
        unit="decbytes", desc="Download + upload per client in the calendar month. The collector adds every 10-minute bucket of"
                              " the ASUS Traffic Analyzer (app_sum.db) once to /opt/var/lib/asus_exporter/client_month.json, so"
                              " the total does not depend on the firmware or Prometheus retention. December 2026 starts on"
                              " Dec 2 22:00: the Traffic Analyzer history had no rows before that."))
    y += 8

    # ------------------------------------------------------------------ 10 Interfaces
    P.append(row("Interface Statistics", y)); y += 1
    IFRE = 'device=~"eth[0-9.]+|br[0-9]+|wl[0-9.]+|vlan[0-9]+|bcmsw"'
    P.append(table("Interfaces", 0, y, 24, 10, [
        tgt("max by (device, role, traffic_group, band, bridge) (asus_router_interface_info)", ref="A", fmt="table", instant=True),
        tgt(f"max by (device) (node_network_up{{{IFRE}}})", ref="B", fmt="table", instant=True),
        tgt(f"sum by (device) (rate(node_network_receive_bytes_total{{{IFRE}}}[5m])) * 8", ref="C", fmt="table", instant=True),
        tgt(f"sum by (device) (rate(node_network_transmit_bytes_total{{{IFRE}}}[5m])) * 8", ref="D", fmt="table", instant=True),
        tgt(f"max by (device) (node_network_receive_bytes_total{{{IFRE}}})", ref="E", fmt="table", instant=True),
        tgt(f"max by (device) (node_network_transmit_bytes_total{{{IFRE}}})", ref="F", fmt="table", instant=True),
        tgt(f"sum by (device) (increase(node_network_receive_errs_total{{{IFRE}}}[1h]) + increase(node_network_transmit_errs_total{{{IFRE}}}[1h]))", ref="G", fmt="table", instant=True),
        tgt(f"sum by (device) (increase(node_network_receive_drop_total{{{IFRE}}}[1h]) + increase(node_network_transmit_drop_total{{{IFRE}}}[1h]))", ref="H", fmt="table", instant=True),
        tgt(f"max by (device) (node_network_mtu_bytes{{{IFRE}}})", ref="I", fmt="table", instant=True)],
        [join("device", "outer"),
         organize({"device": "Interface", "role": "Role", "traffic_group": "Counted as", "band": "Band", "bridge": "Bridge",
                   "Value #B": "Link", "Value #C": "RX rate", "Value #D": "TX rate", "Value #E": "RX total",
                   "Value #F": "TX total", "Value #G": "Errors 1h", "Value #H": "Drops 1h", "Value #I": "MTU"},
                  exclude=tuple(["Value #A", "Time"] + [f"Time {i}" for i in range(1, 11)]),
                  order=["device", "role", "traffic_group", "band", "bridge", "Value #B", "Value #C", "Value #D",
                         "Value #E", "Value #F", "Value #G", "Value #H", "Value #I"])],
        sort_by=("RX rate", True),
        overrides=[name_override("Link", {"mappings": UPDOWN, "custom.cellOptions": {"type": "color-text"}}),
                   name_override("RX rate", {"unit": "bps", "custom.cellOptions": {"type": "gauge", "mode": "basic", "valueDisplayMode": "text"},
                                             "color": {"mode": "fixed", "fixedColor": BLUE}}),
                   name_override("TX rate", {"unit": "bps", "custom.cellOptions": {"type": "gauge", "mode": "basic", "valueDisplayMode": "text"},
                                             "color": {"mode": "fixed", "fixedColor": PURPLE}}),
                   name_override("RX total", {"unit": "decbytes"}), name_override("TX total", {"unit": "decbytes"}),
                   name_override("Errors 1h", {"custom.cellOptions": {"type": "color-text"}, "thresholds": thresholds((None, GREEN), (1, RED))}),
                   name_override("Drops 1h", {"custom.cellOptions": {"type": "color-text"}, "thresholds": thresholds((None, GREEN), (1, ORANGE))})],
        desc="'Counted as' marks the non-overlapping counter families (wan, lan, wifi, wired); 'none' = aggregate, "
             "parent radio or virtual interface, shown for reference only."))
    y += 10
    P.append(timeseries("Selected Interfaces · RX", 0, y, 12, 8, [
        tgt(f'rate(node_network_receive_bytes_total{{device=~"$iface"}}[{RI}]) * 8', "{{device}}")],
        fill=5, legend_place="right", legend_calcs=("mean", "max")))
    P.append(timeseries("Selected Interfaces · TX", 12, y, 12, 8, [
        tgt(f'rate(node_network_transmit_bytes_total{{device=~"$iface"}}[{RI}]) * 8', "{{device}}")],
        fill=5, legend_place="right", legend_calcs=("mean", "max")))
    y += 8
    P.append(timeseries("Selected Interfaces · Packets", 0, y, 12, 7, [
        tgt(f'rate(node_network_receive_packets_total{{device=~"$iface"}}[{RI}])', "{{device}} RX", "A"),
        tgt(f'rate(node_network_transmit_packets_total{{device=~"$iface"}}[{RI}])', "{{device}} TX", "B")],
        unit="pps", fill=0, legend_place="right", legend_calcs=("mean", "max"),
        overrides=[regex_override(".* TX$", NEG_Y)]))
    P.append(timeseries("Selected Interfaces · Errors & Drops", 12, y, 12, 7, [
        tgt(f'rate(node_network_receive_errs_total{{device=~"$iface"}}[{RI}]) + rate(node_network_transmit_errs_total{{device=~"$iface"}}[{RI}])', "{{device}} errors", "A"),
        tgt(f'rate(node_network_receive_drop_total{{device=~"$iface"}}[{RI}]) + rate(node_network_transmit_drop_total{{device=~"$iface"}}[{RI}])', "{{device}} drops", "B")],
        unit="pps", fill=0, legend_place="right", legend_calcs=("mean", "max")))
    y += 7

    # ---------------------------------------------------------------- DNS · Pi-hole (pihole_* from pihole_nbx3)
    P.append(row("DNS · Pi-hole", y)); y += 1
    PH = 'job="pihole_nbx3"'
    for i, (title, expr, unit, steps, desc) in enumerate((
            ("Domains on blocklists", f"max(pihole_domains_blocked{{{PH}}})", "short", None, "Domains in Pi-hole's gravity database."),
            ("Blocklists", f"max(pihole_gravity_lists_total{{{PH}}})", "short", None, "Adlists configured in Pi-hole."),
            ("Unique domains · 24h", f"max(pihole_unique_domains{{{PH}}})", "short", None, "Different domains queried in the last 24 h."),
            ("Answered from cache", f'max(pihole_upstream_queries{{{PH},upstream="cache"}}) / sum(pihole_upstream_queries{{{PH}}})',
             "percentunit", None, "Share of the last 24 h queries Pi-hole answered from its cache."),
            ("Query rate", f"max(pihole_query_frequency{{{PH}}})", "reqps", None, "Queries per second reported by Pi-hole."),
            ("Pi-hole messages", f"max(pihole_messages_total{{{PH}}})", "short", [(None, GREEN), (1, ORANGE)],
             "Warnings in Pi-hole's diagnosis page (Tools > Pi-hole diagnosis); 0 = none."))):
        P.append(stat(title, i * 4, y, 4, 4, [tgt(expr, instant=True)], unit=unit, steps=steps, desc=desc))
    y += 4
    P.append(timeseries("Upstream DNS Response Time", 0, y, 12, 8, [
        tgt(f'pihole_upstream_response_time_seconds{{{PH},upstream!~"blocklist|cache"}}', "{{upstream}}")],
        unit="s", fill=8, legend_place="right", legend_calcs=("mean", "max", "lastNotNull"),
        desc="Average response time of each upstream DNS server, as measured by Pi-hole."))
    P.append(piechart("How Queries Were Answered · 24h", 12, y, 6, 8, [
        tgt(f"max by (upstream) (pihole_upstream_queries{{{PH}}}) > 0", "{{upstream}}", instant=True)],
        unit="short", desc="cache = Pi-hole's cache, blocklist = blocked, IP = forwarded to that upstream server."))
    P.append(bargauge("Query Types · 24h", 18, y, 6, 8, [
        tgt(f"sort_desc(max by (type) (pihole_query_type{{{PH}}}) > 0)", "{{type}}", instant=True)], unit="short"))
    y += 8
    P.append(bargauge("Reply Types · 24h", 0, y, 12, 7, [
        tgt(f"sort_desc(max by (type) (pihole_reply_type{{{PH}}}) > 0)", "{{type}}", instant=True)], unit="short",
        desc="IP / CNAME = answered, NODATA = name exists without that record type, NXDOMAIN = name does not exist."))
    P.append(timeseries("Pi-hole Queries & Blocked · 24h window", 12, y, 12, 7, [
        tgt(f"max(pihole_dns_queries_total{{{PH}}})", "Queries (last 24 h)", "A"),
        tgt(f"max(pihole_ads_blocked_total{{{PH}}})", "Blocked (last 24 h)", "B")],
        unit="short", fill=6, legend_calcs=("lastNotNull", "max"),
        overrides=[color_override("Queries (last 24 h)", BLUE), color_override("Blocked (last 24 h)", RED)],
        desc="Pi-hole's rolling 24 h counters over time."))
    y += 7

    # ---------------------------------------------------------------- Speedtest history
    P.append(row("Speedtest", y)); y += 1
    P.append(bt("speedhist", 0, y, 14, 11, [tgt("max(asus_router_speedtest_timestamp_seconds)", ref="A", fmt="table", instant=True)]))
    st_over = {"custom.lineInterpolation": "stepAfter", "custom.showPoints": "always", "custom.pointSize": 6}
    P.append(timeseries("Speedtest Results · 30 days", 14, y, 10, 6, [
        tgt("max(asus_router_speedtest_download_bps)", "Download", "A", interval="10m"),
        tgt("max(asus_router_speedtest_upload_bps)", "Upload", "B", interval="10m")],
        fill=0, legend_calcs=("lastNotNull", "min", "max"), timeFrom="30d",
        overrides=[color_override("Download", BLUE, **st_over), color_override("Upload", PURPLE, **st_over)],
        desc="Newest test result over time (the line steps when a new test finishes)."))
    P.append(timeseries("Speedtest Latency · 30 days", 14, y + 6, 10, 5, [
        tgt("max(asus_router_speedtest_latency_seconds)", "Ping", "A", interval="10m"),
        tgt("max(asus_router_speedtest_jitter_seconds)", "Jitter", "B", interval="10m")],
        unit="s", fill=0, legend_calcs=("lastNotNull", "max"), timeFrom="30d",
        overrides=[color_override("Ping", GREEN, **st_over), color_override("Jitter", ORANGE, **st_over)]))
    y += 11

    # ---------------------------------------------------------------- router and monitoring-stack health
    P.append(row("Router & Monitoring Health", y)); y += 1
    # (RAM and swap are in System Monitoring: these two places hold what that row does not show.)
    P.append(stat("Entware Updates", 0, y, 4, 4, [tgt("max(asus_router_entware_upgradable_packages)", instant=True)],
                  unit="short", decimals=0, steps=[(None, GREEN), (1, YELLOW), (10, ORANGE)],
                  desc="Entware packages with a newer version (checked daily at 04:40 by asus_entware_check.sh; "
                       "nothing is installed automatically). List: table 'Entware Updates' below. Update by hand: "
                       "opkg upgrade <package>, after the nightly backup."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not checked yet"
    P.append(stat("Last Copy to PC", 4, y, 4, 4, [
        tgt("time() - max(asus_router_backup_offsite_last_success_timestamp_seconds)", instant=True)],
        unit="s", decimals=0, steps=[(None, GREEN), (2 * 86400, ORANGE), (7 * 86400, RED)],
        desc="Time since the backups were last copied to the PC (tools/pull_backups.py, systemd timer 01:30). "
             "If the USB disk dies, this copy is the one to restore from."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Never copied"
    P.append(stat("Prometheus Storage", 8, y, 4, 4, [
        tgt("prometheus_tsdb_storage_blocks_bytes + prometheus_tsdb_wal_storage_size_bytes", instant=True)],
        unit="bytes", desc="Prometheus data on the USB disk (30-day retention)."))
    P.append(stat("Prometheus Series", 12, y, 4, 4, [tgt("prometheus_tsdb_head_series", instant=True)], unit="short"))
    P.append(stat("Scrape Targets Up", 16, y, 4, 4, [tgt("sum(up)", instant=True), tgt("count(up)", ref="B", instant=True)],
                  unit="short", text_mode="value", desc="Prometheus targets answering (node, Pi-hole exporter, Prometheus)."))
    P.append(stat("Prometheus History", 20, y, 4, 4, [
        tgt("time() - min(prometheus_tsdb_lowest_timestamp_seconds)", instant=True)],
        unit="s", decimals=1, desc="Age of the oldest data Prometheus holds (kept 30 days or 2 GB, whichever comes first)."))
    y += 4
    P.append(bargauge("Memory by Process", 0, y, 8, 9, [
        tgt("sort_desc(asus_router_process_pss_bytes)", "{{process}}", instant=True)], unit="bytes",
        desc="Memory of the monitoring stack and the main router daemons, summed by process name. PSS: memory shared "
             "between processes is split among them, so forked workers (pihole-FTL) are not counted several times."))
    P.append(timeseries("Monitoring Stack Memory", 8, y, 8, 9, [
        tgt('asus_router_process_pss_bytes{process=~"grafana|prometheus|pihole-FTL|node_exporter|pihole-exporter.*|asus_.*"}',
            "{{process}}")], unit="bytes", fill=0, legend_place="bottom", legend_calcs=("lastNotNull", "max")))
    P.append(timeseries("Scrape Duration by Job", 16, y, 8, 9, [
        tgt("scrape_duration_seconds", "{{job}}")], unit="s", fill=0, legend_calcs=("mean", "max")))
    y += 9

    # ---------------------------------------------------------------- Wi-Fi events (syslog) and security
    P.append(row("Wi-Fi Events & Security", y)); y += 1
    P.append(timeseries("Wi-Fi Connections & Disconnections", 0, y, 12, 8, [
        tgt('sum by (event) (increase(asus_router_wifi_events_total[1h]))', "{{event}}", interval="1h")],
        unit="short", draw="bars", fill=70, stack=True, legend_calcs=("sum",),
        overrides=[color_override("connect", GREEN), color_override("disconnect", ORANGE),
                   color_override("inactivity", YELLOW), color_override("deauth", RED), color_override("mlo_assoc_fail", PURPLE)],
        desc="Events per hour from the router syslog (hostapd). connect = associated, disconnect = left, "
             "inactivity = dropped after no traffic, mlo_assoc_fail = Wi-Fi 7 MLO association error."))
    ev = lambda e: named(f'sum by (mac) (increase(asus_router_wifi_events_total{{event=~"{e}"}}[$__range]))')
    P.append(table("Wi-Fi Events by Device · selected range", 12, y, 12, 8, [
        tgt(f"round({ev('connect')})", ref="A", fmt="table", instant=True),
        tgt(f"round({ev('disconnect')})", ref="B", fmt="table", instant=True),
        tgt(f"round({ev('inactivity|deauth')})", ref="C", fmt="table", instant=True),
        tgt(f"round({ev('mlo_assoc_fail')})", ref="D", fmt="table", instant=True),
        tgt("round(" + named("sum by (mac) (increase(asus_router_wifi_client_transmit_failures_total[$__range]))") + ")",
            ref="E", fmt="table", instant=True)],
        [join("name"),
         organize({"name": "Device", "Value #A": "Connects", "Value #B": "Disconnects", "Value #C": "Timeouts",
                   "Value #D": "MLO failures", "Value #E": "TX failures"},
                  exclude=("Time", "Time 1", "Time 2", "Time 3", "Time 4", "Time 5"),
                  order=["name", "Value #A", "Value #B", "Value #C", "Value #D", "Value #E"])],
        sort_by=("Connects", True),
        overrides=[name_override("Timeouts", {"custom.cellOptions": {"type": "color-text"}, "thresholds": thresholds((None, GREEN), (1, ORANGE))}),
                   name_override("MLO failures", {"custom.cellOptions": {"type": "color-text"}, "thresholds": thresholds((None, GREEN), (1, RED))}),
                   name_override("TX failures", {"custom.cellOptions": {"type": "color-text"}, "thresholds": thresholds((None, GREEN), (100, ORANGE))})],
        desc="Many connects per device = it keeps reconnecting (weak signal, roaming between bands or MAC rotation). "
             "TX failures = frames the router could not deliver to that station (driver counter)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "No Wi-Fi events in this range"
    y += 8
    P.append(stat("Failed Router Logins", 0, y, 4, 4, [
        tgt('sum(increase(asus_router_logins_total{result="failed"}[$__range])) or vector(0)', instant=True)],
        unit="short", steps=[(None, GREEN), (1, RED)], decimals=0,
        desc="Failed SSH and web UI / ASUS app logins to the router in the selected range (syslog)."))
    P.append(stat("Router Logins", 4, y, 4, 4, [
        tgt('sum by (service) (increase(asus_router_logins_total{result="ok"}[$__range]))', "{{service}}", instant=True)],
        unit="short", decimals=0, text_mode="value_and_name", orientation="horizontal",
        desc="Successful logins by service (ssh includes the monitoring deploys)."))
    P.append(stat("UPnP", 8, y, 4, 4, [tgt("max(asus_router_upnp_running)", instant=True)],
                  mappings=[{"type": "value", "options": {"1": {"text": "On", "color": ORANGE, "index": 0},
                                                          "0": {"text": "Off", "color": GREEN, "index": 1}}}],
                  desc="UPnP lets LAN apps open ports on the WAN by themselves. Off is the safer setting."))
    P.append(stat("UPnP Port Mappings", 12, y, 4, 4, [tgt("max(asus_router_upnp_mappings)", instant=True)], unit="short",
                  steps=[(None, GREEN), (1, ORANGE)]))
    P.append(table("UPnP Port Mappings", 16, y, 8, 4, [
        tgt("max by (protocol, external_port, ip, internal_port, description) (asus_router_upnp_mapping)",
            ref="A", fmt="table", instant=True)],
        [organize({"protocol": "Proto", "external_port": "WAN port", "ip": "LAN IP", "internal_port": "LAN port",
                   "description": "App"}, exclude=("Time", "Value"),
                  order=["protocol", "external_port", "ip", "internal_port", "description"])]))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "No UPnP port mappings"
    y += 4

    # ---------------------------------------------------------------- panels added later to earlier rows
    # Built last so the ids of the panels above (and grafana/layout.json) do not move; fold_rows() puts them in the
    # row named by "_row" and reorder_rows() below that row's other panels. y here is relative to that block.
    def later(row_title, panel):
        panel["_row"] = row_title
        P.append(panel)
        return panel

    WAN = "WAN Monitoring · eth0"
    later(WAN, stat("Internet Outages · selected period", 0, 0, 4, 4, [
        tgt("sum(increase(asus_router_wan_outages_total[$__range])) or vector(0)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (1, ORANGE), (5, RED)],
        desc="Times the Internet went down in the period chosen in the time picker at the top right (24 h by default), from the router syslog: WAN link down or router reboot."))
    later(WAN, stat("Downtime · selected period", 4, 0, 4, 4, [
        tgt("sum(asus_router_wan_outage_seconds and on(start, end, reason) "
            "(asus_router_wan_outage_start_timestamp_seconds > time() - $__range_s)) or vector(0)", instant=True)],
        unit="s", decimals=0, steps=[(None, GREEN), (60, ORANGE), (600, RED)],
        desc="Time without Internet in the period chosen in the time picker at the top right (24 h by default): sum of the outages listed in 'Internet Outages · last 30 days'."))
    later(WAN, stat("Router Reboots · selected period", 8, 0, 4, 4, [
        tgt("sum(increase(asus_router_boots_total[$__range])) or vector(0)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (1, ORANGE)], desc="Router start-ups in the period chosen in the time picker at the top right (24 h by default) (kernel boot lines in the syslog)."))
    later(WAN, timeseries("Internet Outages per Day", 0, 4, 12, 5, [
        tgt('sum by (reason) (increase(asus_router_wan_outages_total[1d]))', "{{reason}}", interval="1d")],
        unit="short", draw="bars", fill=80, stack=True, legend_calcs=("sum",),
        overrides=[color_override("link down", RED), color_override("reboot", ORANGE)]))
    later(WAN, table("Internet Outages · last 30 days", 12, 0, 11, 9, [
        tgt("max by (start, end, reason) (asus_router_wan_outage_seconds)", ref="A", fmt="table", instant=True)],
        [organize({"start": "Down at", "end": "Back at", "reason": "Cause", "Value": "Duration"},
                  exclude=("Time",), order=["start", "end", "Value", "reason"])],
        unit="s", sort_by=("Down at", True),
        overrides=[name_override("Cause", {"mappings": [{"type": "value", "options": {
            "link down": {"text": "WAN link down (cable / modem / ISP)", "color": RED, "index": 0},
            "reboot": {"text": "Router reboot", "color": ORANGE, "index": 1}}}],
            "custom.cellOptions": {"type": "color-text"}})],
        desc="From the router syslog: down = 'WAN(0) link down' or the last line before a reboot, back = 'WAN was "
             "restored'. Reboot durations are approximate (the clock is restored at boot and fixed by NTP later)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "No Internet outages in the syslog"

    SYSR = "System Monitoring"
    DISK = "Disk Health"     # row built at the end (new panel ids last); USB disk + SSD SMART panels
    later(SYSR, stat("Firmware", 0, 0, 12, 4, [
        tgt("max by (installed) (asus_router_firmware_update_available) + 2 * (1 - scalar(max(asus_router_firmware_check_enabled)))",
            "{{installed}}", instant=True)],
        text_mode="value_and_name", mappings=[{"type": "value", "options": {
            "0": {"text": "Up to date", "color": GREEN, "index": 0},
            "1": {"text": "Update available", "color": ORANGE, "index": 1},
            "2": {"text": "Auto-check off", "color": "#8b8e94", "index": 2},
            "3": {"text": "Update available", "color": ORANGE, "index": 3}}}],
        desc="Installed firmware and the router's own update check (Administration > Firmware Upgrade). "
             "'Auto-check off' = the router does not ask ASUS for new versions (firmware_check_enable=0)."))
    later(DISK, stat("USB Writes · 24 h", 0, 8, 5, 4, [
        tgt('sum(increase(node_disk_written_bytes_total{device="sda"}[1d]))', instant=True)],
        unit="bytes", steps=[(None, GREEN), (3e9, ORANGE), (10e9, RED)],
        desc="Data written to the USB disk (Prometheus, Grafana, Pi-hole, swap) in the last 24 h. "
             "Fewer writes = longer life; the SSD panels below show the real wear."))
    later(DISK, timeseries("USB Disk Writes per Day", 8, 12, 8, 8, [
        tgt('sum(increase(node_disk_written_bytes_total{device="sda"}[1d]))', "Written", interval="1d")],
        unit="bytes", draw="bars", fill=80, legend_calcs=("mean", "max"), overrides=[color_override("Written", ORANGE)]))
    later(DISK, timeseries("USB Disk I/O", 16, 12, 7, 8, [
        tgt('sum(rate(node_disk_written_bytes_total{device="sda"}[$__rate_interval]))', "Write", "A"),
        tgt('sum(rate(node_disk_read_bytes_total{device="sda"}[$__rate_interval]))', "Read", "B")],
        unit="Bps", fill=8, legend_calcs=("mean", "max"),
        overrides=[color_override("Write", ORANGE), color_override("Read", BLUE)]))
    later(SYSR, stat("Router Reboots · 30 d", 12, 0, 11, 4, [
        tgt("sum(increase(asus_router_boots_total[30d])) or vector(0)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (2, ORANGE), (5, RED)],
        desc="Router start-ups in the last 30 days (syslog). Counted since this panel was added."))
    later(DISK, stat("USB Reads · 24 h", 5, 8, 4, 4, [
        tgt('sum(increase(node_disk_read_bytes_total{device="sda"}[1d]))', instant=True)], unit="bytes"))
    later(DISK, stat("USB Filesystem Errors", 0, 4, 5, 4, [tgt("max(asus_router_usb_fs_errors)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (1, RED)],
        desc="Errors the kernel recorded in the USB disk's filesystem (ext4 errors_count, kept until a filesystem "
             "check). Should stay at 0: above 0 = the flash drive is failing or the power was cut while writing. "
             "Restore point: the nightly backups."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not measured"
    later(DISK, stat("USB Written · since format", 9, 8, 4, 4, [tgt("max(asus_router_usb_fs_written_bytes_total)", instant=True)],
        unit="bytes", fixed_color=ORANGE,
        desc="Everything written to the USB filesystem since it was created (ext4 lifetime_write_kbytes): the wear of "
             "the flash drive. USB sticks report no health data (no SMART), so this and the errors are the only signs."))
    later(DISK, stat("USB Disk", 16, 0, 7, 4, [
        tgt("(max by (model) (asus_router_usb_smart_info) or (max by (model) (label_join(asus_router_usb_disk_info, "
            "\"model\", \" \", \"vendor\", \"model\")) unless on() count(asus_router_usb_smart_info))) "
            "* on() group_left() max(asus_router_usb_disk_size_bytes)",
            "{{model}}", instant=True)],
        unit="bytes", text_mode="value_and_name", fixed_color=BLUE, desc="Model and size of the USB disk that holds Entware (the SSD model from SMART when the enclosure passes it through)."))

    HEALTH = "Router & Monitoring Health"
    BK = 'asus_router_backup_last_success_timestamp_seconds{kind="%s"}'
    later(HEALTH, stat("Last Nightly Backup", 0, 0, 4, 4, [tgt(f"time() - max({BK % 'daily'})", instant=True)],
                       unit="s", decimals=0, steps=[(None, GREEN), (26 * 3600, RED)],
                       desc="Time since the last successful nightly backup (00:00, asus_backup.sh) to "
                            "/tmp/mnt/asus/asus-backups. Restore: see RESTORE.txt in that folder."))
    later(HEALTH, stat("Nightly Backup Size", 4, 0, 4, 4, [
        tgt('max(asus_router_backup_last_size_bytes{kind="daily"})', instant=True)], unit="bytes",
        desc="Configuration, Grafana, Pi-hole Teleporter, collector state, /jffs and router settings. 14 nights kept."))
    later(HEALTH, stat("Last Weekly Image", 8, 0, 4, 4, [tgt(f"time() - max({BK % 'system'})", instant=True)],
                       unit="s", decimals=0, steps=[(None, GREEN), (8 * 86400, ORANGE), (15 * 86400, RED)],
                       desc="Time since the last weekly image of Entware (Sundays 00:00): programs, Prometheus "
                            "history and Pi-hole query history. 2 weeks kept."))
    later(HEALTH, stat("Weekly Image Size", 12, 0, 4, 4, [
        tgt('max(asus_router_backup_last_size_bytes{kind="system"})', instant=True)], unit="bytes"))
    later(HEALTH, stat("Backups on USB", 16, 0, 4, 4, [tgt("sum(asus_router_backup_kept_bytes)", instant=True)],
                       unit="bytes", desc="Space used by all kept backups on the USB disk."))
    later(HEALTH, stat("Last Backup Run", 20, 0, 3, 4, [tgt("min(asus_router_backup_last_status)", instant=True)],
                       mappings=[{"type": "value", "options": {"1": {"text": "OK", "color": GREEN, "index": 0},
                                                               "0": {"text": "Failed", "color": RED, "index": 1}}}],
                       desc="Result of the last nightly and weekly runs (log: /opt/var/log/asus_backup.log)."))

    # ---- Wi-Fi health per device (worst signal first): who has coverage problems.
    WIFI = "Wireless Monitoring"

    def by_name(inner, agg="max"):
        """<agg> by (name) of a per-MAC vector, named after the newest client name (MAC when unknown)."""
        return (f"{agg} by (name) ((({inner}) * on(mac) group_left(name) {NAMES})"
                f' or label_replace(({inner}) unless on(mac) {NAMES}, "name", "$1", "mac", "(.*)"))')
    RSSI = "asus_router_wifi_client_rssi_dbm"
    later(WIFI, table("Wi-Fi Health by Device · 24 h", 0, 0, 23, 10, [
        tgt(by_name(f"max by (mac) ({RSSI})"), ref="A", fmt="table", instant=True),
        tgt(by_name(f"max by (mac) (avg_over_time({RSSI}[24h]))"), ref="B", fmt="table", instant=True),
        tgt(by_name(f"min by (mac) (min_over_time({RSSI}[24h]))", "min"), ref="C", fmt="table", instant=True),
        tgt(by_name('round(sum by (mac) (increase(asus_router_wifi_events_total{event="connect"}[24h]))) '
                    f"and on(mac) count by (mac) (count_over_time({RSSI}[24h]))", "sum"),
            ref="D", fmt="table", instant=True),
        tgt(by_name("sum by (mac) (increase(asus_router_wifi_client_transmit_retries_total[24h])) / "
                    "sum by (mac) (increase(asus_router_wifi_client_transmit_packets_total[24h]) > 0)"),
            ref="E", fmt="table", instant=True),
        tgt(by_name("round(sum by (mac) (increase(asus_router_wifi_client_transmit_failures_total[24h])))", "sum"),
            ref="F", fmt="table", instant=True),
        tgt("max by (name, band) (asus_router_wifi_client_info)", ref="G", fmt="table", instant=True)],
        [join("name"), organize({"name": "Device", "band": "Band", "Value #A": "Signal now", "Value #B": "Signal avg",
                                 "Value #C": "Signal min", "Value #D": "Reconnects", "Value #E": "Retries",
                                 "Value #F": "Failed packets"},
                                exclude=("Time", "Time 1", "Time 2", "Time 3", "Time 4", "Time 5", "Time 6", "Time 7",
                                         "Value #G"),
                                order=["name", "band", "Value #A", "Value #B", "Value #C", "Value #D", "Value #E",
                                       "Value #F"])],
        sort_by=("Signal avg", False),
        overrides=[regex_override("^Signal", {"unit": "dBm", "decimals": 0, "thresholds": thresholds(*RSSI_STEPS),
                                              "custom.cellOptions": {"type": "color-background", "mode": "basic"}}),
                   name_override("Reconnects", {"unit": "none", "decimals": 0, "thresholds": thresholds(
                       (None, GREEN), (5, ORANGE), (15, RED)), "custom.cellOptions": {"type": "color-text"}}),
                   name_override("Retries", {"unit": "percentunit", "decimals": 1, "thresholds": thresholds(
                       (None, GREEN), (0.1, YELLOW), (0.25, ORANGE), (0.5, RED)),
                       "custom.cellOptions": {"type": "color-text"}}),
                   name_override("Failed packets", {"unit": "none", "decimals": 0, "thresholds": thresholds(
                       (None, GREEN), (100, YELLOW), (500, ORANGE), (2000, RED)),
                       "custom.cellOptions": {"type": "color-text"}}),
                   name_override("Band", {"custom.minWidth": 60}),
                   name_override("Device", {"custom.minWidth": 140})],
        desc="Wi-Fi devices seen in the last 24 h, worst average signal first. Signal: -60 dBm or better is good, "
             "below -70 dBm is weak (far away or behind walls), below -80 dBm drops often. Reconnects: Wi-Fi "
             "connections in 24 h (syslog). Retries: share of packets the router had to resend. Failed packets: "
             "packets lost after all retries. 'Signal now' is empty when the device is not connected."))
    P[-1]["fieldConfig"]["defaults"]["custom"]["minWidth"] = 70

    # ---- Presence: when each device was on the network.
    later("Connected Clients", state_timeline("Presence · range", 0, 0, 23, 12, [
        tgt(by_name("(time() - max by (mac) (asus_router_client_last_seen_timestamp_seconds)) < bool 300"), "{{name}}")],
        [{"type": "value", "options": {"1": {"text": "On the network", "color": GREEN, "index": 0},
                                       "0": {"text": "Away", "color": "transparent", "index": 1}}}],
        desc="Each known device (Wi-Fi and wired, grouped by name): green while the router saw it in the last 5 "
             "minutes (networkmap, ARP, Wi-Fi association)."))
    P[-1]["options"]["rowHeight"] = 0.8
    P[-1]["maxDataPoints"] = 300

    later(HEALTH, table("Entware Updates", 0, 0, 23, 6, [
        tgt("max by (package, installed, available) (asus_router_entware_upgradable)", ref="A", fmt="table",
            instant=True)],
        [organize({"package": "Package", "installed": "Installed", "available": "Available"},
                  exclude=("Time", "Value"), order=["package", "installed", "available"])],
        sort_by=("Package", False), desc="Result of the last daily check (04:40). Nothing is installed automatically."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "All Entware packages are up to date"

    later("DNS · Pi-hole", stat("Block Lists Age", 0, 0, 6, 4, [
        tgt("time() - max(asus_router_pihole_gravity_updated_timestamp_seconds)", instant=True)],
        unit="s", decimals=0, steps=[(None, GREEN), (8 * 86400, ORANGE), (15 * 86400, RED)],
        desc="Time since Pi-hole last rebuilt its block lists (gravity). Updated daily at 03:30 by "
             "asus_pihole_gravity.sh (Pi-hole's own schedule does not run on this router)."))
    later("DNS · Pi-hole", stat("Last List Update", 6, 0, 6, 4, [
        tgt("max(asus_router_pihole_gravity_last_run_status)", instant=True)],
        mappings=[{"type": "value", "options": {"1": {"text": "OK", "color": GREEN, "index": 0},
                                                "0": {"text": "Failed", "color": RED, "index": 1}}}],
        desc="Result of the last daily pihole -g run (log: /opt/var/log/pihole/pihole_updateGravity.log)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not run yet"

    # ---- Speed test: latency under load (bufferbloat), measured by the dashboard's Run test button.
    ST = "Speedtest"
    later(ST, stat("Bufferbloat", 0, 0, 6, 5, [
        tgt("max by (grade) (asus_router_speedtest_bufferbloat_seconds)", "{{grade}}", instant=True)],
        unit="s", decimals=0, text_mode="value_and_name",
        steps=[(None, GREEN), (0.03, YELLOW), (0.06, ORANGE), (0.2, RED)],
        desc="Extra latency while the line is busy, newest test run from this dashboard (the router pings 1.1.1.1 "
             "every 0.25 s during the test). Grade: A+ < 5 ms, A < 30, B < 60, C < 200, D < 400, F above. "
             "B or worse = video calls and games lag while something downloads: enable Adaptive QoS "
             "(Traffic Manager > QoS) and repeat the test. Tests run from the ASUS web UI do not measure it."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Run a test from this dashboard"
    later(ST, bargauge("Latency Idle vs Under Load", 6, 0, 8, 5, [
        tgt("max by (direction) (asus_router_speedtest_loaded_latency_seconds)", "{{direction}}", instant=True)],
        unit="s", min_=0, steps=[(None, GREEN), (0.03, YELLOW), (0.06, ORANGE), (0.2, RED)],
        desc="Median ping during the newest dashboard test: idle (before the download), during the download and "
             "during the upload."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Run a test from this dashboard"
    later(ST, timeseries("Bufferbloat · 30 days", 14, 0, 10, 5, [
        tgt("max(max_over_time(asus_router_speedtest_bufferbloat_seconds[$__interval]))", "Bufferbloat", "A"),
        tgt('max(max_over_time(asus_router_speedtest_loaded_latency_seconds{direction="idle"}[$__interval]))',
            "Idle latency", "B")],
        unit="s", fill=10, legend_calcs=("lastNotNull", "max"),
        overrides=[color_override("Bufferbloat", ORANGE), color_override("Idle latency", BLUE)],
        desc="Result of each dashboard test (the value holds until the next test)."))
    P[-1]["timeFrom"] = "30d"

    # ---- Internet availability and NAT type.
    # Seconds down in outages that began within the last <span> (the syslog outage list, including the outages
    # read back from the syslog when the collector started, which the downtime counter cannot show).
    down = lambda span: ("sum(asus_router_wan_outage_seconds and on(start, end, reason) "
                         f"(asus_router_wan_outage_start_timestamp_seconds > time() - {span}))")
    later(WAN, stat("Internet Availability · selected period", 0, 9, 7, 4, [
        tgt(f"1 - ({down('$__range_s')} or vector(0)) / $__range_s", instant=True)],
        unit="percentunit", decimals=3, steps=[(None, RED), (0.99, ORANGE), (0.999, YELLOW), (0.9999, GREEN)],
        desc="Share of the selected range with Internet, from the syslog outages (WAN link down and router "
             "reboots). 99.9 % = 43 min down per month."))
    later(WAN, stat("Internet Availability · 30 d", 7, 9, 8, 4, [
        tgt(f"1 - ({down('30 * 86400')} or vector(0)) / (30 * 86400)", instant=True)],
        unit="percentunit", decimals=3, steps=[(None, RED), (0.99, ORANGE), (0.999, YELLOW), (0.9999, GREEN)],
        desc="Last 30 days, from the outages listed in 'Internet Outages · last 30 days' (router syslog). Outages "
             "older than the syslog the router keeps are not counted."))
    PRIV = r'10\\..*|192\\.168\\..*|172\\.(1[6-9]|2[0-9]|3[01])\\..*'
    CGN = r'100\\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\\..*'
    later(WAN, stat("Internet Connection Type", 15, 9, 8, 4, [
        tgt(f'(count(asus_router_wan_info{{ip=~"{PRIV}"}}) or vector(0)) + '
            f'2 * (count(asus_router_wan_info{{ip=~"{CGN}"}}) or vector(0))', instant=True)],
        mappings=[{"type": "value", "options": {
            "0": {"text": "Public IP on the router", "color": GREEN, "index": 0},
            "1": {"text": "Double NAT (ISP router)", "color": ORANGE, "index": 1},
            "2": {"text": "Carrier-grade NAT (ISP)", "color": ORANGE, "index": 2}}}],
        desc="Double NAT: the router's WAN address is private (it sits behind the ISP's router, which holds the "
             "public IP). Port forwarding, VPN to home and some game/console features need the ISP router in "
             "bridge mode or its DMZ pointed at this router's WAN address (WAN Details). Carrier-grade NAT: "
             "the ISP shares one public IP between customers (no incoming connections at all)."))

    # ---- SSD health (SMART through the USB bridge, collector source usb_smart). USB sticks have no SMART: the panels
    # then show "No SMART data". In the Disk Health row with the USB disk panels.
    NOSMART = "No SMART data (USB stick or bridge without passthrough)"
    later(DISK, timeseries("SSD Temperature", 0, 12, 8, 8, [
        tgt("max(asus_router_usb_disk_temperature_celsius)", "Composite", "A"),
        tgt("max by (sensor) (asus_router_usb_disk_sensor_temperature_celsius)", "Sensor {{sensor}}", "B")],
        unit="celsius", fill=8, legend_calcs=("mean", "max", "lastNotNull"),
        overrides=[color_override("Composite", ORANGE), color_override("Sensor 2", RED)],
        desc="SSD temperature from SMART, read every 10 minutes. Composite = the drive's own reference value; sensor 2 "
             "is usually the controller, which runs hotter. The enclosure has no fan: sustained composite above "
             "70 C means it needs air."))
    later(DISK, stat("SSD Health", 0, 0, 5, 4, [
        tgt("clamp_max((1 - max(asus_router_usb_smart_passed)) + max(asus_router_usb_disk_critical_warning) + "
            "max(asus_router_usb_disk_media_errors_total), 1)", instant=True)],
        mappings=[{"type": "value", "options": {"0": {"text": "Healthy", "color": GREEN, "index": 0},
                                                "1": {"text": "Problem", "color": RED, "index": 1}}}],
        desc="SMART self-assessment, NVMe critical warning and unrecovered media errors. 'Problem' = back up and "
             "plan to replace the SSD."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = NOSMART
    later(DISK, stat("SSD Temperature now", 5, 0, 4, 4, [
        tgt("max(asus_router_usb_disk_temperature_celsius)", instant=True)],
        unit="celsius", decimals=0, steps=[(None, GREEN), (60, ORANGE), (70, RED)]))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"
    later(DISK, stat("SSD Life Used", 9, 0, 4, 4, [tgt("max(asus_router_usb_disk_percentage_used)", instant=True)],
        unit="percent", decimals=0, steps=[(None, GREEN), (70, ORANGE), (90, RED)],
        desc="Rated endurance used (NVMe Percentage Used). Kingston NV2 500 GB: rated 160 TB written."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"
    later(DISK, stat("SSD Spare Left", 13, 0, 3, 4, [
        tgt("max(asus_router_usb_disk_available_spare_percent)", instant=True)],
        unit="percent", decimals=0, steps=[(None, RED), (20, ORANGE), (50, GREEN)],
        desc="Spare NAND blocks left to replace worn ones. The SSD raises a critical warning at 10 %."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"
    later(DISK, stat("SSD Written · lifetime", 16, 4, 7, 4, [
        tgt("max(asus_router_usb_disk_written_bytes_total)", instant=True)],
        unit="bytes", fixed_color=ORANGE, desc="Everything ever written to the SSD (SMART data units written), "
                                              "including its life before this router."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"
    later(DISK, stat("SSD Power-on Time", 13, 4, 3, 4, [
        tgt("max(asus_router_usb_disk_power_on_hours) * 3600", instant=True)], unit="s", decimals=0, fixed_color=BLUE))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"
    later(DISK, stat("SSD Unsafe Shutdowns · 30 d", 9, 4, 4, 4, [
        tgt("sum(increase(asus_router_usb_disk_unsafe_shutdowns_total[30d])) or vector(0)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (1, ORANGE), (5, RED)],
        desc="Power losses the SSD saw without a clean shutdown (power cuts, unplugging, router crashes)."))
    later(DISK, stat("SSD Media Errors", 5, 4, 4, 4, [
        tgt("max(asus_router_usb_disk_media_errors_total)", instant=True)],
        unit="short", decimals=0, steps=[(None, GREEN), (1, RED)],
        desc="Unrecovered data integrity errors over the SSD's life. Must stay 0."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"

    # ---- Disk Health row: built last so the ids of every earlier panel (and grafana/layout.json) stay the same.
    P.append(row(DISK, 0, collapsed=True))
    DEV = 'device="sda"'
    later(DISK, stat("Disk Space Used", 13, 8, 3, 4, [
        tgt('1 - node_filesystem_avail_bytes{mountpoint="/tmp/mnt/asus"} / node_filesystem_size_bytes{mountpoint="/tmp/mnt/asus"}',
            instant=True)], unit="percentunit", decimals=1, steps=[(None, GREEN), (0.8, ORANGE), (0.9, RED)],
        desc="Space used on the disk that holds Entware (/tmp/mnt/asus)."))
    later(DISK, stat("Disk Free", 16, 8, 4, 4, [
        tgt('node_filesystem_avail_bytes{mountpoint="/tmp/mnt/asus"}', instant=True)], unit="bytes", fixed_color=BLUE,
        desc="Free space on the disk that holds Entware."))
    later(DISK, stat("Swap in Use", 20, 8, 3, 4, [
        tgt("node_memory_SwapTotal_bytes - node_memory_SwapFree_bytes", instant=True)],
        unit="bytes", steps=[(None, GREEN), (512e6, ORANGE), (1.5e9, RED)],
        desc="Swap in use (2 GB file myswap.swp on the disk). A lot of swap = the router is short of RAM and writes "
             "more to the disk."))
    later(DISK, timeseries("Disk Latency", 0, 20, 12, 8, [
        tgt(f'1000 * rate(node_disk_write_time_seconds_total{{{DEV}}}[$__rate_interval]) / '
            f'rate(node_disk_writes_completed_total{{{DEV}}}[$__rate_interval])', "Write", "A"),
        tgt(f'1000 * rate(node_disk_read_time_seconds_total{{{DEV}}}[$__rate_interval]) / '
            f'rate(node_disk_reads_completed_total{{{DEV}}}[$__rate_interval])', "Read", "B")],
        unit="ms", fill=8, legend_calcs=("mean", "max"),
        overrides=[color_override("Write", ORANGE), color_override("Read", BLUE)],
        desc="Average time per read and per write request. The USB stick took 6-13 ms per write; the SSD about 1 ms. "
             "Rising latency on the same disk = a struggling disk or a bad cable/port."))
    later(DISK, timeseries("Disk Busy & CPU Waiting for Disk", 12, 20, 11, 8, [
        tgt(f"rate(node_disk_io_time_seconds_total{{{DEV}}}[$__rate_interval])", "Disk busy", "A"),
        tgt('sum(rate(node_cpu_seconds_total{mode="iowait"}[$__rate_interval])) / count(count by (cpu) (node_cpu_seconds_total))',
            "CPU iowait", "B")],
        unit="percentunit", fill=8, legend_calcs=("mean", "max"), min_=0,
        overrides=[color_override("Disk busy", PURPLE), color_override("CPU iowait", RED)],
        desc="Disk busy = share of time the disk had requests in flight. CPU iowait = CPU time spent waiting for it. "
             "Both near 0 most of the time; long plateaus = the disk is a bottleneck."))

    # ---- AiProtection (GTBooster Ark engine on 3006.102.10): built last so earlier panel ids stay the same.
    SEC = "Wi-Fi Events & Security"
    onoff = [{"type": "value", "options": {"1": {"text": "On", "color": GREEN, "index": 0},
                                           "0": {"text": "Off", "color": RED, "index": 1}}}]
    later(SEC, stat("AiProtection", 0, 0, 8, 4, [
        tgt('max by (feature) (asus_router_aiprotection_feature_enabled{feature=~"malicious_sites|ips"})', "{{feature}}",
            instant=True)],
        text_mode="value_and_name", mappings=onoff, orientation="horizontal",
        desc="Router protections (AiProtection page): malicious_sites = Malicious Sites and Infected Device Blocking, "
             "ips = Two-Way IPS. Ad and tracker blocking stay off on purpose: Pi-hole does that."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not reported"
    later(SEC, stat("AiProtection Engine", 8, 0, 4, 4, [
        tgt("max(asus_router_aiprotection_engine_running)", instant=True)],
        mappings=[{"type": "value", "options": {"1": {"text": "Running", "color": GREEN, "index": 0},
                                                "0": {"text": "Stopped", "color": RED, "index": 1}}}],
        desc="ark_service process. Stopped while a protection is on = the engine failed to start (see the router "
             "syslog; on Dec 12 it logged a memory allocation warning when it loaded)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not reported"
    later(SEC, stat("Signatures", 12, 0, 6, 4, [
        tgt("max by (version) (asus_router_aiprotection_signature_info)", "{{version}}", instant=True)],
        text_mode="name", fixed_color=BLUE,
        desc="AiProtection signature version (ark_sig_ver). none = not downloaded: the protections do nothing yet."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "Not reported"
    later(SEC, stat("Signatures Loaded", 18, 0, 6, 4, [
        tgt("max(asus_router_aiprotection_signature_load_timestamp_seconds) * 1000", instant=True)],
        unit="dateTimeFromNow", fixed_color=BLUE,
        desc="When the engine last loaded its signature files (engine start or signature update)."))
    P[-1]["fieldConfig"]["defaults"]["noValue"] = "-"

    dash = {
        "uid": "asus-rt-be92u-overview",
        "title": "ASUS RT-BE92U Network Overview",
        "description": "console-style overview of the ASUS RT-BE92U (ASUSWRT-Merlin) built on node_exporter + asus_exporter.py textfile metrics.",
        "tags": ["asus", "router", "network", "wifi"],
        "timezone": "browser", "editable": True, "graphTooltip": 1, "liveNow": False,
        "refresh": "1m", "schemaVersion": 39, "version": 1, "fiscalYearStartMonth": 0,
        "time": {"from": "now-24h", "to": "now"},
        "timepicker": {"refresh_intervals": ["1m", "5m", "15m", "1h"]},
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                                  "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
                                  "name": "Annotations & Alerts", "type": "dashboard"}] + EVENT_MARKS},
        "links": [{"title": "TV mode", "type": "link", "icon": "dashboard", "tooltip": "Full screen, no menus "
                   "(Esc to leave)", "url": "/d/asus-rt-be92u-overview?kiosk", "keepTime": True,
                   "includeVars": False, "targetBlank": False, "asDropdown": False, "tags": []}],
        "templating": {"list": [
            {"name": "ds", "label": "Data source", "type": "datasource", "query": "prometheus",
             "current": {"selected": True, "text": "ASUS Prometheus", "value": "asus-prometheus"},
             "hide": 0, "includeAll": False, "multi": False, "options": [], "refresh": 1, "regex": ""},
            # Clients with traffic in the last hour, most active first (the default selection). refresh=1 (on
            # dashboard load): with refresh=2 every 1-minute auto-refresh re-ran the query and the selection
            # jumped back to the first client (verified in the browser).
            {"name": "client", "label": "Client", "type": "query", "datasource": DS,
             "definition": CLIENT_VAR_QUERY,
             "query": {"query": CLIENT_VAR_QUERY, "refId": "PrometheusVariableQueryEditor-VariableQuery", "qryType": 3},
             "refresh": 1, "includeAll": False, "multi": False, "sort": 0, "hide": 0, "regex": '/name="([^"]+)"/',
             "current": {}, "options": []},
            {"name": "iface", "label": "Interfaces", "type": "query", "datasource": DS,
             "definition": "label_values(asus_router_interface_info, device)",
             "query": {"query": "label_values(asus_router_interface_info, device)", "refId": "iface"},
             "refresh": 2, "includeAll": True, "multi": True, "sort": 1, "hide": 0, "regex": "",
             "current": {"selected": True, "text": ["eth0", "br0", "br57", "wl1.1"],
                         "value": ["eth0", "br0", "br57", "wl1.1"]}, "options": []},
        ]},
        "panels": fold_rows(pin_client_colors(P) or P),
    }
    return dash


def _mark(name, color, expr, title, text, tags=""):
    """Prometheus annotation: a vertical mark at the time a series VALUE holds (ms), on every time series panel."""
    return {"name": name, "datasource": DS, "enable": True, "hide": False, "iconColor": color, "expr": expr,
            "step": "5m", "useValueForTime": True, "titleFormat": title, "textFormat": text, "tagKeys": tags}


# Event marks on the graphs (toggles at the top of the dashboard): what happened at a spike or a gap.
EVENT_MARKS = [
    _mark("Internet outages", RED, 'asus_router_wan_outage_start_timestamp_seconds{reason="link down"} * 1000',
          "Internet down (WAN link)", "{{start}} until {{end}}", "reason"),
    _mark("Router reboots", ORANGE, 'asus_router_wan_outage_start_timestamp_seconds{reason="reboot"} * 1000',
          "Router reboot", "Internet down {{start}} until {{end}}", "reason"),
    _mark("Speed tests", BLUE, "max by (source, server) (asus_router_speedtest_timestamp_seconds * on(instance) "
          "group_left(source, server) asus_router_speedtest_info) * 1000", "Speed test", "{{source}} · {{server}}"),
    _mark("Backups", PURPLE, "asus_router_backup_last_success_timestamp_seconds * 1000", "Backup ({{kind}})",
          "asus_backup.sh to /tmp/mnt/asus/asus-backups", "kind"),
]


def apply_layout(dash, path):
    """Sizes/positions the user set in Grafana (grafana/layout.json) win over the generated ones."""
    if not os.path.exists(path):
        return 0
    with open(path) as fh:
        lay = json.load(fh)["panels"]
    by_id = {}
    for p in dash["panels"]:
        by_id[p["id"]] = p
        for q in p.get("panels", []):
            by_id[q["id"]] = q
    for pid, e in lay.items():
        p = by_id.get(int(pid))
        if p is None or p["type"] != e["type"] or (p.get("title") or "") != e["title"]:
            sys.exit(f"layout.json: panel {pid} ({e['type']} '{e['title']}') no longer matches the generated dashboard")
        p["gridPos"] = dict(e["gridPos"])
    return len(lay)


# Default order of the folded rows below Overview and Client Detail, most useful first; the order the user saves in
# Grafana (layout.json "row_order") wins. Panel ids keep the build order (layout.json is keyed
# by id), only the rows' positions change. A row missing here stays at the end in build order.
ROW_ORDER = ("WAN Monitoring · eth0", "Connected Clients", "Bandwidth by Client & Application", "Wireless Monitoring",
             "System Monitoring", "Disk Health", "Wi-Fi Events & Security", "DNS · Pi-hole", "Network Traffic", "Historical Traffic",
             "Speedtest", "LAN Monitoring · br0 / br57", "Application History · ASUS Traffic Analyzer",
             "Connections Monitoring", "Router & Monitoring Health", "Interface Statistics")


def saved_row_order(path):
    """Order of the folded rows the user saved in Grafana (layout.json "row_order", written by port_layout.py)."""
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return json.load(fh).get("row_order", [])


def reorder_rows(dash, saved_order=()):
    """Stacks the folded rows after the open part: first in the order the user saved in Grafana (saved_order), then
    the rest in ROW_ORDER (rows the user never saw, e.g. new ones); each row's panels keep their layout."""
    panels = dash["panels"]
    folded = [p for p in panels if p["type"] == "row" and p.get("collapsed")]
    unknown = [t for t in ROW_ORDER if t not in {r["title"] for r in folded}]
    if unknown:
        sys.exit(f"ROW_ORDER: no folded row named {unknown}")
    have = {r["title"] for r in folded}
    order = [t for t in saved_order if t in have]
    for t in ROW_ORDER:          # a row missing from the saved order goes right after the row it follows in ROW_ORDER
        if t not in order:
            prev = [u for u in ROW_ORDER[:ROW_ORDER.index(t)] if u in order]
            order.insert(order.index(prev[-1]) + 1 if prev else 0, t)
    rank = {t: i for i, t in enumerate(order)}
    folded.sort(key=lambda r: (rank.get(r["title"], len(rank)), r["gridPos"]["y"]))
    head = [p for p in panels if not (p["type"] == "row" and p.get("collapsed"))]
    y = max((p["gridPos"]["y"] + p["gridPos"]["h"] for p in head), default=0)
    for r in folded:
        r["gridPos"]["y"] = y
        late = [q for q in r["panels"] if q.pop("_later", False)]
        if late:             # panels added later go below the row's other panels, keeping their own layout
            bottom = max((q["gridPos"]["y"] + q["gridPos"]["h"] for q in r["panels"] if q not in late), default=0)
            for q in late:   # their y is relative (0 = first line below the row's other panels)
                q["gridPos"]["y"] += bottom
        if r["panels"]:
            top = min(q["gridPos"]["y"] for q in r["panels"])
            for q in r["panels"]:
                q["gridPos"]["y"] = y + 1 + q["gridPos"]["y"] - top
            r["panels"].sort(key=lambda q: (q["gridPos"]["y"], q["gridPos"]["x"]))
        y += 1
    dash["panels"] = sorted(head, key=lambda q: (q["gridPos"]["y"], q["gridPos"]["x"])) + folded


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "grafana", "asus-rt-be92u-network-overview.json")
    dash = build()
    lay = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "grafana", "layout.json")
    apply_layout(dash, lay)
    reorder_rows(dash, saved_row_order(lay))
    with open(out, "w") as fh:
        json.dump(dash, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {os.path.normpath(out)} ({len(dash['panels'])} panels)")


if __name__ == "__main__":
    main()
