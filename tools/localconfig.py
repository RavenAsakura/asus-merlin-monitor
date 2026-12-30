"""Reads config.env (copy of config.env.example, KEY=VALUE lines) at the repository root for the Python tools."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path: str = os.path.join(ROOT, "config.env")) -> dict:
    out = {}
    try:
        with open(path) as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip("'\"")
    except OSError:
        pass
    return out


def router() -> tuple:
    """(user@host, port) from config.env, defaults admin@192.168.50.1 and 22 (ASUS factory LAN address)."""
    c = load()
    return c.get("ROUTER") or "admin@192.168.50.1", int(c.get("SSH_PORT") or 22)
