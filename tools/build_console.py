#!/usr/bin/env python3
"""Generates the "Console" Grafana folder: one dashboard per page of the console.

  tools/build_console.py            -> grafana/console/dashboards/console-<page>.json

Each dashboard holds a single Business Text panel whose afterRender runs the same app bundle
(grafana/console/css.js + core.js + pages.js + settings.js + boot.js) with CFG.page set to its page. The app draws a
full-screen console-style shell attached to <body> and reads Prometheus through Grafana's data source proxy, so the
dashboards carry no Grafana queries of their own (one dummy instant query keeps the panel rendering).

Separate from the ASUS folder on purpose: nothing here reads or changes the other dashboards or builders.
Deployed by deploy/deploy_console.sh (own provisioning provider, folder "Console").
"""
import base64
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "grafana", "console")
OUT = os.path.join(SRC, "dashboards")
FILES = ("css.js", "core.js", "pages.js", "settings.js", "boot.js")
# Prometheus data source uid (grafana/provisioning/asus_prometheus.yaml); override with CONSOLE_DS_UID.
DS_UID = os.environ.get("CONSOLE_DS_UID", "asus-prometheus")
FOLDER = "Console"
# Prefix of the dashboard titles in Grafana (the app draws its own look).
TITLE_PREFIX = "RT-BE92U"
PAGES = [
    ("dashboard", "Dashboard"), ("topology", "Topology"), ("devices", "Devices"), ("ports", "Ports"),
    ("radios", "Radios"), ("clients", "Client Devices"), ("insights", "Insights"), ("alarms", "Alarm Manager"),
    ("storage", "Storage"), ("integrations", "Integrations"), ("syslog", "System Log"), ("settings", "Settings"),
]


def minify(js):
    """Whole-line comments and indentation out (template literals only hold HTML/CSS, where it does not matter)."""
    out = []
    for line in js.splitlines():
        s = line.strip()
        if not s or s.startswith("//"):
            continue
        out.append(s)
    return "\n".join(out)


def bundle():
    parts = []
    for f in FILES:
        with open(os.path.join(SRC, f), encoding="utf-8") as fh:
            parts.append(fh.read())
    return minify("\n".join(parts))


def router_img():
    p = os.path.join(ROOT, "grafana", "ui", "router.png")   # read only (the user's product image)
    if not os.path.exists(p):
        return ""
    with open(p, "rb") as fh:
        return "data:image/png;base64," + base64.b64encode(fh.read()).decode()


def dashboard(page, title, code, build, img):
    cfg = {"page": page, "ds": DS_UID, "build": build, "img": img, "console": "RT-BE92U"}
    after = "const CFG = " + json.dumps(cfg, separators=(",", ":")) + ";\n" + code
    panel = {
        "id": 1, "type": "marcusolsson-dynamictext-panel", "title": "", "transparent": True,
        "gridPos": {"x": 0, "y": 0, "w": 24, "h": 22},
        "datasource": {"type": "prometheus", "uid": DS_UID},
        "targets": [{"datasource": {"type": "prometheus", "uid": DS_UID}, "expr": "vector(1)", "refId": "A",
                     "instant": True, "range": False, "format": "time_series", "editorMode": "code", "legendFormat": "__auto"}],
        "options": {
            "renderMode": "data", "editors": ["afterRender"], "editor": {"format": "auto", "language": "html"},
            "content": '<div class="uni-host"></div>', "defaultContent": '<div class="uni-host"></div>',
            "helpers": "", "styles": "", "wrap": False, "contentPartials": [], "externalStyles": [], "afterRender": after,
        },
    }
    return {
        "uid": f"console-{page}", "title": f"{TITLE_PREFIX} · {title}",
        "description": f"Network console application, page {title}. The whole screen is drawn by the app; "
                       "use its sidebar to move between pages and the Grafana button (top right) to leave.",
        "tags": ["console"], "timezone": "browser", "editable": True, "graphTooltip": 0, "liveNow": False,
        "refresh": "", "schemaVersion": 39, "version": 1, "fiscalYearStartMonth": 0,
        "time": {"from": "now-24h", "to": "now"}, "timepicker": {"hidden": True},
        "annotations": {"list": []}, "templating": {"list": []}, "links": [], "panels": [panel],
    }


def build():
    code = bundle()
    build_id = hashlib.sha256(code.encode()).hexdigest()[:10]
    img = router_img()
    os.makedirs(OUT, exist_ok=True)
    written = []
    for page, title in PAGES:
        d = dashboard(page, title, code, build_id, img)
        path = os.path.join(OUT, f"console-{page}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        written.append(path)
    keep = {os.path.basename(p) for p in written}
    for f in os.listdir(OUT):                           # pages that no longer exist
        if f.endswith(".json") and f not in keep:
            os.remove(os.path.join(OUT, f))
    return written, build_id, len(code)


if __name__ == "__main__":
    files, bid, size = build()
    print(f"build {bid}: {len(files)} dashboards, bundle {size / 1024:.0f} KiB -> {os.path.relpath(OUT, ROOT)}")
    sys.exit(0)
