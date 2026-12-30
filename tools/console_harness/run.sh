#!/bin/sh
# Full browser check of the Console folder against the live router, without a Grafana session:
#   tools/console_harness/run.sh [out dir]        (default tools/console_harness/out, ignored by Git)
# Builds the dashboards, starts server.py, runs crawl.js and prints a summary: per view (error box, empty states,
# console errors) and the Prometheus queries that failed or came back empty. Exit 1 if any view or query failed.
# Read-only on the router. Needs ssh key access, node and playwright-core with a Chromium:
#   PLAYWRIGHT_CORE=<path to playwright-core>  CHROME=<chrome binary>  TARGET=user@host  SSH_PORT=22 (default: config.env)  HTTP_PORT=18081
set -eu
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
HERE=$ROOT/tools/console_harness
OUT=${1:-$HERE/out}
HTTP_PORT=${HTTP_PORT:-18081}
if [ -f "$ROOT/config.env" ]; then . "$ROOT/config.env"; fi
TARGET=${TARGET:-${ROUTER:-admin@192.168.50.1}}
: "${PLAYWRIGHT_CORE:=$HOME/.local/share/rea/node_modules/playwright-core}"
if [ -z "${CHROME:-}" ]; then CHROME=$(ls -d "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux64/chrome 2>/dev/null | tail -1 || true); fi
export PLAYWRIGHT_CORE CHROME
export BASE="http://127.0.0.1:$HTTP_PORT"
mkdir -p "$OUT"
rm -f "$OUT"/*.png "$OUT"/*.txt "$OUT/report.json" "$OUT/queries.jsonl"
python3 "$ROOT/tools/build_console.py" >/dev/null
python3 -I "$HERE/server.py" "$ROOT/grafana/console/dashboards" "$OUT/queries.jsonl" \
    --target "$TARGET" --ssh-port "${SSH_PORT:-22}" --http-port "$HTTP_PORT" &
SRV=$!
trap 'kill $SRV 2>/dev/null || true' EXIT INT TERM
i=0; until python3 -c "import urllib.request,sys; urllib.request.urlopen(sys.argv[1])" "$BASE/d/console-dashboard" 2>/dev/null; do
    i=$((i + 1)); [ $i -lt 80 ] || { echo "server.py did not start"; exit 1; }; sleep 0.5; done
node "$HERE/crawl.js" "$OUT"
python3 -I - "$OUT" <<'PY'
import json, sys
out = sys.argv[1]
rep = json.load(open(f"{out}/report.json"))
q = [json.loads(l) for l in open(f"{out}/queries.jsonl")]
prom = [x for x in q if x["st"] not in ("404",)]
bad = [x for x in prom if x["st"] != "success"]
empty = sorted({x["q"] for x in prom if x["st"] == "success" and x["n"] == 0})
views_bad = [k for k, v in rep.items() if v["errbox"] or v["errs"]]
print(f"\nviews {len(rep)}, with errors {len(views_bad)} {views_bad}")
print(f"queries {len(prom)} ({len({x['q'] for x in prom})} distinct), failed {len(bad)}, distinct empty {len(empty)}")
for x in bad[:20]: print("  FAILED", x["st"], x["q"][:140], x["err"][:120])
for e in empty: print("  empty ", e[:160])
sys.exit(1 if bad or views_bad else 0)
PY
