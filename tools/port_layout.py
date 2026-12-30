#!/usr/bin/env python3
"""Ports panel sizes/positions the user saved in Grafana into grafana/layout.json.

  tools/port_layout.py [--host user@host] [--port 22] [--version N] [--dry-run]

Reads dashboard version N (default: the newest one saved by a user, created_by > 0) from the router's grafana.db
(read-only), compares every panel's layout INSIDE ITS ROW with the generated dashboard and writes the differences
to layout.json, plus the order of the folded rows ("row_order"). Folding stays as the generator defines it
(COLLAPSED_ROWS); rows the saved version does not have keep their place from ROW_ORDER. Records the version in grafana/.layout_version so
deploy.sh knows it was ported.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_dashboard as bd  # noqa: E402
import localconfig  # noqa: E402  (tools/localconfig.py: ROUTER and SSH_PORT from config.env)

UID = "asus-rt-be92u-overview"
LAYOUT = os.path.join(HERE, "..", "grafana", "layout.json")
MARK = os.path.join(HERE, "..", "grafana", ".layout_version")


def sql(host, port, query):
    out = subprocess.run(["ssh", "-p", str(port), "-o", "BatchMode=yes", host,
                          f"sqlite3 -readonly /opt/var/lib/grafana/grafana.db \"{query}\""],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        sys.exit(f"ssh/sqlite3 failed: {out.stderr.strip()}")
    return out.stdout


def by_row(panels):
    """id -> (row title, panel, top y of the row's panels); works for folded and open rows."""
    groups, cur = {"": []}, ""
    for p in sorted(panels, key=lambda q: (q["gridPos"]["y"], q["gridPos"]["x"])):
        if p["type"] == "row":
            cur = p["title"]
            groups[cur] = list(p.get("panels", []))
        else:
            groups[cur].append(p)
    out = {}
    for title, ps in groups.items():
        if ps:
            top = min(q["gridPos"]["y"] for q in ps)
            for q in ps:
                out[q["id"]] = (title, q, top)
    return out


def main():
    ap = argparse.ArgumentParser()
    host, port = localconfig.router()
    ap.add_argument("--host", default=host)
    ap.add_argument("--port", default=port, type=int)
    ap.add_argument("--version", type=int)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    where = f"d.uid='{UID}'"
    if a.version is None:
        v = sql(a.host, a.port, f"select max(v.version) from dashboard_version v join dashboard d on d.id=v.dashboard_id "
                                f"where {where} and v.created_by > 0;").strip()
        if not v:
            sys.exit("no user-saved version")
        a.version = int(v)
    saved = json.loads(sql(a.host, a.port, f"select v.data from dashboard_version v join dashboard d on d.id=v.dashboard_id "
                                           f"where {where} and v.version={a.version};"))

    with open(LAYOUT) as fh:
        lay = json.load(fh)
    s = by_row(saved["panels"])
    changed, report = set(), {}
    # The generator's own coordinates are not the final ones (panels added later to a row are placed below it by
    # reorder_rows): compare FINAL positions inside each row and move the layout.json value by the difference,
    # repeating until the generated dashboard matches the saved one.
    for _ in range(5):
        tmp = LAYOUT + ".port.tmp"
        with open(tmp, "w") as fh:
            json.dump(lay, fh)
        bd._id[0] = 0                       # panel ids restart on every build
        pre = bd.build()
        bd.apply_layout(pre, tmp)
        final = json.loads(json.dumps(pre))
        bd.reorder_rows(final, lay.get("row_order", []))
        os.remove(tmp)
        pre_by_id = {q["id"]: q for x in pre["panels"] for q in [x] + x.get("panels", [])}
        f = by_row(final["panels"])
        moved = 0
        for pid, (row, sp, stop) in sorted(s.items()):
            if pid not in f:
                report[pid] = f"skip {pid}: not in the generated dashboard"
                continue
            frow, fp, ftop = f[pid]
            if frow != row:
                report[pid] = f"skip {pid} '{fp.get('title')}': saved in row '{row}', generated in '{frow}'"
                continue
            sg, fg = sp["gridPos"], fp["gridPos"]
            want = (sg["x"], sg["y"] - stop, sg["w"], sg["h"])
            have = (fg["x"], fg["y"] - ftop, fg["w"], fg["h"])
            if want == have:
                continue
            pg = pre_by_id[pid]["gridPos"]
            new = {"x": sg["x"], "y": pg["y"] + want[1] - have[1], "w": sg["w"], "h": sg["h"]}
            lay["panels"][str(pid)] = {"title": fp.get("title") or "", "type": fp["type"], "gridPos": new}
            report[pid] = (f"{pid:4d} {row[:28]:28s} {(fp.get('title') or fp['type'])[:34]:34s} "
                           f"{list(have)} -> {list(want)}  (x, y in row, w, h)")
            changed.add(pid)
            moved += 1
        if not moved:
            break
    for pid in sorted(report):
        print(report[pid])
    # Order of the folded rows, as the user left it (only rows the generator also folds).
    folded = {r["title"] for r in final["panels"] if r["type"] == "row" and r.get("collapsed")}
    rows = [p["title"] for p in sorted(saved["panels"], key=lambda q: q["gridPos"]["y"])
            if p["type"] == "row" and p["title"] in folded]
    if rows != lay.get("row_order", []):
        print("row order: " + " > ".join(rows))
        lay["row_order"] = rows
        changed.add("row_order")
    changed = len(changed)
    print(f"{changed} panel(s) changed (dashboard version {a.version})")
    if a.dry_run:
        return
    lay["panels"] = dict(sorted(lay["panels"].items(), key=lambda kv: int(kv[0])))
    with open(LAYOUT, "w") as fh:
        fh.write(json.dumps(lay, indent=1, ensure_ascii=False) + "\n")
    with open(MARK, "w") as fh:
        fh.write(f"{a.version}\n")


if __name__ == "__main__":
    main()
