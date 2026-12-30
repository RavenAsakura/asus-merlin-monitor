#!/usr/bin/env python3
"""Copies the router backups (asus_backup.sh, /tmp/mnt/asus/asus-backups) to this PC.

  tools/pull_backups.py [--host user@router] [--port 22] [--dest ~/Backups/asus-router]   (defaults: config.env)
                        [--keep-daily 30] [--keep-system 4] [--wait-minutes 10] [--rate-mb 2]

Only new or changed files are downloaded (over SSH, key authentication). An archive is taken only once its .sha256
exists (written by the router after the archive is complete) and only if the downloaded bytes match it, so a backup
still being written is skipped until the next run. The PC keeps more history than the USB disk (14 nights, 2 weekly
images): --keep-daily nights and --keep-system weekly images. After a successful run the router gets
asus_router_backup_offsite_* metrics (dashboard: Router & Monitoring Health > Last Copy to PC).

The copies hold the router settings and passwords (meta/nvram.cfg, Pi-hole Teleporter): the folder is private (0700).
Run daily by tools/systemd/asus-backup-pull.timer (see README).
"""
import argparse
import fcntl
import hashlib
import os
import re
import shlex
import subprocess
import sys
import time
import localconfig  # noqa: E402  (tools/localconfig.py: ROUTER and SSH_PORT from config.env)

REMOTE = "/tmp/mnt/asus/asus-backups"
TEXTFILE = "/opt/var/lib/node_exporter/textfile/asus_backup_offsite.prom"
NAME_RE = re.compile(r"^(asus_restore\.sh|RESTORE\.txt|(daily|system)/asus-(daily|system)-\d{8}-\d{6}"
                     r"(\.pihole-FTL\.db)?\.(tar\.gz|gz)(\.sha256)?)$")


def log(msg):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


class Router:
    def __init__(self, host, port):
        self.base = ["ssh", "-p", str(port), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", host]

    def run(self, cmd, **kw):
        return subprocess.run(self.base + [cmd], check=True, **kw)

    def listing(self):
        # Sizes from ls (file metadata only). Not "wc -c < file": BusyBox wc reads the whole file, so every listing
        # read all the backups (~2.3 GB) from the USB disk, evicted the router's page cache and stalled it for
        # minutes (2026-12-11).
        cmd = (f"cd {REMOTE} && for f in asus_restore.sh RESTORE.txt daily/* system/*; do "
               '[ -f "$f" ] && set -- $(ls -ln "$f") && echo "$5 $f"; done; true')
        out = self.run(cmd, capture_output=True, text=True, timeout=60).stdout
        files = {}
        for line in out.splitlines():
            size, _, name = line.partition(" ")
            if NAME_RE.match(name) and size.isdigit():
                files[name] = int(size)
        return files

    def fetch(self, name, path, rate_mb=0.0):
        """Copies one file. rate_mb > 0 caps the speed (MB/s): at full speed (~15 MB/s) the USB disk is so busy
        that the router's own monitoring misses scrapes (seen 2026-12-11, 1.3 GB copy, 3 lost minutes)."""
        cmd = f"nice -n 19 cat {shlex.quote(REMOTE + '/' + name)}"
        if rate_mb <= 0:
            with open(path, "wb") as fh:
                self.run(cmd, stdout=fh, timeout=3600)
            return
        chunk, start, done = 1 << 20, time.monotonic(), 0
        with open(path, "wb") as fh, subprocess.Popen(self.base + [cmd], stdout=subprocess.PIPE) as p:
            while True:
                data = p.stdout.read(chunk)
                if not data:
                    break
                fh.write(data)
                done += len(data)
                ahead = done / (rate_mb * 1e6) - (time.monotonic() - start)
                if ahead > 0:
                    time.sleep(ahead)
                if time.monotonic() - start > 3600:
                    p.kill()
                    raise subprocess.TimeoutExpired(cmd, 3600)
            if p.wait() != 0:
                raise subprocess.CalledProcessError(p.returncode, cmd)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prune(dest, sub, kind, keep):
    """Keeps the newest <keep> backup sets of daily/ or system/ (archive, .sha256, Pi-hole history)."""
    d = os.path.join(dest, sub)
    if not os.path.isdir(d):
        return []
    stamps = sorted({m.group(1) for f in os.listdir(d) if (m := re.match(rf"asus-{kind}-(\d{{8}}-\d{{6}})", f))},
                    reverse=True)
    gone = []
    for stamp in stamps[keep:]:
        for f in os.listdir(d):
            if f.startswith(f"asus-{kind}-{stamp}"):
                os.remove(os.path.join(d, f))
                gone.append(f"{sub}/{f}")
    return gone


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    host, port = localconfig.router()
    ap.add_argument("--host", default=host)
    ap.add_argument("--port", type=int, default=port)
    ap.add_argument("--dest", default="~/Backups/asus-router",
                    help="its parent folder must already exist (it is never created)")
    ap.add_argument("--keep-daily", type=int, default=30)
    ap.add_argument("--keep-system", type=int, default=4)
    ap.add_argument("--rate-mb", type=float, default=2.0, help="max MB/s (0 = no limit), keeps the router responsive")
    ap.add_argument("--wait-minutes", type=int, default=10, help="wait this long for the router (after a resume)")
    a = ap.parse_args()

    # The backup disk may be an external or encrypted one that is not mounted: then the parent directory is
    # missing and nothing is written, instead of filling the empty mount point on the system disk.
    a.dest = os.path.expanduser(a.dest)
    parent = os.path.dirname(os.path.abspath(a.dest))
    if not os.path.isdir(parent):
        log(f"ERROR: {parent} does not exist (backup disk not mounted?)")
        return 1
    os.makedirs(a.dest, mode=0o700, exist_ok=True)
    os.chmod(a.dest, 0o700)
    lock = open(os.path.join(a.dest, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another copy is running")
        return 0

    r = Router(a.host, a.port)
    # After the PC wakes from suspend, systemd runs the missed timer at once, before the network is back:
    # wait for the router (up to --wait-minutes) instead of failing until the next day.
    # The router can also answer SSH before its USB disk is mounted (seen 2026-12-12 19:50, right after a boot): an
    # empty listing means "not ready yet" too, so it is retried the same way.
    deadline = time.time() + a.wait_minutes * 60
    while True:
        try:
            remote = r.listing()
            if any(n.startswith("daily/") for n in remote):
                break
            problem, why = f"no backups found in {REMOTE} on the router", "USB disk not mounted yet?"
        except subprocess.SubprocessError as e:
            problem, why = f"router not reachable over SSH: {e}", "network still coming up?"
        if time.time() >= deadline:
            log(f"ERROR: {problem}")
            return 1
        log(f"{problem} ({why}), retrying in 30 s")
        time.sleep(30)
    got, failed = [], []
    for name in sorted(remote):
        if name.endswith(".sha256"):
            continue
        local = os.path.join(a.dest, name)
        os.makedirs(os.path.dirname(local), mode=0o700, exist_ok=True)
        is_archive = name.startswith(("daily/", "system/"))
        if is_archive and name + ".sha256" not in remote:
            log(f"skip {name}: no checksum yet (backup still running?)")
            continue
        if os.path.exists(local) and os.path.getsize(local) == remote[name] and \
                (not is_archive or os.path.exists(local + ".sha256")):
            continue
        tmp = local + ".part"
        try:
            r.fetch(name, tmp, a.rate_mb)
            if is_archive:
                r.fetch(name + ".sha256", tmp + ".sha256")
                with open(tmp + ".sha256") as fh:
                    want = fh.read().split()[0]
                if sha256(tmp) != want:
                    raise ValueError("checksum mismatch")
                os.replace(tmp + ".sha256", local + ".sha256")
            os.replace(tmp, local)
            os.chmod(local, 0o600)
            got.append(name)
            log(f"copied {name} ({remote[name] / 1e6:.1f} MB)")
        except (subprocess.SubprocessError, OSError, ValueError, IndexError) as e:
            failed.append(name)
            log(f"ERROR {name}: {e}")
            for f in (tmp, tmp + ".sha256"):
                if os.path.exists(f):
                    os.remove(f)
    gone = prune(a.dest, "daily", "daily", a.keep_daily) + prune(a.dest, "system", "system", a.keep_system)
    for f in gone:
        log(f"pruned {f}")

    files = [os.path.join(dp, f) for dp, _, fs in os.walk(a.dest) for f in fs if not f.startswith(".")]
    total = sum(os.path.getsize(f) for f in files)
    dailies = len([f for f in files if re.search(r"asus-daily-.*\.tar\.gz$", f)])
    systems = len([f for f in files if re.search(r"asus-system-\d{8}-\d{6}\.tar\.gz$", f)])
    ok = 0 if failed else 1
    metrics = (
        "# HELP asus_router_backup_offsite_last_run_timestamp_seconds Last run of the copy to the PC (pull_backups.py).\n"
        "# TYPE asus_router_backup_offsite_last_run_timestamp_seconds gauge\n"
        f"asus_router_backup_offsite_last_run_timestamp_seconds {int(time.time())}\n"
        "# HELP asus_router_backup_offsite_last_status 1 when the last copy to the PC had no errors.\n"
        "# TYPE asus_router_backup_offsite_last_status gauge\n"
        f"asus_router_backup_offsite_last_status {ok}\n"
        "# HELP asus_router_backup_offsite_bytes Size of all backups kept on the PC.\n"
        "# TYPE asus_router_backup_offsite_bytes gauge\n"
        f"asus_router_backup_offsite_bytes {total}\n"
        "# HELP asus_router_backup_offsite_archives Backups kept on the PC, by kind.\n"
        "# TYPE asus_router_backup_offsite_archives gauge\n"
        f'asus_router_backup_offsite_archives{{kind="daily"}} {dailies}\n'
        f'asus_router_backup_offsite_archives{{kind="system"}} {systems}\n')
    try:
        prev = r.run(f"sed -n 's/^asus_router_backup_offsite_last_success_timestamp_seconds //p' {TEXTFILE} 2>/dev/null; true",
                     capture_output=True, text=True, timeout=30).stdout.strip()
        last_ok = int(time.time()) if ok else int(float(prev or 0))
        metrics += ("# HELP asus_router_backup_offsite_last_success_timestamp_seconds Last copy to the PC without errors.\n"
                    "# TYPE asus_router_backup_offsite_last_success_timestamp_seconds gauge\n"
                    f"asus_router_backup_offsite_last_success_timestamp_seconds {last_ok}\n")
        r.run(f"cat > {TEXTFILE}.tmp && mv -f {TEXTFILE}.tmp {TEXTFILE}", input=metrics, text=True, timeout=30)
    except (subprocess.SubprocessError, ValueError) as e:
        log(f"WARNING: could not write the dashboard metrics on the router: {e}")
    log(f"done: {len(got)} copied, {len(failed)} failed, {len(gone)} pruned, {dailies} nightly + {systems} weekly "
        f"backups on the PC ({total / 1e9:.2f} GB) in {a.dest}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
