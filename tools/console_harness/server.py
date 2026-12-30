"""Headless test server for the Console folder: serves each dashboard's afterRender code as a plain page at
/d/console-<page> and answers the Grafana Prometheus proxy and the alert-rules API from the router over SSH, so the
pages can be exercised in a browser without a Grafana session. Read-only on the router (wget to 127.0.0.1:9090 and
grafana.db opened with mode=ro). Every Prometheus call is appended to the query log as one JSON line.

    python3 -I server.py <dashboards dir> <query log> [--target user@host] [--ssh-port 22] [--http-port 18081]
"""
import argparse, http.server, json, subprocess, urllib.parse, shlex, glob, os, threading
ap = argparse.ArgumentParser()
ap.add_argument("dashboards"); ap.add_argument("log")
ap.add_argument("--target", default="admin@192.168.50.1"); ap.add_argument("--ssh-port", default="22")
ap.add_argument("--http-port", type=int, default=18081)
ap.add_argument("--anonymize", metavar="MAP.json", help="screenshots: rewrite every answer before the browser sees it. "
                "MACs and public IPv4 addresses are replaced; MAP.json ({\"real\": \"fake\", ...}, kept outside the "
                "repository) replaces names, SSIDs and anything else")
ap.add_argument("--dump-labels", metavar="FILE", help="append every distinct label value and string seen (to build MAP.json)")
A = ap.parse_args()
DIR, LOG = A.dashboards, A.log
CTL = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "console-harness-%r@%h:%p")
SSH = ["ssh", "-p", A.ssh_port, "-o", "BatchMode=yes", "-o", "ControlMaster=auto", "-o", "ControlPath=" + CTL,
       "-o", "ControlPersist=300", A.target]
AFTER = {os.path.basename(f)[len("console-"):-5]: json.load(open(f))["panels"][0]["options"]["afterRender"] for f in glob.glob(DIR + "/console-*.json")}
lock = threading.Lock()

# ---------------------------------------------------------------- screenshot anonymization
import hashlib, ipaddress, re
ANON = json.load(open(A.anonymize)) if A.anonymize else None
ANON_RE = re.compile("|".join(re.escape(k) for k in sorted(ANON, key=len, reverse=True))) if ANON else None
MAC_RE = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}(?![0-9A-Fa-f])")
IP_RE = re.compile(r"(?<![0-9.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9.])")
SEEN = set()
PUBLIC_DNS = {"1.1.1.1", "1.0.0.1", "8.8.8.8", "8.8.4.4", "9.9.9.9", "149.112.112.112"}    # not personal: kept

def _h(v: str, n: int) -> str:
    return hashlib.sha256(("demo:" + v).encode()).hexdigest()[:n]

def _mac(m: re.Match) -> str:     # keep the first octet (private/random bit) and the vendor, fake device part
    v = m.group(0); t = _h(v.upper(), 6)
    out = v[:9] + ":".join(t[i:i + 2] for i in (0, 2, 4))
    return out.upper() if v.isupper() or not any(c.islower() for c in v) else out

def _ip(m: re.Match) -> str:
    v = m.group(0)
    try:
        a = ipaddress.ip_address(v)
    except ValueError:
        return v
    if (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_unspecified or v.startswith("100.6")
            or v in PUBLIC_DNS):
        return v
    return "203.0.113." + str(int(_h(v, 2), 16) % 250 + 1)      # RFC 5737 documentation range

def anonymize(b: bytes) -> bytes:
    if not ANON and not A.dump_labels:
        return b
    t = b.decode("utf-8", "replace")
    if A.dump_labels:
        for v in re.findall(r'"((?:[^"\\]|\\.){1,120})"', t):
            SEEN.add(v)
    if ANON is not None:
        t = MAC_RE.sub(_mac, t)
        t = IP_RE.sub(_ip, t)
        if ANON_RE:
            t = ANON_RE.sub(lambda m: ANON[m.group(0)], t)
    return t.encode()

def dump_labels() -> None:
    if A.dump_labels:
        with lock, open(A.dump_labels, "w") as fh:
            fh.write("\n".join(sorted(SEEN)) + "\n")
SLOTS = threading.BoundedSemaphore(4)
def page(name):
    return ("""<!doctype html><html><head><meta charset=utf-8><style>body{margin:0;background:#111}</style></head><body><div id=host></div>
<script>const qs=new URLSearchParams(location.search);try{localStorage.setItem('console-ui', qs.get('st')||'{}')}catch(e){}
const context={element:document.getElementById('host'),grafana:{theme:{isDark:true},locationService:{push(){}}}};
(new Function('context', %s))(context);</script></body></html>""" % json.dumps(AFTER[name])).encode()
def rules():   # Grafana alert rules API for the Alarm Manager page, built read-only from grafana.db
    py = r'''
import sqlite3,json
c=sqlite3.connect("file:/opt/var/lib/grafana/grafana.db?mode=ro",uri=True)
st={}
for uid,s in c.execute("select rule_uid,current_state from alert_instance"): st.setdefault(uid,[]).append(s)
g={}
for uid,title,grp,lab,ann in c.execute("select uid,title,rule_group,labels,annotations from alert_rule"):
    ss=st.get(uid,[]); state="firing" if "Alerting" in ss else "pending" if "Pending" in ss else "inactive"
    g.setdefault(grp,[]).append({"name":title,"state":state,"labels":json.loads(lab or "{}"),"annotations":json.loads(ann or "{}"),"health":"ok","alerts":[]})
print(json.dumps({"status":"success","data":{"groups":[{"name":k,"file":"ASUS","rules":v} for k,v in g.items()]}}))
'''
    return anonymize(subprocess.run(SSH + ["/opt/bin/python3 -I -"], input=py.encode(), capture_output=True, timeout=60).stdout)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, b, ct="application/json"):
        self.send_response(200); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path.startswith("/d/console-"): return self.send(page(u.path[len("/d/console-"):]), "text/html")
        if u.path == "/api/prometheus/grafana/api/v1/rules": return self.send(rules())
        if "/api/datasources/proxy/" in u.path and "/api/v1/" in u.path:
            sub = u.path.split("/api/v1/", 1)[1]
            url = "http://127.0.0.1:9090/api/v1/" + sub + "?" + u.query
            b = b""
            # dropbear drops part of a burst of parallel sessions (empty output): at most SSH_SLOTS at a time, 3 tries.
            for _ in range(3):
                with SLOTS:
                    b = subprocess.run(SSH + ["wget -qO- " + shlex.quote(url) + " || echo WGETFAIL"], capture_output=True, timeout=90).stdout
                if b.strip():
                    break
            try:
                j = json.loads(b); st = j.get("status"); n = len(j["data"]["result"]) if isinstance(j.get("data"), dict) and "result" in j["data"] else len(j.get("data") or [])
                err = j.get("error", "")
            except Exception:
                st, n, err = "badjson", -1, b[:120].decode(errors="replace"); b = json.dumps({"status": "error", "error": err}).encode()
            q = dict(urllib.parse.parse_qsl(u.query)).get("query") or dict(urllib.parse.parse_qsl(u.query)).get("match[]") or sub
            with lock, open(LOG, "a") as fh: fh.write(json.dumps({"ref": self.headers.get("Referer", "")[-60:], "path": sub, "q": q, "st": st, "n": n, "err": err}) + "\n")
            b = anonymize(b); dump_labels()
            return self.send(b)
        with lock, open(LOG, "a") as fh: fh.write(json.dumps({"ref": self.headers.get("Referer", "")[-60:], "path": u.path, "q": "", "st": "404", "n": -1, "err": ""}) + "\n")
        self.send_response(404); self.end_headers()
# Open the shared SSH master once before serving: in a cold start, the first burst of parallel sessions would race to
# become the master and some come back empty.
subprocess.run(SSH + ["true"], capture_output=True, timeout=30)
http.server.ThreadingHTTPServer(("127.0.0.1", A.http_port), H).serve_forever()
