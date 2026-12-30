#!/opt/bin/python3
"""LAN-only HTTP trigger for the firmware's own Ookla speed test (/usr/sbin/ookla).

The Grafana sidebar card calls it from the browser:
  POST /run     start a test (only from an allowed Grafana origin, one at a time, with a cooldown)
  GET  /status  {"state": "idle"|"running", "phase", "progress", "bps", "ping_ms", "jitter_ms", "dl_bps", "ul_bps",
                 "server", "location", "isp", "error", "last", "cooldown_left"}
  GET  /history newest results of this service and of the ASUS web UI (read-only), max 30

Memory: the resident part is only a small listener (socket, select, json: about 11 MB of the router's 1 GB). The
real work runs in short-lived child processes of this same file, which exit when done:
  asus_speedtest.py CONF              listener (started by /opt/etc/init.d/S99asus_speedtest)
  asus_speedtest.py --run CONF        one speed test: runs ookla, writes the live state file, saves the result
  asus_speedtest.py --history CONF    prints the merged history (cached by the listener until a file changes)
  asus_speedtest.py --settings CONF   prints the listener settings (bind addresses, origins...), once at start
Only the child modes import asus_exporter (config, ICMP probe, Ookla parsing).

During a test a background ICMP probe (speedtest_bufferbloat_target, default 1.1.1.1, every 0.25 s) records the
latency before and during the download and upload: the result gets idle/loaded latency and a bufferbloat grade.

Results go to speedtest_results_file (USB, never JFFS); the collector exports the newest one to Prometheus. The live
state of a running test is speedtest_state_file (RAM, /tmp). Python stdlib only. Settings come from the [main]
section of /opt/etc/asus_exporter.conf (speedtest_* keys).
"""
import json
import os
import select
import socket
import sys
import time

SCRIPT = os.path.abspath(__file__)
PHASES = {"ping": (0.0, 0.1), "download": (0.1, 0.55), "upload": (0.55, 1.0)}
REASONS = {200: "OK", 202: "Accepted", 204: "No Content", 403: "Forbidden", 404: "Not Found", 409: "Conflict",
           429: "Too Many Requests", 503: "Service Unavailable"}


def log(msg: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


def idle_state(error=None, progress=0.0) -> dict:
    return {"state": "idle", "phase": None, "progress": progress, "bps": None, "error": error, "started": None,
            "ping_ms": None, "jitter_ms": None, "dl_bps": None, "ul_bps": None, "server": "", "location": "", "isp": ""}


def write_json(path: str, data: dict) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def read_json(path: str):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def ookla_running() -> bool:
    """A test started from the ASUS web UI (process "ookla"), read from /proc without spawning anything."""
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open(f"/proc/{p}/comm") as f:
                    if f.read().strip() == "ookla":
                        return True
            except OSError:
                pass
    return False


# ---------------------------------------------------------------- child modes (import asus_exporter)

def _exporter():
    sys.path.insert(0, os.path.dirname(SCRIPT))
    import asus_exporter
    return asus_exporter


def firmware_config_url() -> str:
    """The embed configuration the router's own Speedtest page passes to ookla (read from the firmware)."""
    import re
    rx = re.compile(rb"https://config\.speedtest\.net/v1/embed/[A-Za-z0-9]+/config")
    # Up to 3006.102.9 the URL was in rc/httpd; 3006.102.10 keeps several profiles in libshared.so (all of them work:
    # each returns the same server list), and ookla without -c fails with "Could not retrieve or read configuration".
    for path in ("/sbin/rc", "/usr/sbin/httpd", "/usr/lib/libshared.so"):
        try:
            with open(path, "rb") as f:
                m = rx.search(f.read())
            if m:
                return m.group(0).decode()
        except OSError:
            pass
    return ""


def _cmd(argv: list) -> str:
    import subprocess
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def lan_ips() -> list:
    """Every IPv4 address of the LAN bridge (br0): Grafana may be opened on any of them (10.0.0.2, 10.0.0.3...)."""
    import re
    ips = re.findall(r"\binet (\d{1,3}(?:\.\d{1,3}){3})/", _cmd(["ip", "-4", "-o", "addr", "show", "dev", "br0"]))
    if not ips:
        ip = _cmd(["nvram", "get", "lan_ipaddr"]).strip()
        ips = [ip] if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip) else ["127.0.0.1"]
    return ips


def default_origins(ips: list) -> set:
    import re
    hosts = list(ips)
    name = _cmd(["nvram", "get", "lan_hostname"]).strip().lower()
    domain = _cmd(["nvram", "get", "lan_domain"]).strip().lower()
    if re.fullmatch(r"[a-z0-9-]+", name or ""):
        hosts.append(name)
        if re.fullmatch(r"[a-z0-9.-]+", domain or ""):
            hosts.append(f"{name}.{domain}")
    return {f"{proto}://{h}:3000" for h in hosts for proto in ("http", "https")}


def settings(cfg: dict) -> dict:
    binds = [b.strip() for b in cfg["speedtest_bind"].split(",") if b.strip()] or lan_ips()
    origins = ({o.strip().rstrip("/").lower() for o in cfg["speedtest_origins"].split(",") if o.strip()}
               or default_origins(binds))
    return {"binds": binds, "port": int(cfg["speedtest_port"]), "origins": sorted(origins),
            "results_file": cfg["speedtest_results_file"], "asus_history": cfg["speedtest_asus_history"],
            "state_file": cfg["speedtest_state_file"], "binary": cfg["speedtest_binary"],
            "cooldown": max(0, int(cfg["speedtest_cooldown_seconds"])),
            **tls_pair(cfg.get("speedtest_tls_cert", ""), cfg.get("speedtest_tls_key", ""))}


def tls_pair(certs: str, keys: str) -> dict:
    """First cert/key pair (same position in both comma lists) whose two files exist."""
    for c, k in zip(certs.split(","), keys.split(",")):
        c, k = c.strip(), k.strip()
        if c and k and os.path.isfile(c) and os.path.isfile(k):
            return {"tls_cert": c, "tls_key": k}
    return {"tls_cert": "", "tls_key": ""}


def load_history(results_file: str) -> list:
    data = read_json(results_file)
    hist = data.get("history", []) if isinstance(data, dict) else []
    return [r for r in hist if isinstance(r, dict)]


def history_all(cfg: dict, limit: int = 30) -> list:
    ax = _exporter()
    try:
        with open(cfg["speedtest_asus_history"]) as f:
            asus = ax.read_ookla_history(f.read(), "asus_ui")
    except OSError:
        asus = []
    seen, out = set(), []
    for r in sorted(load_history(cfg["speedtest_results_file"]) + asus, key=lambda r: -int(r.get("ts", 0))):
        if r.get("ts") in seen:
            continue
        seen.add(r.get("ts"))
        out.append(r)
    return out[:limit]


class Runner:
    """One speed test in its own process: publishes the live state to state_file and exits when done."""

    def __init__(self, cfg: dict):
        import threading
        ax = _exporter()
        self.ax = ax
        self.cfg = cfg
        self.lock = threading.Lock()
        self.results_file = cfg["speedtest_results_file"]
        self.state_file = cfg["speedtest_state_file"]
        self.keep = max(1, int(cfg["speedtest_history"]))
        self.timeout = max(30, int(cfg["speedtest_timeout_seconds"]))
        self.binary = cfg["speedtest_binary"]
        self.config_url = cfg["speedtest_config_url"] or firmware_config_url()
        self.bloat_target = cfg.get("speedtest_bufferbloat_target", "").strip()
        self.pinger_factory = ax.IcmpPinger    # replaced in tests
        self.state = dict(idle_state(), state="running", phase="starting", started=int(time.time()), pid=os.getpid())

    def _publish(self) -> None:
        """Writes the state for the listener (called with the lock held)."""
        try:
            write_json(self.state_file, self.state)
        except OSError:
            pass

    def _update(self, **kw) -> None:
        with self.lock:
            self.state.update(kw)
            self._publish()

    def run(self) -> int:
        import subprocess
        import threading
        with self.lock:
            self._publish()
        argv = [self.binary, "-f", "jsonl", "-p", "yes", "--progress-update-interval=500"]
        if self.config_url:
            argv += ["-c", self.config_url]
        error, result = None, None
        probe, pinger = None, None
        if self.bloat_target:
            try:
                pinger = self.pinger_factory(self.bloat_target)
                probe = self.ax.LatencyProbe(pinger, lambda: self.state.get("phase"))
                probe.start()
                time.sleep(1.0)                  # a few idle samples before ookla starts
            except OSError:                      # name not resolvable...: the test runs without it
                probe = None
        try:
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            killer = threading.Timer(self.timeout, proc.kill)
            killer.start()
            try:
                for line in proc.stdout:
                    line = line.strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    t = obj.get("type")
                    if t == "testStart":
                        srv = obj.get("server") or {}
                        self._update(server=str(srv.get("name") or ""), location=str(srv.get("location") or ""),
                                     isp=str(obj.get("isp") or ""))
                    elif t in PHASES:
                        sec = obj.get(t) or {}
                        lo, hi = PHASES[t]
                        prog = float(sec.get("progress") or 0)
                        bps = float(sec["bandwidth"]) * 8 if sec.get("bandwidth") else None
                        upd = {"phase": t, "progress": round(lo + (hi - lo) * min(1.0, prog), 3),
                               "bps": None if t == "ping" else bps}
                        if t == "ping":
                            upd.update(ping_ms=sec.get("latency"), jitter_ms=sec.get("jitter"))
                        elif bps:
                            upd["dl_bps" if t == "download" else "ul_bps"] = bps
                        self._update(**upd)
                    elif t == "result":
                        result = self.ax.normalize_ookla_result(obj, "dashboard")
                    elif t == "log" and str(obj.get("level", "")).lower() == "error":
                        error = str(obj.get("message") or "ookla error")[:200]
                proc.wait(timeout=10)
            finally:
                killer.cancel()
                proc.stdout.close()
            if result is None and not error:
                error = "Test interrupted (timeout)" if proc.returncode in (-9, 137) else f"ookla exited with code {proc.returncode}"
        except (OSError, subprocess.SubprocessError) as e:
            error = f"Could not run the test: {e}"[:200]
        if probe is not None:
            summary = self.ax.bufferbloat_summary(probe.stop())
            pinger.close()
            if result and summary:
                result.update(summary, bloat_target=self.bloat_target)
        if result and error:   # ookla logs recoverable errors (one connection timed out) and still finishes the test
            log(f"ookla: {error} (test completed)")
            error = None
        if result:
            try:
                hist = [result] + load_history(self.results_file)
                write_json(self.results_file, {"history": hist[: self.keep]})
            except OSError as e:
                error = f"Result not saved: {e}"[:200]
        with self.lock:
            self.state = dict(idle_state(error, 1.0 if result else 0.0), finished=time.time())
            self._publish()
        return 0 if result else 1


# ---------------------------------------------------------------- listener (resident, kept small)

def spawn_self(mode: str, conf: str, stdout=None) -> int:
    """Starts this file in a child mode, in its own session (a running test survives a listener restart)."""
    actions = [(os.POSIX_SPAWN_DUP2, stdout, 1)] if stdout is not None else []
    return os.posix_spawn(sys.executable, [sys.executable, SCRIPT, mode, conf], os.environ,
                          file_actions=actions, setsid=True)


class Listener:
    def __init__(self, s: dict, conf: str):
        self.s = s
        self.conf = conf
        self.origins = set(s["origins"])
        self.child = None             # pid of the running test, when started by this listener
        self.hist_cache = (None, b"")
        self.last_cache = (None, None)
        self.tls = tls_context(s.get("tls_cert", ""), s.get("tls_key", ""))

    def spawn(self, mode: str, stdout=None) -> int:
        return spawn_self(mode, self.conf, stdout)

    def reap(self) -> None:
        while True:
            try:
                pid, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                return
            if pid == 0:
                return
            if pid == self.child:
                self.child = None

    def _mtime(self, path: str):
        try:
            return os.stat(path).st_mtime_ns
        except OSError:
            return None

    def last(self):
        key = self._mtime(self.s["results_file"])
        if key != self.last_cache[0]:
            hist = load_history(self.s["results_file"])
            self.last_cache = (key, hist[0] if hist else None)
        return self.last_cache[1]

    def state(self) -> dict:
        self.reap()
        st = read_json(self.s["state_file"])
        if not isinstance(st, dict):
            return idle_state()
        if st.get("state") == "running" and not pid_alive(st.get("pid")) and self.child is None:
            st = dict(idle_state("Test interrupted (the test process stopped)"), finished=time.time())
            try:
                write_json(self.s["state_file"], st)
            except OSError:
                pass
        return st

    def status(self) -> dict:
        st = self.state()
        finished = st.pop("finished", None)
        st.pop("pid", None)
        st["last"] = self.last()
        st["cooldown_left"] = max(0, int(finished + self.s["cooldown"] - time.time())) if finished else 0
        return st

    def start(self) -> tuple:
        st = self.state()
        if st.get("state") == "running":
            return 409, {"error": "A test is already running."}
        finished = st.get("finished")
        left = int(finished + self.s["cooldown"] - time.time()) if finished else 0
        if left > 0:
            return 429, {"error": f"Wait {left} s before the next test.", "cooldown_left": left}
        if ookla_running():
            return 409, {"error": "The router is already running a speed test (ASUS web UI)."}
        if not os.access(self.s["binary"], os.X_OK):
            return 503, {"error": f"{self.s['binary']} not found."}
        try:      # written before the fork: the test process then replaces it with its own state (and its pid)
            write_json(self.s["state_file"], dict(idle_state(), state="running", phase="starting",
                                                  started=int(time.time()), pid=None))
        except OSError as e:
            return 503, {"error": f"State file not writable: {e}"[:200]}
        self.child = self.spawn("--run")
        return 202, {"state": "running"}

    def history(self) -> bytes:
        key = (self._mtime(self.s["results_file"]), self._mtime(self.s["asus_history"]))
        if key == self.hist_cache[0] and self.hist_cache[1]:
            return self.hist_cache[1]
        r, w = os.pipe()
        pid = self.spawn("--history", stdout=w)
        os.close(w)
        out, deadline = b"", time.time() + 20
        try:
            while time.time() < deadline:
                ready, _, _ = select.select([r], [], [], 1.0)
                if ready:
                    chunk = os.read(r, 65536)
                    if not chunk:
                        break
                    out += chunk
        finally:
            os.close(r)
        try:
            os.waitpid(pid, 0)
        except ChildProcessError:
            pass
        try:
            json.loads(out)
        except ValueError:
            return b'{"history": []}'
        self.hist_cache = (key, out)
        return out

    def respond(self, conn, code: int, body, origin) -> None:
        data = b"" if code == 204 else (body if isinstance(body, bytes) else json.dumps(body or {}).encode())
        head = [f"HTTP/1.1 {code} {REASONS.get(code, 'OK')}", "Server: asus-speedtest/2", "Connection: close"]
        if origin in self.origins:
            head += [f"Access-Control-Allow-Origin: {origin}", "Access-Control-Allow-Methods: GET, POST, OPTIONS",
                     "Access-Control-Allow-Headers: Content-Type", "Vary: Origin"]
        if code != 204:
            head += ["Content-Type: application/json", "Cache-Control: no-store", f"Content-Length: {len(data)}"]
        conn.sendall(("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + data)

    def handle(self, conn) -> None:
        conn.settimeout(3)
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 16384:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
        lines = data.split(b"\r\n\r\n", 1)[0].decode("latin-1").split("\r\n")
        parts = lines[0].split()
        if len(parts) < 2:
            return
        method, path = parts[0].upper(), parts[1].split("?")[0]
        origin = None
        for line in lines[1:]:
            k, sep, v = line.partition(":")
            if sep and k.strip().lower() == "origin":
                origin = v.strip()
        if method == "OPTIONS":
            return self.respond(conn, 204 if origin in self.origins else 403, None, origin)
        if method == "GET" and path == "/status":
            return self.respond(conn, 200, self.status(), origin)
        if method == "GET" and path == "/history":
            return self.respond(conn, 200, self.history(), origin)
        if method == "POST" and path == "/run":
            # Browsers always send Origin on cross-origin POST: only the Grafana dashboard may start a test.
            if origin not in self.origins:
                return self.respond(conn, 403, {"error": "origin not allowed"}, origin)
            code, body = self.start()
            return self.respond(conn, code, body, origin)
        return self.respond(conn, 404, {"error": "not found"}, origin)

    def secure(self, conn):
        """Same port for both: a TLS ClientHello starts with byte 0x16 (Grafana opened over https), anything else
        is plain HTTP (Grafana over http, curl). Peeking leaves the byte in the socket."""
        conn.settimeout(3)
        if self.tls is not None and conn.recv(1, socket.MSG_PEEK) == b"\x16":
            return self.tls.wrap_socket(conn, server_side=True)
        return conn

    def serve(self, socks: list, stop=None) -> None:
        while stop is None or not stop():
            ready, _, _ = select.select(socks, [], [], 1.0)
            self.reap()
            for s in ready:
                try:
                    conn, _ = s.accept()
                except OSError:
                    continue
                try:
                    conn = self.secure(conn)
                    self.handle(conn)
                except (OSError, ValueError):
                    pass
                finally:
                    conn.close()


def tls_context(cert: str, key: str):
    """HTTPS for the dashboard buttons when Grafana is served over https (the browser blocks http calls from an https
    page). Uses the router's own certificate; None (plain HTTP only) when it is missing or unreadable."""
    if not (cert and key and os.path.isfile(cert) and os.path.isfile(key)):
        return None
    try:
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(cert, key)
        return ctx
    except (ImportError, OSError, ValueError) as e:
        log(f"TLS off: {e}")
        return None


def listen(addr: str, port: int):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((addr, port))
    s.listen(16)
    return s


def read_settings(conf: str) -> dict:
    """Runs this file with --settings (imports asus_exporter in a child, so the listener stays small)."""
    r, w = os.pipe()
    pid = spawn_self("--settings", conf, w)
    os.close(w)
    out = b""
    while True:
        chunk = os.read(r, 65536)
        if not chunk:
            break
        out += chunk
    os.close(r)
    os.waitpid(pid, 0)
    return json.loads(out)


def main() -> int:
    args = sys.argv[1:]
    mode = args.pop(0) if args and args[0].startswith("--") else "--listen"
    conf = args[0] if args else "/opt/etc/asus_exporter.conf"
    if mode == "--settings":
        print(json.dumps(settings(_exporter().load_config(conf))))
        return 0
    if mode == "--history":
        print(json.dumps({"history": history_all(_exporter().load_config(conf))}))
        return 0
    if mode == "--run":
        return Runner(_exporter().load_config(conf)).run()
    s = read_settings(conf)
    socks = [listen(b, s["port"]) for b in s["binds"]]   # one per LAN address; never 0.0.0.0 (WAN, guest networks)
    log(f"asus_speedtest listening on {', '.join(s['binds'])} port {s['port']} (HTTP + HTTPS when a certificate is "
        f"set), origins {s['origins']}")
    Listener(s, conf).serve(socks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
