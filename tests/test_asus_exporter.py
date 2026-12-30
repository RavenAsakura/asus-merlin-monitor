"""Unit tests for the parsers of collector/asus_exporter.py (stdlib unittest).

Run: python3 -m unittest discover -s tests -v
"""

import importlib.util
import json
import os
import re
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
spec = importlib.util.spec_from_file_location(
    "asus_exporter", os.path.join(HERE, "..", "collector", "asus_exporter.py"))
ax = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ax)


def fx(name, mode="r"):
    with open(os.path.join(FIX, name), mode) as fh:
        return fh.read()


class TestRegistry(unittest.TestCase):
    def test_escape_and_reject(self):
        r = ax.Registry()
        r.gauge("m", "h", 1, {"a": 'x"y\\z\nw'})
        r.gauge("m", "h", float("nan"), {"a": "nan"})
        r.gauge("m", "h", float("inf"), {"a": "inf"})
        r.gauge("m", "h", "abc", {"a": "str"})
        out = r.render()
        self.assertIn('m{a="x\\"y\\\\z\\nw"} 1', out)
        self.assertNotIn("nan", out.lower().replace("# help", ""))
        self.assertEqual(r.rejected, 3)

    def test_duplicate_series_last_wins(self):
        r = ax.Registry()
        r.gauge("m", "h", 1, {"a": "1"})
        r.gauge("m", "h", 2, {"a": "1"})
        self.assertEqual(r.render().count('m{a="1"}'), 1)
        self.assertIn('m{a="1"} 2', r.render())


class TestParsers(unittest.TestCase):
    def test_chanspec(self):
        self.assertEqual(ax.parse_chanspec("6 (0x1006)")["width_mhz"], 20)
        c = ax.parse_chanspec("44/80 (0xe22a)")
        self.assertEqual((c["channel"], c["width_mhz"], c["band_hint"]), (44, 80, "5GHz"))
        c = ax.parse_chanspec("6g69/160 (0x694f)")
        self.assertEqual((c["channel"], c["width_mhz"], c["band_hint"]), (69, 160, "6GHz"))
        self.assertEqual(ax.parse_chanspec("36l")["width_mhz"], 40)
        self.assertEqual(ax.parse_chanspec("6g37/320-1")["width_mhz"], 320)
        self.assertEqual(ax.parse_chanspec("wl: Bad Address"), {})
        self.assertEqual(ax.parse_chanspec(""), {})

    def test_chanim(self):
        s = ax.parse_chanim_stats(fx("chanim_stats.txt"))
        self.assertIn("busy", s)
        self.assertTrue(0 <= int(s["busy"]) <= 100)

    def test_sta_info_vht(self):
        s = ax.parse_sta_info(fx("sta_info_vht.txt"))
        for k in ("rssi_dbm", "tx_bytes", "rx_bytes", "idle_seconds", "connected_seconds", "tx_rate_kbps", "auth"):
            self.assertIn(k, s)
        self.assertLess(s["rssi_dbm"], 0)
        self.assertEqual(s["associated"], 1)
        self.assertEqual(s["phy"], "VHT")

    def test_sta_info_eht_mlo(self):
        s = ax.parse_sta_info(fx("sta_info_eht_mlo.txt"))
        self.assertEqual(s["phy"], "EHT")
        self.assertEqual(s.get("mlo_capable"), 1)
        self.assertEqual(ax.wifi_generation("EHT", "5GHz"), "Wi-Fi 7")
        self.assertEqual(ax.wifi_generation("HE", "6GHz"), "Wi-Fi 6E")

    def test_sta_info_garbage(self):
        self.assertEqual(ax.parse_sta_info("wl: Bad Address"), {})

    def test_networkmap_walk(self):
        allw = ax.walk_networkmap(json.loads(fx("allwclientlist.json")))
        self.assertTrue(allw)
        self.assertTrue(all(ax.MAC_RE.match(e["mac"]) for e in allw))
        mld = [e for e in allw if "mld_mac" in e["attrs"]]
        self.assertEqual(len(mld), 1)
        # MLD MAC is an attribute, not another client
        self.assertNotIn(mld[0]["attrs"]["mld_mac"], [e["mac"] for e in allw])

    def test_networkmap_odd_shapes(self):
        data = {"R": {"2G": [], "6G_1": {"AA:BB:CC:0B:B1:42": None, "bad": {}},
                      "5G": {"11:22:33:16:60:75": {"ifname": 5}}}, "X": "str"}
        out = ax.walk_networkmap(data)
        self.assertEqual(sorted(e["mac"] for e in out), ["11:22:33:16:60:75", "AA:BB:CC:0B:B1:42"])
        self.assertEqual(ax.walk_networkmap([]), [])
        self.assertEqual(ax.group_to_band("6G_1"), "6GHz")
        self.assertEqual(ax.group_to_band("2G"), "2.4GHz")
        self.assertIsNone(ax.group_to_band("SDN"))

    def test_load_json_partial(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write('{"a": {"5G": {')
        try:
            with self.assertRaises(ax.SourceError):
                ax.load_json_retry(fh.name, retries=1, delay=0)
        finally:
            os.unlink(fh.name)
        with self.assertRaises(ax.SourceError):
            ax.load_json_retry("/nonexistent/file.json", retries=0)

    def test_arp_leases_fdb(self):
        arp = ax.parse_arp(fx("arp.txt"))
        self.assertTrue(all(ax.MAC_RE.match(m) for m in arp))
        self.assertNotIn("00:00:00:00:00:00", arp)
        leases = ax.parse_leases("86400 6a:a1:b4:9c:ff:32 10.0.0.251 iPad *\n1 aa:bb:cc:0b:b1:42 10.0.0.9 * *\n")
        self.assertEqual(leases["6A:A1:B4:9C:FF:32"]["hostname"], "iPad")
        self.assertEqual(leases["AA:BB:CC:0B:B1:42"]["hostname"], "")
        fdb = ax.parse_showmacs(fx("showmacs_br0.txt"), {5: "wl1.1", 1: "eth1"})
        self.assertTrue(any(v["port"] == "wl1.1" for v in fdb.values()))

    def test_parse_neigh_drops_stale(self):
        txt = ("10.0.0.10 dev br0 lladdr a2:49:3e:45:f5:8c ref 1 used 4793/0/4792 probes 1 REACHABLE\n"
               "10.0.0.32 dev br0 lladdr 40:c7:11:93:00:5b used 78/78/53 probes 1 STALE\n"
               "10.0.0.215 dev br0 lladdr 6a:35:39:b4:51:fe used 12000/12000/11900 probes 1 STALE\n"
               "10.0.0.9 dev br0 lladdr aa:bb:cc:9f:89:da used 9000/9000/9000 probes 0 PERMANENT\n"
               "10.0.0.50 dev br0 lladdr aa:bb:cc:37:06:b1 used 3/3/3 probes 1 DELAY\n"
               "10.0.0.51 dev br0  used 5/5/5 probes 6 FAILED\n"
               "10.0.0.52 dev br0 lladdr aa:bb:cc:43:aa:33 used 1/1/1 probes 3 INCOMPLETE\n"
               "garbage\n")
        arp = ax.parse_neigh(txt, 300)
        self.assertEqual(set(arp), {"A2:49:3E:45:F5:8C", "40:C7:11:93:00:5B", "AA:BB:CC:9F:89:DA", "AA:BB:CC:37:06:B1"})
        self.assertEqual(arp["40:C7:11:93:00:5B"], {"ip": "10.0.0.32", "device": "br0"})
        self.assertNotIn("6A:35:39:B4:51:FE", arp)

    def test_custom_clientlist(self):
        n = ax.parse_custom_clientlist("<iPad>6A:A1:B4:9C:FF:32>0>21>>>>><06:5D:F0:D5:BA:E8>06:5D:F0:D5:BA:E8>0>32>>>>>")
        self.assertEqual(n, {"6A:A1:B4:9C:FF:32": "iPad"})

    def test_ping(self):
        r = ax.parse_ping(fx("ping.txt"))
        self.assertEqual(r["loss_ratio"], 0)
        self.assertGreater(r["rtt_avg_seconds"], 0)
        r = ax.parse_ping("3 packets transmitted, 0 packets received, 100% packet loss")
        self.assertEqual(r["loss_ratio"], 1.0)
        self.assertNotIn("rtt_avg_seconds", r)

    def test_rstats(self):
        h = ax.parse_rstats(fx("rstats-history.bin", "rb"))
        self.assertGreater(len(h["daily"]), 0)
        self.assertGreater(len(h["monthly"]), 0)
        for k, (rx, tx) in h["daily"].items():
            self.assertRegex(k, r"^\d{4}-\d{2}-\d{2}$")
            self.assertGreaterEqual(rx, 0)
        for k in h["monthly"]:
            self.assertRegex(k, r"^\d{4}-\d{2}$")
        with self.assertRaises(ax.SourceError):
            ax.parse_rstats(b"XX" + b"\0" * 3000)
        with self.assertRaises(ax.SourceError):
            ax.parse_rstats(b"RS01")


class TestReadText(unittest.TestCase):
    def test_reads_in_small_chunks(self):
        # kernel 5.15 /proc/sys files fail with ENOMEM when one read asks for megabytes
        import builtins, errno, io
        from unittest import mock
        class SysctlFile(io.BytesIO):
            def read(self, n=-1):
                if n is None or n < 0 or n > 1048576:
                    raise OSError(errno.ENOMEM, "Cannot allocate memory")
                return super().read(n)
        real_open = builtins.open
        def fake_open(path, mode="r", *a, **k):
            if path == "/proc/sys/fake":
                return SysctlFile(b"740\n")
            return real_open(path, mode, *a, **k)
        with mock.patch("builtins.open", fake_open):
            self.assertEqual(ax.read_text("/proc/sys/fake").strip(), "740")

    def test_max_bytes_and_large_files(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"x" * 200000)
        try:
            self.assertEqual(len(ax.read_text(fh.name)), 200000)
            self.assertEqual(len(ax.read_text(fh.name, max_bytes=70000)), 70000)
        finally:
            os.unlink(fh.name)


class TestAppTraffic(unittest.TestCase):
    def test_bw_mon(self):
        cfg = dict(ax.DEFAULTS, app_traffic_file=os.path.join(FIX, "bw_mon_trf.json"),
                   app_traffic_max_age_seconds="1e12")
        c = ax.Collector(cfg)
        c.clients = {"36:68:ED:8C:27:87": {"hostname": "ThinkPad", "medium": "wifi",
                                           "mld_mac": "E0:E2:58:B6:A4:F0"}}
        c.collect_app_traffic()
        out = c.reg.render()
        # MLD MAC resolved to the client name; duplicate MAC spellings are summed.
        self.assertIn('asus_router_app_receive_bytes_total{app="linkedin",mac="E0:E2:58:B6:A4:F0",'
                      'medium="wifi",name="ThinkPad"} 3270000', out)
        self.assertIn('app="TLS/SSL",mac="40:C7:11:93:00:5B",medium="unknown",name="40:C7:11:93:00:5B"} 12640454', out)
        self.assertNotIn("tiktok", out)
        self.assertEqual(c.reg.rejected, 2)
        stale = ax.Collector(dict(cfg, app_traffic_max_age_seconds="0"))
        stale.clients = {}
        with self.assertRaises(ax.SourceError):
            stale.collect_app_traffic()


class TestServiceClassification(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(ax.classify_names(["rr3---sn-abc.googlevideo.com"]), "YouTube")
        self.assertEqual(ax.classify_names(["api16-normal-c-alisg.tiktokv.com.bytewlb.akadns.net"]), "TikTok")
        # A service name wins over the CDN CNAME seen for the same IP.
        self.assertEqual(ax.classify_names(["e28622.a.akamaiedge.net", "gateway.icloud.com"]), "Apple")
        self.assertEqual(ax.classify_names(["e28622.a.akamaiedge.net"]), "Akamai CDN")
        self.assertEqual(ax.classify_names(["cdn.foo.example.co.uk"]), "example.co.uk")
        self.assertEqual(ax.classify_names(["notyoutube.com"]), "notyoutube.com")
        self.assertEqual(ax.classify_names([]), "")

    def test_ip_helpers(self):
        self.assertEqual(ax.ip_from_le_int(0x2000000A), "10.0.0.32")
        self.assertEqual(ax.ip_from_le_int(0), "")
        self.assertTrue(ax.is_private_ipv4("192.168.52.10"))
        self.assertTrue(ax.is_private_ipv4("100.64.1.1"))
        self.assertFalse(ax.is_private_ipv4("142.250.1.1"))

    def test_ct_flow(self):
        ln = ("ipv4     2 tcp      6 98 TIME_WAIT src=10.0.0.10 dst=142.250.1.1 sport=41743 dport=443 packets=4 "
              "bytes=268 src=142.250.1.1 dst=192.168.15.2 sport=443 dport=41743 packets=3 bytes=196 [ASSURED] mark=0 use=2")
        key, proto, src, dst, dport, up, down = ax.parse_ct_flow(ln)
        self.assertEqual((proto, src, dst, dport, up, down), ("tcp", "10.0.0.10", "142.250.1.1", "443", 268, 196))
        self.assertIsNone(ax.parse_ct_flow("ipv6 10 tcp 6 1 src=::1"))
        self.assertIsNone(ax.parse_ct_flow("garbage"))

    def test_dns_log(self):
        lines = [
            "Dec  3 10:24:04 dnsmasq[1]: query[A] edge.microsoft.com from 10.0.0.10",
            "Dec  3 10:24:04 dnsmasq[1]: reply edge.microsoft.com is <CNAME>",
            "Dec  3 10:24:04 dnsmasq[1]: reply edge-microsoft-com.ax-0002.ax-msedge.net is <CNAME>",
            "Dec  3 10:24:04 dnsmasq[1]: reply ax-0002.ax-msedge.net is 150.171.28.11",
            "Dec  3 10:24:04 dnsmasq[1]: cached-stale ax-0002.ax-msedge.net is 150.171.27.11",
            "Dec  3 10:24:05 dnsmasq[1]: reply e1.a.akamaiedge.net is 23.222.237.218",
            "Dec  3 10:24:05 dnsmasq[1]: reply 11.29.171.150.in-addr.arpa is NXDOMAIN",
        ]
        m, chain = ax.parse_dns_log(lines)
        self.assertEqual(ax.classify_names(m["150.171.28.11"]), "Microsoft")
        self.assertEqual(ax.classify_names(m["150.171.27.11"]), "Microsoft")
        self.assertEqual(m["23.222.237.218"], {"e1.a.akamaiedge.net"})
        self.assertEqual(len(m), 3)

    def test_ip_labels(self):
        self.assertEqual(ax.parse_ip_labels("198.51.100.7=Work VPN, bad=X, 1.2.3.4=, 5.6.7.8 = NAS"),
                         {"198.51.100.7": "Work VPN", "5.6.7.8": "NAS"})

    def test_fallback(self):
        self.assertEqual(ax.fallback_service("udp", "51820"), "WireGuard VPN")
        self.assertEqual(ax.fallback_service("udp", "443"), "Unresolved (QUIC)")
        self.assertEqual(ax.fallback_service("tcp", "8443"), "Unresolved (TCP)")
        self.assertTrue(ax.is_weak_service("Unresolved"))
        self.assertTrue(ax.is_weak_service("Akamai CDN"))
        self.assertFalse(ax.is_weak_service("TikTok"))

    def test_service_deltas(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(ax.DEFAULTS, service_state_file=os.path.join(d, "s.json"), service_dns_db=os.path.join(d, "missing.db"),
                       service_dns_log=os.path.join(d, "missing.log"))
            def run(up, down):
                c = ax.Collector(cfg)
                c.clients = {"AA:BB:CC:9F:89:DA": {"hostname": "Phone", "ip": "10.0.0.5", "mld_mac": ""}}
                c.ct_lines = [f"ipv4 2 tcp 6 50 ESTABLISHED src=10.0.0.5 dst=8.8.4.4 sport=1 dport=443 packets=1 bytes={up} "
                              f"src=8.8.4.4 dst=1.1.1.1 sport=443 dport=1 packets=1 bytes={down} [ASSURED] mark=0 use=1"]
                c.collect_service_traffic()
                return c.reg.render()
            out1 = run(100, 1000)   # first run only initialises
            self.assertIn('asus_router_service_flows 1', out1)
            self.assertNotIn("service_receive_bytes_total{", out1)
            out2 = run(150, 4000)   # delta: +50 up, +3000 down
            cfg["service_ip_labels"] = "8.8.4.4=Work VPN"
            out3 = run(160, 4100)   # a manual label also renames a running flow
            self.assertIn('service="Work VPN"} 100', out3)
            self.assertIn('asus_router_service_receive_bytes_total{mac="AA:BB:CC:9F:89:DA",name="Phone",service="Unresolved (TCP)"} 3000', out2)
            self.assertIn('asus_router_service_transmit_bytes_total{mac="AA:BB:CC:9F:89:DA",name="Phone",service="Unresolved (TCP)"} 50', out2)


class TestClientRegistry(unittest.TestCase):
    def test_saves_on_change_or_period_only(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(ax.DEFAULTS, client_registry_file=os.path.join(d, "reg.json"), nmap_new_devices="no")
            path = cfg["client_registry_file"]
            def run(clients):
                c = ax.Collector(cfg)
                c.clients = clients
                c.collect_client_registry()
                return c
            tv = {"AA:BB:CC:00:00:01": {"hostname": "TV", "ip": "10.0.0.5", "medium": "wired", "arp": 1, "fdb_age": 3}}
            run(dict(tv))                                  # first run always saves
            m0 = os.stat(path).st_mtime_ns
            os.utime(path, ns=(m0 - 10**9, m0 - 10**9))   # mark it, to see whether the next run writes
            m1 = os.stat(path).st_mtime_ns
            c = run(dict(tv))                              # same devices, only "last" moves: no write
            self.assertEqual(os.stat(path).st_mtime_ns, m1)
            self.assertIn("AA:BB:CC:00:00:01", c._reg_devs)
            both = dict(tv, **{"AA:BB:CC:00:00:02": {"hostname": "Phone", "ip": "10.0.0.6", "medium": "wifi", "wifi": True, "arp": 1}})
            run(both)                                      # a new device: written at once
            with open(path) as fh:
                self.assertIn("AA:BB:CC:00:00:02", json.load(fh)["devices"])
            with open(path) as fh:
                reg = json.load(fh)
            reg["saved"] -= 601                            # period elapsed: written even with no change
            with open(path, "w") as fh:
                json.dump(reg, fh)
            os.utime(path, ns=(m1, m1))
            run(both)
            self.assertNotEqual(os.stat(path).st_mtime_ns, m1)

    def test_new_and_unnamed(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(ax.DEFAULTS, client_registry_file=os.path.join(d, "sub", "reg.json"))
            def run(clients):
                c = ax.Collector(cfg)
                c.clients = clients
                c.collect_client_registry()
                return c.reg.render()
            known = {"AA:BB:CC:00:00:01": {"hostname": "TV", "ip": "10.0.0.5", "medium": "wired", "arp": 1, "fdb_age": 3}}
            out1 = run(dict(known))   # baseline: nothing is new
            self.assertIn("asus_router_clients_new_24h 0", out1)
            with open(cfg["client_registry_file"]) as fh:
                reg = json.load(fh)
            reg["baseline"] -= 10      # the registry existed before the next device appears
            reg["devices"]["AA:BB:CC:00:00:01"]["first"] -= 10
            with open(cfg["client_registry_file"], "w") as fh:
                json.dump(reg, fh)
            both = dict(known)
            both["1E:5A:CD:90:28:B5"] = {"hostname": "", "ip": "10.0.0.40", "medium": "wifi", "wifi": True, "arp": 1, "fdb_age": None}
            both["AA:BB:CC:00:00:09"] = {"hostname": "Old", "ip": "", "medium": "wifi", "arp": 0, "fdb_age": None}  # registered only
            out2 = run(both)
            self.assertIn("asus_router_clients_new_24h 1", out2)
            self.assertIn("asus_router_clients_unnamed_24h 1", out2)
            self.assertIn('asus_router_client_attention{ip="10.0.0.40",mac="1E:5A:CD:90:28:B5",medium="wifi",'
                          'name="1E:5A:CD:90:28:B5",private_mac="yes",reasons="new, unnamed"} 1', out2)
            self.assertNotIn("AA:BB:CC:00:00:09", out2)
            self.assertNotIn('name="TV",private_mac', out2)
            self.assertIn('asus_router_client_current_name{mac="1E:5A:CD:90:28:B5",name="1E:5A:CD:90:28:B5"}', out2)
            self.assertIn('asus_router_client_current_name{mac="AA:BB:CC:00:00:01",name="TV"}', out2)

    def test_new_device_nmap(self):
        import stat
        import time as _t
        xml = ('<?xml version="1.0"?><nmaprun><host><status state="up"/>'
               '<address addr="10.0.0.40" addrtype="ipv4"/><address addr="58:02:05:77:86:37" addrtype="mac" vendor="AzureWave"/>'
               '<ports><port protocol="tcp" portid="8008"><state state="open"/><service name="http" product="Google Chromecast httpd"/></port>'
               '<port protocol="tcp" portid="22"><state state="closed"/></port></ports>'
               '<os><osmatch name="Android 9 - 11 (Linux 4.4 - 4.14)" accuracy="96"><osclass type="phone" vendor="Google" osfamily="Android"/></osmatch></os>'
               '</host></nmaprun>')
        self.assertIsNone(ax.parse_nmap_xml(xml[:-10]))
        r = ax.parse_nmap_xml(xml)
        self.assertEqual((r["os"], r["os_accuracy"], r["os_family"], r["ports"], r["mac_vendor"]),
                         ("Android 9 - 11 (Linux 4.4 - 4.14)", 96, "Google Android", "8008/Google Chromecast httpd", "AzureWave"))
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "nmap")       # writes the XML to the -oX path, like nmap
            with open(fake, "w") as fh:
                fh.write("#!/bin/sh\nwhile [ \"$1\" != -oX ]; do shift; done\ncat > \"$2\" <<'X'\n" + xml + "\nX\n")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
            cfg = dict(ax.DEFAULTS, client_registry_file=os.path.join(d, "reg.json"), nmap_binary=fake,
                       nmap_dir=os.path.join(d, "nm"))
            now = int(_t.time())
            with open(cfg["client_registry_file"], "w") as fh:
                json.dump({"v": 1, "baseline": now - 1000, "devices": {}}, fh)
            cl = {"58:02:05:77:86:37": {"hostname": "TV-Living", "ip": "10.0.0.40", "medium": "wifi", "wifi": True,
                                        "arp": 1, "fdb_age": None, "ifname": "wl1.1", "band": "5GHz", "bridge": "br0"}}
            def run():
                c = ax.Collector(cfg)
                c.clients = cl
                c.nv = {"wl1.1_ssid": "HomeWiFi"}
                c.nm_dev = {"58:02:05:77:86:37": {"os_type": 1, "vendor": "AzureWave"}}
                c.collect_client_registry()
                return c.reg.render()
            out = run()                      # scan starts; details wait for it
            self.assertNotIn("asus_router_client_new_info{", out)
            xml_out = os.path.join(cfg["nmap_dir"], "580205778637.xml")
            for _ in range(50):              # the fake nmap runs in the background, like the real one
                if os.path.exists(xml_out):
                    with open(xml_out) as fh:
                        if "</nmaprun>" in fh.read():
                            break
                _t.sleep(0.1)
            out = run()
            self.assertIn('asus_router_client_new_info{connection="Wi-Fi HomeWiFi (5GHz)",device_type="phone",dhcp_class="",'
                          'ip="10.0.0.40",mac="58:02:05:77:86:37",name="TV-Living",network="br0",open_ports="8008/Google Chromecast httpd",'
                          'os="Android 9 - 11 (Linux 4.4 - 4.14)",os_source="nmap 96%",scan="done",vendor="AzureWave"} 1', out)
            with open(cfg["client_registry_file"]) as fh:
                reg = json.load(fh)
            self.assertEqual(reg["devices"]["58:02:05:77:86:37"]["new_info"]["os"], "Android 9 - 11 (Linux 4.4 - 4.14)")
            self.assertEqual(os.listdir(cfg["nmap_dir"]), [])     # XML removed once parsed
            out = run()                      # frozen: same labels, no second scan
            self.assertIn('scan="done"', out)

    def test_mac_rotation(self):
        now = int(time.time())
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(ax.DEFAULTS, client_registry_file=os.path.join(d, "reg.json"), nmap_new_devices="no")
            devs = {}
            for i in range(5):        # the laptop already used 5 random addresses
                devs[f"1A:00:00:00:00:0{i}"] = {"first": now - 5000 + i * 100, "last": now - 4000 + i * 100, "name": "ThinkPad"}
            devs["5A:00:00:00:00:01"] = {"first": now - 5000, "last": now - 4000, "name": "iPhone"}   # 2 phones, same name
            devs["A8:00:00:00:00:01"] = {"first": now - 5000, "last": now - 4000, "name": "Camera"}   # global MACs
            devs["A8:00:00:00:00:02"] = {"first": now - 4000, "last": now - 3000, "name": "Camera"}
            devs["2E:00:00:00:00:01"] = {"first": now - 9 * 86400, "last": now - 8 * 86400, "name": "ThinkPad"}  # original
            devs["3E:00:00:00:00:01"] = {"first": now - 8 * 86400, "last": now - 8 * 86400, "name": "ThinkPad"}
            with open(cfg["client_registry_file"], "w") as fh:
                json.dump({"v": 1, "baseline": now - 10 * 86400, "devices": devs}, fh)
            c = ax.Collector(cfg)
            c.clients = {
                "26:3E:1E:5A:EA:B5": {"hostname": "ThinkPad", "ip": "10.0.0.10", "medium": "wifi", "wifi": True, "arp": 1, "fdb_age": None},
                "5A:00:00:00:00:02": {"hostname": "iPhone", "ip": "10.0.0.50", "medium": "wifi", "wifi": True, "arp": 1, "fdb_age": None},
                "A8:00:00:00:00:03": {"hostname": "Camera", "ip": "10.0.0.60", "medium": "wired", "arp": 1, "fdb_age": 3}}
            c.collect_client_registry()
            out = c.reg.render()
            self.assertIn("asus_router_clients_mac_rotations_24h 6", out)    # 5 earlier random addresses + today's
            self.assertIn("asus_router_clients_new_24h 5", out)             # 2 iPhones + 3 cameras
            self.assertNotIn('mac="26:3E:1E:5A:EA:B5",medium', out)        # no attention entry for the laptop
            self.assertIn('mac="5A:00:00:00:00:02",medium="wifi",name="iPhone"', out)   # a second iPhone is still new
            self.assertIn('mac="A8:00:00:00:00:03",medium="wired",name="Camera"', out)  # global MACs never rotate
            with open(cfg["client_registry_file"]) as fh:
                kept = json.load(fh)["devices"]
            self.assertNotIn("3E:00:00:00:00:01", kept)     # old random addresses pruned after 7 days
            self.assertIn("2E:00:00:00:00:01", kept)        # the first address is kept like any device
            c2 = ax.Collector(dict(cfg, mac_rotation_names="iphone"))
            self.assertIn("5A:00:00:00:00:02", c2._rotated_macs(kept))

    def test_mac_rotation_after_long_power_off(self):
        """2026-12-30: the router was off 12 days, every rotated ThinkPad address was pruned (7 days) and each new
        one fired a false "new device" alert. A name learned as rotating keeps being recognised."""
        now = int(time.time())
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(ax.DEFAULTS, client_registry_file=os.path.join(d, "reg.json"), nmap_new_devices="no")
            devs = {f"1A:00:00:00:00:0{i}": {"first": now - 20 * 86400 + i, "last": now - 12 * 86400, "name": "ThinkPad"}
                    for i in range(6)}
            with open(cfg["client_registry_file"], "w") as fh:
                json.dump({"v": 1, "baseline": now - 30 * 86400, "devices": devs}, fh)
            laptop = {"hostname": "ThinkPad", "ip": "10.0.0.10", "medium": "wifi", "wifi": True, "arp": 1, "fdb_age": None}
            c = ax.Collector(cfg)
            c.clients = {}
            c.collect_client_registry()                 # first run after the power-off: prunes, learns the name
            with open(cfg["client_registry_file"]) as fh:
                reg = json.load(fh)
            self.assertEqual(list(reg["devices"]), ["1A:00:00:00:00:00"])   # only the original address is left
            self.assertIn("thinkpad", reg["rotating"])
            c = ax.Collector(cfg)
            c.clients = {"26:3E:1E:5A:EA:B5": dict(laptop)}
            c.collect_client_registry()
            out = c.reg.render()
            self.assertIn("asus_router_clients_new_24h 0", out)
            self.assertIn("asus_router_clients_mac_rotations_24h 1", out)
            self.assertNotIn('mac="26:3E:1E:5A:EA:B5",medium', out)
            # Without the learned name (registry written by the previous version) the same address is "new".
            with open(cfg["client_registry_file"]) as fh:
                reg = json.load(fh)
            del reg["rotating"]
            reg["devices"] = {"1A:00:00:00:00:00": reg["devices"]["1A:00:00:00:00:00"]}
            with open(cfg["client_registry_file"], "w") as fh:
                json.dump(reg, fh)
            c = ax.Collector(cfg)
            c.clients = {"36:3E:1E:9B:FE:EC": dict(laptop, ip="10.0.0.11")}
            c.collect_client_registry()
            self.assertIn("asus_router_clients_new_24h 1", c.reg.render())

    def test_sockstat(self):
        text = ("sockets: used 317\nTCP: inuse 45 orphan 0 tw 1621 alloc 54 mem 4\nUDP: inuse 38 mem 19\n"
                "FRAG: inuse 0 memory 18446744073709545216\n")
        r = ax.parse_sockstat(text)
        self.assertEqual((r[("sockets", "used")], r[("TCP", "tw")], r[("UDP", "inuse")]), (317, 1621, 38))
        self.assertNotIn(("FRAG", "memory"), r)
        self.assertEqual(r[("FRAG", "inuse")], 0)

    def test_device_kind(self):
        self.assertEqual(ax.device_kind("TV-Living", {"type": 9, "os_type": 1}), ("tv", "name"))
        self.assertEqual(ax.device_kind("Android-Phone", {"type": 9, "os_type": 1}), ("phone", "name"))
        self.assertEqual(ax.device_kind("Work-Laptop", {"type": 30, "os_type": 2, "vendorclass": "MSFT 5.0"}), ("laptop", "name"))
        self.assertEqual(ax.device_kind("WORKBOX", {"vendorclass": "MSFT 5.0"}), ("laptop", "dhcp vendor class"))
        self.assertEqual(ax.device_kind("Kids", {"type": 21, "os_type": 5}), ("tablet", "networkmap type"))
        self.assertEqual(ax.device_kind("", {"os_type": 5}), ("phone", "networkmap os"))
        self.assertEqual(ax.device_kind("box", {"vendor": "Intel Corporate"}), ("laptop", "mac vendor"))
        self.assertEqual(ax.device_kind("", {}), ("generic", "none"))
        self.assertEqual(ax.device_kind("Work-Laptop", {}), ("laptop", "name"))
        self.assertEqual(ax.device_kind("Watch", {"os_type": 5}), ("watch", "name"))
        self.assertEqual(ax.device_kind("Printer", {}), ("printer", "name"))
        self.assertEqual(ax.device_kind("VMware", {}), ("server", "name"))
        self.assertEqual(ax.device_kind("XBOX", {}), ("console", "name"))
        self.assertEqual(ax.device_kind("iPad-Kids-Family", {}), ("tablet", "name"))

    def test_placeholder_names(self):
        self.assertTrue(ax.is_placeholder_name("android-dhcp-16"))
        self.assertTrue(ax.is_placeholder_name("MSFT 5.0"))
        self.assertTrue(ax.is_placeholder_name("Apple", {"vendor": "Apple"}))
        self.assertFalse(ax.is_placeholder_name("Kids-iPad", {"vendor": "Apple, Inc."}))
        self.assertFalse(ax.is_placeholder_name("XBOX", {"vendor": ""}))
        self.assertTrue(ax.is_placeholder_name("Hon Hai", {"vendor": "Hon Hai Precision Ind. Co.,Ltd.", "name_src": ""}))
        self.assertFalse(ax.is_placeholder_name("Apple", {"vendor": "Apple, Inc.", "name_src": "dnsmasq.leases"}))

    def test_private_mac(self):
        self.assertTrue(ax.is_private_mac("1E:5A:CD:90:28:B5"))
        self.assertTrue(ax.is_private_mac("36:68:ED:8C:27:87"))
        self.assertFalse(ax.is_private_mac("58:02:05:77:86:37"))


class TestAtomicWrite(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.prom")
            ax.write_atomic(p, "a 1\n")
            ax.write_atomic(p, "a 2\n")
            with open(p) as fh:
                self.assertEqual(fh.read(), "a 2\n")
            self.assertEqual(os.listdir(d), ["x.prom"])


class TestClientMonth(unittest.TestCase):
    def test_accumulate_once_and_rollover(self):
        import time as _t
        with tempfile.TemporaryDirectory() as d:
            c = ax.Collector(dict(ax.DEFAULTS, client_month_file=os.path.join(d, "m.json")))
            dec = int(_t.mktime((2026, 12, 3, 12, 0, 0, 0, 0, -1)))
            nov = int(_t.mktime((2026, 11, 30, 23, 50, 0, 0, 0, -1)))
            rows = [("aa:bb:cc:9f:89:da", "x", 10, 100, nov),          # previous month: not counted in December
                    ("aa:bb:cc:9f:89:da", "x", 1, 2, dec - 1200),
                    ("aa:bb:cc:9f:89:da", "y", 3, 4, dec - 600),
                    ("aa:bb:cc:37:06:b1", "x", 5, 6, dec)]               # newest bucket: may be incomplete, waits
            c._client_month(rows, dec + 60, {})
            c._client_month(rows, dec + 120, {})                       # same rows again: no double count
            st = json.load(open(os.path.join(d, "m.json")))
            self.assertEqual(st["clients"], {"AA:BB:CC:9F:89:DA": [4, 6]})
            rows.append(("aa:bb:cc:37:06:b1", "x", 7, 8, dec + 600))   # newer bucket arrives: dec row is now complete
            c._client_month(rows, dec + 700, {})
            st = json.load(open(os.path.join(d, "m.json")))
            self.assertEqual(st["clients"]["AA:BB:CC:37:06:B1"], [5, 6])
            jan = int(_t.mktime((2027, 1, 1, 0, 30, 0, 0, 0, -1)))
            # Dec 31 23:50 (not yet added when January starts) must close December; Jan 1 00:20 goes to January.
            more = [("aa:bb:cc:37:06:b1", "x", 100, 100, jan - 2400), ("aa:bb:cc:37:06:b1", "x", 1, 1, jan - 600),
                    ("aa:bb:cc:37:06:b1", "x", 9, 9, jan)]
            c._client_month(rows + more, jan + 60, {})
            st = json.load(open(os.path.join(d, "m.json")))
            self.assertEqual(st["month"], "2027-01")
            self.assertEqual(st["previous"]["month"], "2026-12")
            self.assertEqual(st["previous"]["clients"]["AA:BB:CC:37:06:B1"], [5 + 7 + 100, 6 + 8 + 100])
            self.assertEqual(st["clients"], {"AA:BB:CC:37:06:B1": [1, 1]})


class TestSyslogUpnpProcesses(unittest.TestCase):
    def test_syslog_event_parsing(self):
        ev = ax.syslog_event
        self.assertEqual(ev("hostapd", "wl2.1: STA e0:e2:58:b6:a4:f0 IEEE 802.11: associated (aid 1)"),
                         ("wifi", "E0:E2:58:B6:A4:F0", "wl2.1", "connect"))
        self.assertEqual(ev("hostapd", "wl1.1: STA e0:e2:58:b6:a4:f0 IEEE 802.11: disassociated"),
                         ("wifi", "E0:E2:58:B6:A4:F0", "wl1.1", "disconnect"))
        self.assertEqual(ev("hostapd", "wl1.1: STA aa:bb:cc:0b:b1:42 IEEE 802.11: deauthenticated due to inactivity "
                            "(timer DEAUTH/REMOVE)")[3], "inactivity")
        self.assertEqual(ev("dropbear", "Pubkey auth succeeded for 'u' with ssh-ed25519 key SHA256:x from 10.0.0.10:60228"),
                         ("login", "ssh", "ok", "pubkey", "10.0.0.10", 1))
        self.assertEqual(ev("dropbear", "Exit before auth from <10.0.0.9:5000>: (user 'root', 3 fails): Exited normally"),
                         ("login", "ssh", "failed", "any", "10.0.0.9", 3))
        self.assertIsNone(ev("dropbear", "Exit before auth from <10.0.0.9:5000>: (user 'root', 0 fails): Exited normally"))
        self.assertIsNone(ev("kernel", "WLC_SCB_DEAUTHORIZE error (-30)"))
        self.assertEqual(ev("HTTPD", "[LOGIN][https][Web] failed (10.0.0.182)"), ("login", "webui", "failed", "web", "10.0.0.182", 1))
        self.assertEqual(ev("HTTPD", "[LOGIN][https][APP] successful (10.0.0.23)"), ("login", "webui", "ok", "app", "10.0.0.23", 1))

    def test_syslog_resume_and_rotation(self):
        import time as _t
        y = _t.localtime().tm_year
        stamp = lambda h, m, s: _t.strftime("%b %e %H:%M:%S", _t.localtime(_t.mktime((y, 1, 2, h, m, s, 0, 0, -1))))
        a1 = f"{stamp(10, 0, 0)} hostapd: wl1.1: STA aa:bb:cc:9f:89:da IEEE 802.11: associated (aid 1)"
        a2 = f"{stamp(10, 0, 5)} hostapd: wl1.1: STA aa:bb:cc:9f:89:da IEEE 802.11: disassociated"
        a3 = f"{stamp(10, 0, 5)} dropbear[1]: Bad password attempt for 'admin' from 10.0.0.66:4000"
        a4 = f"{stamp(10, 1, 0)} hostapd: wl1.1: STA aa:bb:cc:9f:89:da IEEE 802.11: associated (aid 1)"
        with tempfile.TemporaryDirectory() as d:
            old, cur = os.path.join(d, "log-1"), os.path.join(d, "log")
            cfg = dict(ax.DEFAULTS, syslog_files=f"{old},{cur}", syslog_state_file=os.path.join(d, "st.json"),
                       syslog_keep_days="100000")
            def run(old_lines, cur_lines):
                for f, ls in ((old, old_lines), (cur, cur_lines)):
                    with open(f, "w") as fh:
                        fh.write("\n".join(ls) + "\n")
                c = ax.Collector(cfg)
                c.radios = {"wl1": {"band": "5GHz"}}
                c.collect_syslog_events()
                return c.reg.render()
            out = run([], [a1, a2])
            self.assertIn('asus_router_wifi_events_total{band="5GHz",event="connect",ifname="wl1.1",mac="AA:BB:CC:9F:89:DA"} 1', out)
            out = run([], [a1, a2, a3])            # a3 has the same second as a2: counted once, a1/a2 not again
            self.assertIn('event="connect",ifname="wl1.1",mac="AA:BB:CC:9F:89:DA"} 1', out)
            self.assertIn('asus_router_logins_total{method="password",result="failed",service="ssh",source="10.0.0.66"} 1', out)
            out = run([a1, a2, a3], [a4])          # rotation: old lines moved to log-1, one new line
            self.assertIn('event="connect",ifname="wl1.1",mac="AA:BB:CC:9F:89:DA"} 2', out)
            self.assertIn('event="disconnect",ifname="wl1.1",mac="AA:BB:CC:9F:89:DA"} 1', out)

    def test_syslog_duplicate_disassociation_counted_once(self):
        # hostapd logs most disassociations twice in the same second (2026-12-17): count the event once, also when
        # the second copy is read by the next run; a later disconnect of the same station still counts.
        import time as _t
        y = _t.localtime().tm_year
        stamp = lambda h, m, s: _t.strftime("%b %e %H:%M:%S", _t.localtime(_t.mktime((y, 1, 4, h, m, s, 0, 0, -1))))
        dis = lambda s: f"{stamp(8, 42, s)} hostapd: wl1.1: STA 58:02:05:77:86:37 IEEE 802.11: disassociated"
        assoc = lambda s: f"{stamp(8, 42, s)} hostapd: wl1.1: STA 58:02:05:77:86:37 IEEE 802.11: associated (aid 1)"
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "log")
            cfg = dict(ax.DEFAULTS, syslog_files=log, syslog_state_file=os.path.join(d, "st.json"), syslog_keep_days="100000")
            def run(lines):
                with open(log, "a") as fh:
                    fh.write("\n".join(lines) + "\n")
                c = ax.Collector(cfg)
                c.radios = {"wl1": {"band": "5GHz"}}
                c.collect_syslog_events()
                return c.reg.render()
            key = 'asus_router_wifi_events_total{band="5GHz",event="disconnect",ifname="wl1.1",mac="58:02:05:77:86:37"}'
            out = run([dis(12), dis(12), assoc(20)])
            self.assertIn(key + " 1", out)                 # pair in one read
            out = run([dis(28)])
            self.assertIn(key + " 2", out)                 # a new disconnect
            out = run([dis(28)])
            self.assertIn(key + " 2", out)                 # its duplicate arrives in the next run: not counted
            self.assertIn('event="connect",ifname="wl1.1",mac="58:02:05:77:86:37"} 1', out)

    def test_wan_outage_clean_reboot(self):
        # 'service reboot' logs 'link down' before the restart (seen 2026-12-03): counted as a reboot, not a WAN fault.
        import time as _t
        y = _t.localtime().tm_year
        stamp = lambda h, m, s: _t.strftime("%b %e %H:%M:%S", _t.localtime(_t.mktime((y, 1, 3, h, m, s, 0, 0, -1))))
        lines = [f"{stamp(22, 43, 34)} rc_service: service 24426:notify_rc reboot",
                 f"{stamp(22, 43, 37)} WAN(0)_Connection: WAN(0) link down.",
                 f"{stamp(22, 43, 45)} syslogd started: BusyBox v1.25.1",
                 f"{stamp(22, 43, 45)} kernel: Booting Linux on physical CPU 0x0",
                 f"{stamp(22, 43, 56)} WAN(0)_Connection: WAN(0) link down.",
                 f"{stamp(22, 44, 26)} WAN(0)_Connection: WAN was restored."]
        with tempfile.TemporaryDirectory() as d:
            log, stf = os.path.join(d, "log"), os.path.join(d, "st.json")
            with open(log, "w") as fh:
                fh.write("\n".join(lines) + "\n")
            c = ax.Collector(dict(ax.DEFAULTS, syslog_files=log, syslog_state_file=stf, syslog_keep_days="100000"))
            c.radios = {}
            c.collect_syslog_events()
            out = c.reg.render()
        self.assertIn('asus_router_wan_outages_total{reason="reboot"} 1', out)
        self.assertIn('asus_router_wan_outages_total{reason="link down"} 0', out)
        self.assertIn('asus_router_wan_downtime_seconds_total{reason="reboot"} 49', out)    # 22:43:37 -> 22:44:26

    def test_wan_outage_closed_when_restore_line_is_lost(self):
        # 2026-12-12: unclean reboot, clock restored 50 min behind, "WAN was restored" logged with an older time and
        # skipped: the outage stayed open 11 h. NVRAM connected for 5 minutes closes it at the first run that saw it.
        import time as _t
        now = int(_t.time())
        stamp = lambda t: _t.strftime("%b %e %H:%M:%S", _t.localtime(t))
        lines = [f"{stamp(now - 120)} dropbear[1]: Child connection from 10.0.0.10:1",
                 f"{stamp(now - 60)} syslogd started: BusyBox v1.25.1",
                 f"{stamp(now - 60)} kernel: Booting Linux on physical CPU 0x0"]
        with tempfile.TemporaryDirectory() as d:
            log, stf = os.path.join(d, "log"), os.path.join(d, "st.json")
            with open(log, "w") as fh:
                fh.write("\n".join(lines) + "\n")
            cfg = dict(ax.DEFAULTS, syslog_files=log, syslog_state_file=stf, syslog_keep_days="100000")
            def run(state, at):
                c = ax.Collector(cfg)
                c.radios, c.nv = {}, {"wan0_state_t": state}
                orig = ax.time.time
                ax.time.time = lambda: at
                try:
                    c.collect_syslog_events()
                finally:
                    ax.time.time = orig
                return c.reg.render()
            out = run("2", now)                    # outage open (reboot), WAN connected: first sighting
            self.assertIn("asus_router_wan_outage_open 1", out)
            out = run("2", now + 200)              # still within the 5 minutes wanduck has to log it
            self.assertIn("asus_router_wan_outage_open 1", out)
            out = run("2", now + 400)              # closed at the first run that saw the WAN connected
            self.assertIn("asus_router_wan_outage_open 0", out)
            self.assertIn('asus_router_wan_outages_total{reason="reboot"} 1', out)
            self.assertIn('asus_router_wan_downtime_seconds_total{reason="reboot"} 120', out)   # now-120 -> now
        with tempfile.TemporaryDirectory() as d:   # WAN really down (NVRAM not connected): the outage stays open
            log, stf = os.path.join(d, "log"), os.path.join(d, "st.json")
            with open(log, "w") as fh:
                fh.write(f"{stamp(now - 60)} WAN(0)_Connection: WAN(0) link down.\n")
            c = ax.Collector(dict(ax.DEFAULTS, syslog_files=log, syslog_state_file=stf, syslog_keep_days="100000"))
            c.radios, c.nv = {}, {"wan0_state_t": "4"}
            c.collect_syslog_events()
            self.assertIn("asus_router_wan_outage_open 1", c.reg.render())

    def test_wan_outages_from_syslog(self):
        import json as _j
        import time as _t
        y = _t.localtime().tm_year
        stamp = lambda h, m, s: _t.strftime("%b %e %H:%M:%S", _t.localtime(_t.mktime((y, 1, 2, h, m, s, 0, 0, -1))))
        self.assertEqual(ax.syslog_event("WAN(0)_Connection", "WAN was restored."), ("wan", "restored"))
        self.assertEqual(ax.syslog_event("kernel", "Booting Linux on physical CPU 0x0"), ("wan", "boot"))
        flap = [f"{stamp(0, 30, 16)} WAN(0)_Connection: WAN(0) link down.",
                f"{stamp(0, 30, 19)} WAN(0)_Connection: WAN(0) link up.",
                f"{stamp(0, 30, 29)} WAN(0)_Connection: WAN(0) link down.",
                f"{stamp(0, 30, 55)} WAN(0)_Connection: WAN was restored."]
        boot = [f"{stamp(9, 0, 0)} dropbear[1]: Child connection from 10.0.0.10:1",
                f"{stamp(9, 0, 45)} syslogd exiting",
                f"{stamp(9, 0, 40)} syslogd started: BusyBox v1.25.1",
                f"{stamp(9, 0, 40)} kernel: Booting Linux on physical CPU 0x0",
                f"{stamp(9, 0, 51)} WAN(0)_Connection: WAN(0) link down.",
                f"{stamp(9, 1, 22)} WAN(0)_Connection: WAN was restored."]
        with tempfile.TemporaryDirectory() as d:
            log, stf = os.path.join(d, "log"), os.path.join(d, "st.json")
            cfg = dict(ax.DEFAULTS, syslog_files=log, syslog_state_file=stf, syslog_keep_days="100000")
            def run(lines):
                with open(log, "w") as fh:
                    fh.write("\n".join(lines) + "\n")
                c = ax.Collector(cfg)
                c.radios = {}
                c.collect_syslog_events()
                return c.reg.render()
            out = run(flap)
            self.assertIn('asus_router_wan_outages_total{reason="link down"} 1', out)      # one outage, 39 s
            self.assertIn('asus_router_wan_downtime_seconds_total{reason="link down"} 39', out)
            out = run(flap + boot)                 # reboot: from "syslogd exiting" (09:00:45) until restored (09:01:22)
            self.assertIn('asus_router_wan_outages_total{reason="reboot"} 1', out)
            self.assertIn('asus_router_wan_downtime_seconds_total{reason="reboot"} 37', out)
            self.assertIn("asus_router_boots_total 1", out)
            self.assertIn("asus_router_wan_outage_open 0", out)
            out = run(flap + boot)                 # nothing new: nothing counted twice
            self.assertIn('asus_router_wan_outages_total{reason="link down"} 1', out)
            # A state written before WAN tracking existed: outages are read once from the whole syslog.
            with open(stf) as fh:
                st = _j.load(fh)
            del st["wan"]
            with open(stf, "w") as fh:
                _j.dump(st, fh)
            out = run(flap + boot)
            self.assertIn('asus_router_wan_outages_total{reason="link down"} 1', out)
            self.assertIn('asus_router_wan_outages_total{reason="reboot"} 1', out)
            self.assertEqual(out.count("asus_router_wan_outage_seconds{"), 2)
            starts = re.findall(r'asus_router_wan_outage_start_timestamp_seconds\{end="[^"]+",reason="([^"]+)",start="([^"]+)"\} (\d+)', out)
            self.assertEqual(len(starts), 2)
            for reason, start, value in starts:      # value = the start label as Unix time (local time)
                self.assertEqual(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(value))), start)

    def test_process_memory_rss_and_pss(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            # A shell script with its own name (the kernel names the process after the script file), so other
            # processes on the machine do not count. It waits on stdin until killed.
            exe = os.path.join(d, "axtestslp")
            with open(exe, "w") as fh:
                fh.write("#!/bin/sh\nread x\n")
            os.chmod(exe, 0o755)
            procs = [subprocess.Popen([exe], stdin=subprocess.PIPE) for _ in range(2)]
            time.sleep(0.3)
            try:
                c = ax.Collector(dict(ax.DEFAULTS, processes_watch="axtestslp"))
                c.collect_processes()
                out = c.reg.render()
            finally:
                for p in procs:
                    p.kill()
                    p.wait()
                    p.stdin.close()
        rss = int(re.search(r'asus_router_process_resident_bytes\{process="axtestslp"\} (\d+)', out).group(1))
        pss = int(re.search(r'asus_router_process_pss_bytes\{process="axtestslp"\} (\d+)', out).group(1))
        self.assertIn('asus_router_process_count{process="axtestslp"} 2', out)
        self.assertGreater(pss, 0)
        self.assertLess(pss, rss)          # the two copies share their program pages: PSS splits them, RSS counts twice

    def test_upnp_and_process_names(self):
        maps = ax.parse_upnp_leases("TCP:51413:10.0.0.5:51413:1795000000:Transmission at 10.0.0.5:51413\nbad line\n")
        self.assertEqual(maps, [{"protocol": "TCP", "external_port": "51413", "ip": "10.0.0.5", "internal_port": "51413",
                                 "description": "Transmission at 10.0.0.5:51413"}])
        self.assertEqual(ax.process_name("python3", ["/opt/bin/python3", "/opt/bin/asus_exporter.py"]), "asus_exporter.py")
        self.assertEqual(ax.process_name("python3", ["/opt/bin/python3", "-m", "asus_exporter"]), "asus_exporter.py")
        self.assertEqual(ax.process_name("ld-musl-aarch6", ["/opt/lib/x/ld-musl-aarch64.so.1", "--library-path", "/opt/lib/x",
                                                            "/opt/bin/pihole-exporter-nbx3", "-port", "9618"]), "pihole-exporter-nbx3")
        self.assertEqual(ax.process_name("grafana", ["/opt/bin/grafana", "server"]), "grafana")


class TestNameMapsRegistry(unittest.TestCase):
    def test_offline_devices_keep_registry_name(self):
        with tempfile.TemporaryDirectory() as d:
            reg = os.path.join(d, "reg.json")
            with open(reg, "w") as fh:
                json.dump({"v": 1, "baseline": 1, "devices": {
                    "C4:16:8F:08:F5:3B": {"name": "iPhone-Sam", "ip": "10.0.0.21", "last": 100, "mld": "C6:16:8F:B5:89:40"},
                    "D8:0F:99:EF:84:10": {"name": "TV-Room", "ip": "192.168.52.102", "last": 200},
                    "AA:AA:AA:F3:1A:0D": {"name": "Old-Phone", "ip": "10.0.0.50", "last": 50},
                    "AA:AA:AA:A7:5E:02": {"name": "New-Phone", "ip": "10.0.0.50", "last": 300},
                    "AA:AA:AA:E8:DF:7F": {"name": "Gone", "ip": "10.0.0.11", "last": 400},
                    "AA:AA:AA:8F:27:D3": {"name": "", "ip": "10.0.0.60", "last": 10}}}, fh)
            c = ax.Collector(dict(ax.DEFAULTS, client_registry_file=reg))
            c.clients = {"58:02:05:77:86:37": {"hostname": "Work-Laptop", "ip": "10.0.0.11"}}
            by_ip, by_mac = c._name_maps()
        self.assertEqual(by_mac["C4:16:8F:08:F5:3B"], ("C4:16:8F:08:F5:3B", "iPhone-Sam"))
        self.assertEqual(by_mac["C6:16:8F:B5:89:40"][1], "iPhone-Sam")          # MLO address of the same device
        self.assertEqual(by_ip["192.168.52.102"][1], "TV-Room")                  # guest network device, offline
        self.assertEqual(by_ip["10.0.0.50"][1], "New-Phone")                       # reused IP: newest holder
        self.assertEqual(by_ip["10.0.0.11"][1], "Work-Laptop")                       # connected client always wins
        self.assertNotIn("10.0.0.60", by_ip)                                       # registry entry without a name

    def test_missing_registry(self):
        c = ax.Collector(dict(ax.DEFAULTS, client_registry_file="/nonexistent/reg.json"))
        c.clients = {}
        self.assertEqual(c._name_maps(), ({}, {}))


class TestAiProtection(unittest.TestCase):
    def test_features_engine_and_signatures(self):
        with tempfile.TemporaryDirectory() as d:
            for f in ("ark.xdb", "mal.xdb"):
                open(os.path.join(d, f), "w").close()
            os.utime(os.path.join(d, "mal.xdb"), (1797127029, 1797127029))
            os.utime(os.path.join(d, "ark.xdb"), (1797127000, 1797127000))
            c = ax.Collector(dict(ax.DEFAULTS, aiprotection_sig_dir=d))
            c._nvram_get = lambda keys: {"ark_mals_enable": "1", "ark_ids_enable": "1", "ark_adblock_enable": "0",
                                         "ark_tracker_enable": "", "ark_sig_ver": "GS_42512010L_10M"}
            c._process_running = lambda name: name == "ark_service"
            c.collect_aiprotection()
            out = c.reg.render()
        self.assertIn('asus_router_aiprotection_feature_enabled{feature="malicious_sites"} 1', out)
        self.assertIn('asus_router_aiprotection_feature_enabled{feature="ips"} 1', out)
        self.assertIn('asus_router_aiprotection_feature_enabled{feature="ad_blocking"} 0', out)
        self.assertIn('asus_router_aiprotection_feature_enabled{feature="tracker_blocking"} 0', out)
        self.assertIn("asus_router_aiprotection_engine_running 1", out)
        self.assertIn('asus_router_aiprotection_signature_info{version="GS_42512010L_10M"} 1', out)
        self.assertIn("asus_router_aiprotection_signature_load_timestamp_seconds 1797127029", out)

    def test_not_downloaded(self):
        c = ax.Collector(dict(ax.DEFAULTS, aiprotection_sig_dir="/nonexistent"))
        c._nvram_get = lambda keys: {}
        c._process_running = lambda name: False
        c.collect_aiprotection()
        out = c.reg.render()
        self.assertIn('asus_router_aiprotection_signature_info{version="none"} 1', out)
        self.assertIn("asus_router_aiprotection_engine_running 0", out)
        self.assertNotIn("signature_load_timestamp", out)


class TestRamOutput(unittest.TestCase):
    def test_link_into(self):
        with tempfile.TemporaryDirectory() as d:
            ram, out = os.path.join(d, "ram.prom"), os.path.join(d, "asus_router.prom")
            ax.write_atomic(out, "old\n")                 # a regular file from before
            ax.write_atomic(ram, "new\n")
            ax.link_into(out, ram)
            self.assertTrue(os.path.islink(out))
            with open(out) as fh:
                self.assertEqual(fh.read(), "new\n")
            ax.link_into(out, ram)                         # idempotent
            self.assertEqual(os.readlink(out), ram)
            self.assertEqual(sorted(os.listdir(d)), ["asus_router.prom", "ram.prom"])


class TestProcStat(unittest.TestCase):
    def test_cpu_fields(self):
        line = "7112 (pihole-FTL) S 1 7112 7112 0 -1 4194624 9 0 0 0 1500 300 40 10 20 0 4 0 1 2 3"
        self.assertEqual(ax.proc_stat_cpu(line), 1850)
        self.assertEqual(ax.proc_stat_cpu("9 (a) b) c) S 1 1 1 0 -1 0 0 0 0 0 5 6 7 8 0"), 26)
        self.assertIsNone(ax.proc_stat_cpu("garbage"))


class TestDhcpLeases(unittest.TestCase):
    def test_relative_lease_times(self):
        with tempfile.TemporaryDirectory() as d:
            lf = os.path.join(d, "dnsmasq.leases")
            with open(lf, "w") as fh:
                fh.write("86400 8a:d4:8f:64:92:a7 10.0.0.246 * 01:8a\n1797220000 c4:16:8f:08:f5:3b 10.0.0.21 iPhone *\n")
            t = time.time() - 100
            os.utime(lf, (t, t))
            c = ax.Collector(dict(ax.DEFAULTS, leases_file=lf, dnsmasq_conf=os.path.join(d, "none")))
            c.nv = {"dhcp_start": "10.0.0.2", "dhcp_end": "10.0.0.254", "lan_ipaddr": "10.0.0.1", "lan_netmask": "255.255.255.0"}
            c.collect_dhcp_pool()
            out = c.reg.render()
            m = re.search(r'asus_router_dhcp_lease_remaining_seconds\{ip="10.0.0.246"[^}]*\} ([\d.]+)', out)
            self.assertIsNotNone(m)
            self.assertAlmostEqual(float(m.group(1)), 86300, delta=5)       # seconds left at write time minus age
            self.assertIn('asus_router_dhcp_lease_expiry_timestamp_seconds{ip="10.0.0.21",mac="C4:16:8F:08:F5:3B",network="main"} 1797220000', out)


class TestPiholeRate(unittest.TestCase):
    def test_queries_last_5_minutes_per_client(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "pihole-FTL.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE queries (client TEXT, timestamp REAL, status INTEGER, reply_time REAL)")
            now = time.time()
            rows = ([("10.0.0.11", now - 10, 1, None)] * 1300 + [("10.0.0.21", now - 100, 2, 0.04)] * 30 +
                    [("10.0.0.21", now - 100, 2, 0.02)] * 10 + [("10.0.0.21", now - 900, 3, None)] * 500)
            con.executemany("INSERT INTO queries VALUES (?, ?, ?, ?)", rows)
            con.commit()
            con.close()
            c = ax.Collector(dict(ax.DEFAULTS, pihole_db=db))
            c._name_maps = lambda: ({"10.0.0.11": ("58:02:05:77:86:37", "Work-Laptop")}, {})
            c.collect_pihole_rate()
            out = c.reg.render()
            self.assertIn('asus_router_pihole_client_queries_5m{client_ip="10.0.0.11",mac="58:02:05:77:86:37",name="Work-Laptop"} 1300', out)
            self.assertIn('asus_router_pihole_client_queries_5m{client_ip="10.0.0.21",mac="",name="10.0.0.21"} 40', out)   # older ones not counted
            self.assertIn('asus_router_pihole_queries_5m{answer="blocked"} 1300', out)
            self.assertIn('asus_router_pihole_queries_5m{answer="forwarded"} 40', out)
            self.assertIn('asus_router_pihole_queries_5m{answer="cache"} 0', out)
            self.assertIn('asus_router_pihole_forward_reply_seconds_5m 0.035', out)


class TestPiholeInsights(unittest.TestCase):
    def test_helpers(self):
        self.assertEqual(ax.pihole_adlist_name("https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/adblock/pro.plus.txt", None), "HaGeZi pro.plus")
        self.assertEqual(ax.pihole_adlist_name("https://x.org/hosts", " My list "), "My list")
        adl, dlt = {9: "HaGeZi pro", 0: "first"}, {226: 1, 37: 3}
        self.assertEqual(ax.pihole_list_label(-11, adl, dlt), "HaGeZi pro")     # -2 - adlist id
        self.assertEqual(ax.pihole_list_label(-2, adl, dlt), "first")
        self.assertEqual(ax.pihole_list_label(226, adl, dlt), "Your exact denylist")
        self.assertEqual(ax.pihole_list_label(37, adl, dlt), "Your regex denylist")
        self.assertEqual(ax.pihole_list_label(None, adl, dlt), "")
        self.assertIn("Work-Laptop sent more than 500 queries in 60 s", ax.pihole_message_text("RATE_LIMIT", "10.0.0.11", "500", "60", "31", "Work-Laptop"))
        self.assertIn("Router load 4.1 on 4 cores", ax.pihole_message_text("LOAD", "excessive load", "4.1", "4", None))
        self.assertEqual(ax.pihole_message_text("DNSMASQ_WARN", "insecure DS reply", None, None, None), "insecure DS reply")

    def test_collect(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db, gdb = os.path.join(d, "pihole-FTL.db"), os.path.join(d, "gravity.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE queries (timestamp REAL, status INTEGER, dnssec INTEGER, list_id INTEGER, "
                        "reply_time REAL, reply_type INTEGER, domain TEXT, client TEXT)")
            con.execute("CREATE TABLE message (id INTEGER PRIMARY KEY, timestamp INTEGER, type TEXT, message TEXT, "
                        "blob1 BLOB, blob2 BLOB, blob3 BLOB, blob4 BLOB, blob5 BLOB)")
            now = time.time()
            rows = ([(now - 60, 1, 2, -11, None, 4, "ads.net", "10.0.0.5")] * 6 +       # gravity, adlist 9
                    [(now - 60, 5, 2, 226, None, 4, "x.com", "10.0.0.5")] * 2 +         # exact denylist
                    [(now - 60, 2, 1, None, 0.005, 4, "a.com", "10.0.0.5")] * 3 +
                    [(now - 60, 2, 3, None, 0.4, 2, "slow.org", "10.0.0.9")] * 4 +
                    [(now - 90000, 2, 3, None, 0.9, 2, "old.org", "10.0.0.9")] * 9)
            con.executemany("INSERT INTO queries VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
            con.execute("INSERT INTO message VALUES (53, ?, 'RATE_LIMIT', '10.0.0.5', '500', '60', '31', NULL, NULL)", (int(now) - 100,))
            con.commit(); con.close()
            con = sqlite3.connect(gdb)
            con.execute("CREATE TABLE adlist (id INTEGER, address TEXT, comment TEXT, enabled INTEGER, number INTEGER, status INTEGER, date_updated INTEGER)")
            con.execute("CREATE TABLE domainlist (id INTEGER, type INTEGER)")
            con.execute("INSERT INTO adlist VALUES (9, 'https://h/hagezi/adblock/pro.txt', NULL, 1, 233709, 3, 1797000000)")
            con.execute("INSERT INTO domainlist VALUES (226, 1)")
            con.commit(); con.close()
            c = ax.Collector(dict(ax.DEFAULTS, pihole_db=db, pihole_gravity_db=gdb,
                                  pihole_insights_cache_file=os.path.join(d, "cache.json")))
            c._name_maps = lambda: ({"10.0.0.5": ("AA:BB:CC:91:CA:8B", "Laptop")}, {})
            c.collect_pihole_insights()
            out = c.reg.render()
        self.assertIn('asus_router_pihole_dnssec_queries_24h{result="insecure"} 8', out)
        self.assertIn('asus_router_pihole_dnssec_queries_24h{result="secure"} 3', out)
        self.assertIn('asus_router_pihole_dnssec_queries_24h{result="bogus"} 4', out)
        self.assertIn('asus_router_pihole_list_blocked_24h{list="HaGeZi pro"} 6', out)
        self.assertIn('asus_router_pihole_list_blocked_24h{list="Your exact denylist"} 2', out)
        self.assertIn('asus_router_pihole_upstream_reply_24h{le="under 10 ms"} 3', out)
        self.assertIn('asus_router_pihole_upstream_reply_24h{le="over 250 ms"} 4', out)
        self.assertIn('asus_router_pihole_slow_domain_reply_seconds_24h{domain="slow.org",queries="4"} 0.4', out)
        self.assertIn('asus_router_pihole_client_nxdomain_24h{client_ip="10.0.0.9",mac="",name="10.0.0.9"} 4', out)
        self.assertIn('asus_router_pihole_adlist_domains{enabled="yes",list="HaGeZi pro",status="unavailable, local copy used"} 233709', out)
        self.assertIn('text="Laptop sent more than 500 queries in 60 s', out)
        self.assertNotIn("old.org", out)


class TestPiholeClients(unittest.TestCase):
    def test_counts_and_top_domains_24h(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "pihole-FTL.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE queries (client TEXT, domain TEXT, status INTEGER, timestamp REAL)")
            con.execute("CREATE TABLE network_addresses (ip TEXT, name TEXT)")
            now = time.time()
            blocked = sorted(ax.PIHOLE_BLOCKED_STATUS)[0]
            rows = ([("10.0.0.5", "a.com", 2, now - 60)] * 7 + [("10.0.0.5", "a.com", blocked, now - 60)] * 3 +
                    [("10.0.0.5", "ads.net", blocked, now - 60)] * 4 + [("10.0.0.5", "b.com", 2, now - 60)] * 2 +
                    [("10.0.0.5", "old.com", 2, now - 90000)] * 50 + [("10.0.0.9", "c.com", 3, now - 60)])
            con.executemany("INSERT INTO queries VALUES (?, ?, ?, ?)", rows)
            con.execute("INSERT INTO network_addresses VALUES ('10.0.0.9', 'tv')")
            con.commit()
            con.close()
            c = ax.Collector(dict(ax.DEFAULTS, pihole_db=db, pihole_cache_file=os.path.join(d, "cache.json")))
            c._name_maps = lambda: ({"10.0.0.5": ("AA:BB:CC:91:CA:8B", "Laptop")}, {})
            c.collect_pihole_clients()
            out = c.reg.render()
        lb = 'client_ip="10.0.0.5",mac="AA:BB:CC:91:CA:8B",name="Laptop"'
        dl = lambda dom: f'client_ip="10.0.0.5",domain="{dom}",mac="AA:BB:CC:91:CA:8B",name="Laptop"'
        self.assertIn(f'asus_router_pihole_client_queries_24h{{{lb},status="allowed"}} 9', out)
        self.assertIn(f'asus_router_pihole_client_queries_24h{{{lb},status="blocked"}} 7', out)
        self.assertIn('asus_router_pihole_client_queries_24h{client_ip="10.0.0.9",mac="",name="tv",status="allowed"} 1', out)
        self.assertIn(f'asus_router_pihole_client_domain_queries_24h{{{dl("a.com")}}} 10', out)
        self.assertIn(f'asus_router_pihole_client_domain_queries_24h{{{dl("ads.net")}}} 4', out)
        self.assertIn(f'asus_router_pihole_client_blocked_domain_queries_24h{{{dl("a.com")}}} 3', out)
        self.assertIn(f'asus_router_pihole_client_blocked_domain_queries_24h{{{dl("ads.net")}}} 4', out)
        self.assertNotIn(f'asus_router_pihole_client_blocked_domain_queries_24h{{{dl("b.com")}}}', out)
        self.assertNotIn("old.com", out)


class TestPiholeListsGroupsSettings(unittest.TestCase):
    def test_threat_list_and_settings_parsers(self):
        pat = ax.DEFAULTS["pihole_threat_lists"]
        self.assertTrue(ax.pihole_is_threat_list("https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/adblock/tif.txt", None, pat))
        self.assertTrue(ax.pihole_is_threat_list("https://phishing.army/download/phishing_army_blocklist_extended.txt", "", pat))
        self.assertFalse(ax.pihole_is_threat_list("https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/adblock/pro.plus.txt", None, pat))
        self.assertFalse(ax.pihole_is_threat_list("https://big.oisd.nl", "OISD big", pat))
        toml = ('[dns]\n  upstreams = ["127.0.0.1#5453"]\n  hosts = ["10.0.0.50 nas.lan"]\n  cnameRecords = []\n'
                '  queryLogging = true\n  dnssec = true\n  [dns.blocking]\n    active = true\n    mode = "NULL"\n'
                '  [dns.rateLimit]\n    count = 5000\n    interval = 60\n  [dns.domain]\n    name = "lan"\n'
                '[ntp]\n  [ntp.ipv4]\n    active = true\n  [ntp.sync]\n    active = false\n    server = "pool.ntp.org"\n'
                '[misc]\n  privacylevel = 0\n[database]\n  maxDBdays = 60\n[webserver.api]\n  pwhash = "secret"\n')
        nums, info, recs = ax.parse_pihole_settings(toml)
        self.assertEqual(nums["dns.rateLimit.count"], 5000)
        self.assertEqual(nums["dns.blocking.active"], 1)
        self.assertEqual(nums["ntp.sync.active"], 0)
        self.assertEqual(nums["dns.upstreams"], 1)
        self.assertEqual(info, {"dns.blocking.mode": "NULL", "dns.domain.name": "lan", "ntp.sync.server": "pool.ntp.org"})
        self.assertEqual(recs, {"A": 1, "CNAME": 0})
        self.assertNotIn("secret", json.dumps([nums, info]))
        self.assertIsNone(ax.parse_pihole_settings("not = [toml"))

    def test_clients_blocked_by_list(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db, gdb = os.path.join(d, "pihole-FTL.db"), os.path.join(d, "gravity.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE queries (client TEXT, domain TEXT, status INTEGER, list_id INTEGER, timestamp REAL)")
            con.execute("CREATE TABLE network_addresses (ip TEXT, name TEXT)")
            now = time.time()
            rows = ([("10.0.0.5", "ads.net", 1, -14, now - 60)] * 9 + [("10.0.0.5", "evil.sbs", 1, -18, now - 60)] +
                    [("10.0.0.5", "x.com", 5, 226, now - 60)] * 3 + [("10.0.0.5", "a.com", 2, None, now - 60)] * 4)
            rows += [("10.0.0.5", f"t{i}.com", 1, -14, now - 60) for i in range(30)] * 2      # 2 each: above the threat row
            con.executemany("INSERT INTO queries VALUES (?, ?, ?, ?, ?)", rows)
            con.commit(); con.close()
            con = sqlite3.connect(gdb)
            con.execute("CREATE TABLE adlist (id INTEGER, address TEXT, comment TEXT)")
            con.execute("CREATE TABLE domainlist (id INTEGER, type INTEGER)")
            con.execute("INSERT INTO adlist VALUES (12, 'https://h/hagezi/adblock/pro.plus.txt', NULL)")
            con.execute("INSERT INTO adlist VALUES (16, 'https://phishing.army/download/phishing_army_blocklist_extended.txt', NULL)")
            con.execute("INSERT INTO domainlist VALUES (226, 1)")
            con.commit(); con.close()
            c = ax.Collector(dict(ax.DEFAULTS, pihole_db=db, pihole_gravity_db=gdb, pihole_top_domains="5",
                                  pihole_cache_file=os.path.join(d, "cache.json")))
            c._name_maps = lambda: ({"10.0.0.5": ("AA:BB:CC:91:CA:8B", "Laptop")}, {})
            c.collect_pihole_clients()
            out = c.reg.render()
        m = 'asus_router_pihole_client_blocked_list_queries_24h{client_ip="10.0.0.5",domain="%s",list="%s",mac="AA:BB:CC:91:CA:8B",name="Laptop",threat="%s"} %d'
        self.assertIn(m % ("ads.net", "HaGeZi pro.plus", "0", 9), out)
        self.assertIn(m % ("x.com", "Your exact denylist", "0", 3), out)
        self.assertIn(m % ("evil.sbs", "phishing_army_blocklist_extended", "1", 1), out)   # kept although outside the top 5
        self.assertEqual(out.count("asus_router_pihole_client_blocked_list_queries_24h{"), 6)   # top 5 + the threat

    def test_groups_and_threat_flag(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            db, gdb = os.path.join(d, "pihole-FTL.db"), os.path.join(d, "gravity.db")
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE queries (timestamp REAL, status INTEGER, dnssec INTEGER, list_id INTEGER, "
                        "reply_time REAL, reply_type INTEGER, domain TEXT, client TEXT)")
            con.execute("CREATE TABLE message (id INTEGER PRIMARY KEY, timestamp INTEGER, type TEXT, message TEXT, "
                        "blob1 BLOB, blob2 BLOB, blob3 BLOB, blob4 BLOB, blob5 BLOB)")
            con.commit(); con.close()
            con = sqlite3.connect(gdb)
            con.execute("CREATE TABLE adlist (id INTEGER, address TEXT, comment TEXT, enabled INTEGER, number INTEGER, status INTEGER, date_updated INTEGER)")
            con.execute("CREATE TABLE domainlist (id INTEGER, type INTEGER)")
            con.execute('CREATE TABLE "group" (id INTEGER, name TEXT, enabled INTEGER, description TEXT)')
            con.execute("CREATE TABLE client (id INTEGER, ip TEXT, comment TEXT)")
            for tbl in ("client_by_group (client_id INTEGER, group_id INTEGER)", "adlist_by_group (adlist_id INTEGER, group_id INTEGER)",
                        "domainlist_by_group (domainlist_id INTEGER, group_id INTEGER)"):
                con.execute(f"CREATE TABLE {tbl}")
            con.execute("INSERT INTO adlist VALUES (10, 'https://h/hagezi/adblock/tif.txt', NULL, 1, 800000, 2, 1797000000)")
            con.executemany('INSERT INTO "group" VALUES (?, ?, ?, ?)', [(0, "Default", 1, "The default group"), (4, "Work-NoBlocking", 1, None)])
            con.execute("INSERT INTO client VALUES (7, '58:02:05:77:86:37', 'Laptop Archway')")
            con.execute("INSERT INTO client_by_group VALUES (7, 0)")
            con.execute("INSERT INTO adlist_by_group VALUES (10, 0)")
            con.commit(); con.close()
            c = ax.Collector(dict(ax.DEFAULTS, pihole_db=db, pihole_gravity_db=gdb,
                                  pihole_insights_cache_file=os.path.join(d, "cache.json")))
            c._name_maps = lambda: ({}, {})
            c.collect_pihole_insights()
            out = c.reg.render()
        self.assertIn('asus_router_pihole_list_threat{list="HaGeZi tif"} 1', out)
        self.assertIn('asus_router_pihole_group_info{description="The default group",enabled="yes",group="Default"} 1', out)
        self.assertIn('asus_router_pihole_group_clients{group="Default"} 1', out)
        self.assertIn('asus_router_pihole_group_lists{group="Default"} 1', out)
        self.assertIn('asus_router_pihole_group_clients{group="Work-NoBlocking"} 0', out)
        self.assertIn('asus_router_pihole_client_group{client="58:02:05:77:86:37",comment="Laptop Archway",group="Default"} 1', out)


class TestRouterConfig(unittest.TestCase):
    def test_values_and_vts(self):
        self.assertEqual(ax.router_setting_value("macmode", "disabled"), 0)
        self.assertEqual(ax.router_setting_value("macmode", "allow"), 1)
        self.assertEqual(ax.router_setting_value("rrm", "0x32"), 1)
        self.assertEqual(ax.router_setting_value("wme_apsd", "on"), 1)
        self.assertEqual(ax.router_setting_value("user_rssi", "-70"), -70)
        self.assertIsNone(ax.router_setting_value("qos_ibw", ""))
        self.assertEqual(ax.parse_vts_rulelist(""), [])
        self.assertEqual(ax.parse_vts_rulelist("<NAS>8443>10.0.0.50>443>TCP>"),
                         [{"name": "NAS", "external_port": "8443", "internal_ip": "10.0.0.50", "internal_port": "443",
                           "protocol": "TCP", "source": ""}])

    def test_sdn_networks_and_counts(self):
        sdn = ("<0>DEFAULT>1>0>0>0>0>0>0>0>0>0>0>0>0>0>0>0>0>WEB>0>0>0<3>MAINFH>1>0>0>2>0>0>0>0>0>0>0>0>0>0>0>0>0>WEB>0>0>0"
               "<6>IoT>1>1>1>2>0>0>8>0>0>0>0>0>0>0>0>0>0>WEB>0>0>0")
        sub = "<1>br57>192.168.52.1>255.255.255.0>1>192.168.52.1>192.168.52.254>86400>>10.0.0.3,>>1>1>0>0>6>1000>2000>,,>0>1>"
        nets = ax.parse_sdn_networks(sdn, sub, "<1>52>0>", {"apg2_ssid": "IoT-Network"})
        self.assertEqual(nets, [{"name": "IoT", "enabled": "yes", "vlan": "52", "bridge": "br57", "gateway": "192.168.52.1",
                                 "netmask": "255.255.255.0", "dhcp": "yes", "dhcp_start": "192.168.52.1", "dhcp_end": "192.168.52.254",
                                 "lease_seconds": "86400", "dns": "10.0.0.3", "ssid": "IoT-Network"}])
        self.assertEqual(ax.count_nvram_list(""), 0)
        self.assertEqual(ax.count_nvram_list("<a>1<b>2"), 2)
        self.assertEqual(ax.count_nvram_list("AA:BB>CC:DD", ">"), 2)
        self.assertEqual(ax.parse_sdn_networks("", "", "", {}), [])

    def test_collect_no_secrets_and_cache(self):
        nvram = {"smart_connect_x": "0", "mld_enable": "0", "ddns_enable_x": "1", "ddns_server_x": "WWW.ASUS.COM",
                 "ntp_ready": "1", "ntp_server0": "pool.ntp.org", "log_ipaddr": "", "sshd_enable": "2", "vts_rulelist": "",
                 "wl1.1_closed": "0", "wl1.1_ap_isolate": "1", "wl1.1_mfp": "2", "wl1.1_auth_mode_x": "sae", "wl1.1_crypto": "aes",
                 "wl1.1_akm": "sae", "wl1.1_sae_groups": "19 20 21", "wl1.1_macmode": "disabled", "wl1_dtim": "1",
                 "wl1_user_rssi": "-70", "wl1_wme_apsd": "on", "wl1.1_wpa_psk": "MUST-NOT-LEAK", "ddns_passwd_x": "MUST-NOT-LEAK"}
        asked = []
        with tempfile.TemporaryDirectory() as d:
            c = ax.Collector(dict(ax.DEFAULTS, router_config_cache_file=os.path.join(d, "rc.json")))
            c.nv = {"wl1.1_bss_enabled": "1", "wl1.1_ssid": "HomeWiFi"}
            c._sys_ifaces = lambda: ["wl1", "wl1.1", "eth0"]
            c._nvram_get = lambda keys: asked.extend(keys) or {k: nvram[k] for k in keys if k in nvram}
            c.collect_router_config()
            out = c.reg.render()
            n = len(asked)
            c2 = ax.Collector(dict(ax.DEFAULTS, router_config_cache_file=os.path.join(d, "rc.json")))
            c2.nv, c2._sys_ifaces = c.nv, c._sys_ifaces
            c2._nvram_get = lambda keys: asked.extend(keys) or {}
            c2.collect_router_config()
            self.assertEqual(len(asked), n)                 # second run within the cache time: no nvram reads
            self.assertIn('asus_router_wifi_bss_setting{ifname="wl1.1",setting="client_isolation",ssid="HomeWiFi"} 1', c2.reg.render())
        self.assertFalse([k for k in asked if re.search(r"psk|passw|(?<!re)key(?!word)|secret", k)])
        self.assertNotIn("MUST-NOT-LEAK", out)
        self.assertIn('asus_router_wifi_bss_setting{ifname="wl1.1",setting="pmf",ssid="HomeWiFi"} 2', out)
        self.assertIn('asus_router_wifi_bss_setting{ifname="wl1.1",setting="mac_filter",ssid="HomeWiFi"} 0', out)
        self.assertIn('asus_router_wifi_bss_security_info{akm="sae",auth_mode="sae",crypto="aes",ifname="wl1.1",sae_groups="19 20 21",ssid="HomeWiFi"} 1', out)
        self.assertIn('asus_router_wifi_radio_setting{radio="wl1",setting="roaming_assistant_dbm"} -70', out)
        self.assertIn('asus_router_wifi_radio_setting{radio="wl1",setting="uapsd"} 1', out)
        self.assertIn('asus_router_setting{setting="ddns"} 1', out)
        self.assertIn('asus_router_setting{setting="remote_syslog"} 0', out)
        self.assertIn('asus_router_setting_info{setting="ddns_provider",value="WWW.ASUS.COM"} 1', out)
        self.assertIn('asus_router_port_forward_rules 0', out)
        self.assertIn('asus_router_setting{setting="static_route_rules"} 0', out)
        self.assertEqual(out.count('setting="static_routes"'), 0)          # the switch is unset in this fixture


class TestUsbDisk(unittest.TestCase):
    def test_errors_and_lifetime_writes(self):
        with tempfile.TemporaryDirectory() as d:
            mounts = os.path.join(d, "mounts")
            with open(mounts, "w") as fh:
                fh.write("ubi:defaults /tmp/mnt/defaults ubifs rw 0 0\n/dev/sda1 /tmp/mnt/asus ext4 rw,nodev 0 0\n"
                         "/dev/sdb1 /tmp/mnt/other ext4 rw 0 0\n")
            def put(rel, text):
                os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
                with open(os.path.join(d, rel), "w") as fh:
                    fh.write(text)
            put("sys/fs/ext4/sda1/errors_count", "2\n")
            put("sys/fs/ext4/sda1/last_error_time", "1797000000\n")
            put("sys/fs/ext4/sda1/lifetime_write_kbytes", "98442912\n")
            put("sys/block/sda/device/vendor", "Kingston\n")
            put("sys/block/sda/device/model", "DataTraveler 3.0\n")
            put("sys/block/sda/size", "120000000\n")
            target = os.path.join(d, "opt")
            os.symlink("/tmp/mnt/asus/entware", target)
            c = ax.Collector(dict(ax.DEFAULTS, usb_disk_path=target, usb_mounts_file=mounts, usb_sys_root=os.path.join(d, "sys")))
            c.collect_usb_disk()
            out = c.reg.render()
        self.assertIn('asus_router_usb_disk_info{device="sda1",fstype="ext4",model="DataTraveler 3.0",mountpoint="/tmp/mnt/asus",vendor="Kingston"} 1', out)
        self.assertIn("asus_router_usb_fs_errors 2", out)
        self.assertIn("asus_router_usb_fs_last_error_timestamp_seconds 1797000000", out)
        self.assertIn("asus_router_usb_fs_written_bytes_total 100805541888", out)
        self.assertIn("asus_router_usb_disk_size_bytes 61440000000", out)


class TestUsbSmart(unittest.TestCase):
    def test_nvme_bridge_probe_cache_and_metrics(self):
        fixture = os.path.join(FIX, "smartctl_nvme_sntrealtek.json")
        with tempfile.TemporaryDirectory() as d:
            mounts = os.path.join(d, "mounts")
            with open(mounts, "w") as fh:
                fh.write("/dev/sda1 /tmp/mnt/asus ext4 rw,nodev 0 0\n")
            calls = os.path.join(d, "calls")
            fake = os.path.join(d, "smartctl")
            with open(fake, "w") as fh:
                fh.write('#!/bin/sh\necho "$*" >> %s\ncase "$*" in *"-d sntrealtek /dev/sda"*) cat %s ;; '
                         '*) echo "{}"; exit 2 ;; esac\n' % (calls, fixture))
            os.chmod(fake, 0o755)
            target = os.path.join(d, "opt")
            os.symlink("/tmp/mnt/asus/entware", target)
            cfg = dict(ax.DEFAULTS, usb_disk_path=target, usb_mounts_file=mounts, usb_smart_binary=fake,
                       usb_smart_device_types="sntjmicron,sntrealtek,sat",
                       usb_smart_cache_file=os.path.join(d, "smart.json"))
            c = ax.Collector(cfg)
            c.collect_usb_smart()
            out = c.reg.render()
            with open(calls) as fh:
                first = fh.read().splitlines()
            c2 = ax.Collector(cfg)
            c2.collect_usb_smart()
            out2 = c2.reg.render()
            with open(calls) as fh:
                after = fh.read().splitlines()
            # an expired cache re-reads with the bridge type that worked first
            with open(cfg["usb_smart_cache_file"]) as fh:
                cached = json.load(fh)
            cached["ts"] = 0
            with open(cfg["usb_smart_cache_file"], "w") as fh:
                json.dump(cached, fh)
            ax.Collector(cfg).collect_usb_smart()
            with open(calls) as fh:
                last = fh.read().splitlines()
        self.assertEqual([x.split(" -d ")[1] for x in first], ["sntjmicron /dev/sda", "sntrealtek /dev/sda"])
        self.assertEqual(after, first)                      # second run inside the interval: cache, no smartctl
        self.assertEqual(last[len(first):], [first[1]])     # known bridge type tried first
        self.assertEqual(out, out2)
        self.assertIn('asus_router_usb_smart_info{bridge="sntrealtek",device="sda",firmware="ELFKAN.2",model="KINGSTON SNV2S500G"} 1', out)
        self.assertIn('asus_router_usb_smart_passed{device="sda"} 1', out)
        self.assertIn('asus_router_usb_disk_temperature_celsius{device="sda"} 46', out)
        self.assertIn('asus_router_usb_disk_sensor_temperature_celsius{device="sda",sensor="2"} 64', out)
        self.assertIn('asus_router_usb_disk_percentage_used{device="sda"} 2', out)
        self.assertIn('asus_router_usb_disk_written_bytes_total{device="sda"} %d' % (json.load(open(fixture))["nvme_smart_health_information_log"]["data_units_written"] * 512000), out)
        self.assertIn('asus_router_usb_disk_unsafe_shutdowns_total{device="sda"} 311', out)
        self.assertIn('asus_router_usb_disk_media_errors_total{device="sda"} 0', out)
        self.assertIn('asus_router_usb_disk_power_on_hours{device="sda"} 2478', out)

    def test_no_smart_raises(self):
        with tempfile.TemporaryDirectory() as d:
            mounts = os.path.join(d, "mounts")
            with open(mounts, "w") as fh:
                fh.write("/dev/sda1 /tmp/mnt/asus ext4 rw 0 0\n")
            fake = os.path.join(d, "smartctl")
            with open(fake, "w") as fh:
                fh.write('#!/bin/sh\necho "{}"; exit 2\n')
            os.chmod(fake, 0o755)
            target = os.path.join(d, "opt")
            os.symlink("/tmp/mnt/asus/entware", target)
            c = ax.Collector(dict(ax.DEFAULTS, usb_disk_path=target, usb_mounts_file=mounts, usb_smart_binary=fake,
                                  usb_smart_cache_file=os.path.join(d, "smart.json")))
            with self.assertRaises(ax.SourceError):
                c.collect_usb_smart()


class TestCollectorCost(unittest.TestCase):
    @staticmethod
    def classify_reference(names):
        """classify_names as it was before the lookup tables (2026-12-11), to prove the same result."""
        clean = [str(n).lower().strip(".") for n in names if n]
        for svc, sfx in ax.SERVICE_RULES:
            if any(ax._suffix_match(n, sfx) for n in clean):
                return svc
        non_cdn = [n for n in clean if not any(ax._suffix_match(n, s) for _, s in ax.CDN_SUFFIXES)]
        if non_cdn:
            return ax.registrable_domain(sorted(non_cdn, key=len)[0])
        for svc, sfx in ax.CDN_SUFFIXES:
            if any(ax._suffix_match(n, sfx) for n in clean):
                return svc
        return ""

    def test_classify_names_same_as_reference(self):
        import random
        rnd = random.Random(7)
        pool = ["x.example.org", "example.org", "cdn.foo.co.uk", "notyoutube.com", "a..b.com", ".", "", "Gateway.ICloud.com.",
                "e1.a.akamaiedge.net", "d1.cloudfront.net"]
        for _, sfx in ax.SERVICE_RULES + ax.CDN_SUFFIXES:
            for x in sfx:
                pool += [x, "s1." + x, "x" + x, x + ".evil.com"]
        for _ in range(3000):
            names = rnd.sample(pool, rnd.randint(0, 5))
            self.assertEqual(ax.classify_names(names), self.classify_reference(names), names)

    def test_nvram_one_process_per_key(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "nvram")
            with open(fake, "w") as fh:
                fh.write('#!/bin/sh\ncase "$2" in\n model) echo RT-BE92U ;;\n multi) printf "a\\nb\\n" ;;\n'
                         ' tabbed) printf "x\\ty\\n" ;;\n *) exit 1 ;;\nesac\n')
            os.chmod(fake, 0o755)
            with mock.patch.object(ax, "SYS_PATH", f"{d}:/bin:/usr/bin"):
                res = ax.Collector(dict(ax.DEFAULTS))._nvram_get(["model", "multi", "unset_key", "tabbed", "bad;key"])
        self.assertEqual(res, {"model": "RT-BE92U", "multi": "a b", "unset_key": "", "tabbed": "x\ty"})

    def test_syslog_reads_only_new_lines(self):
        import time as _t
        y = _t.localtime().tm_year
        stamp = lambda h, m, s: _t.strftime("%b %e %H:%M:%S", _t.localtime(_t.mktime((y, 1, 2, h, m, s, 0, 0, -1))))
        conn = lambda s: f"{stamp(10, 0, s)} hostapd: wl1.1: STA aa:bb:cc:9f:89:da IEEE 802.11: associated (aid 1)"
        with tempfile.TemporaryDirectory() as d:
            old, cur = os.path.join(d, "log-1"), os.path.join(d, "log")
            cfg = dict(ax.DEFAULTS, syslog_files=f"{old},{cur}", syslog_state_file=os.path.join(d, "st.json"),
                       syslog_keep_days="100000")
            def run():
                c = ax.Collector(cfg)
                c.radios = {"wl1": {"band": "5GHz"}}
                c.collect_syslog_events()
                return int(re.search(r'event="connect",ifname="wl1.1",mac="AA:BB:CC:9F:89:DA"\} (\d+)', c.reg.render()).group(1))
            def append(f, text):
                with open(f, "a") as fh:
                    fh.write(text)
            append(cur, conn(1) + "\n" + conn(2) + "\n")
            self.assertEqual(run(), 2)
            append(cur, conn(2) + "\n" + conn(3)[:20])    # same second as the last line read; last line half written
            self.assertEqual(run(), 3)
            append(cur, conn(3)[20:] + "\n")
            self.assertEqual(run(), 4)
            with mock_open_counter() as opened:
                self.assertEqual(run(), 4)                  # nothing new: nothing parsed again
                self.assertEqual(opened["bytes"], 0)
            os.rename(cur, old)                             # syslogd rotation: log -> log-1, new log
            append(old, conn(4) + "\n")                    # written just before the rename
            append(cur, conn(5) + "\n")
            self.assertEqual(run(), 6)
            self.assertEqual(run(), 6)
            with open(cur, "w") as fh:                      # rewritten in place (same inode, other content)
                fh.write(conn(5) + "\n" + conn(6) + "\n")
            self.assertEqual(run(), 7)


class mock_open_counter:
    """Counts the syslog bytes the collector parses (via bytes.decode on the data it read)."""
    def __enter__(self):
        from unittest import mock
        self.stats = {"bytes": 0}
        real = ax._SYSLOG_RE
        stats = self.stats
        class Counting:
            def match(self, ln):
                stats["bytes"] += len(ln) + 1
                return real.match(ln)
        self.p = mock.patch.object(ax, "_SYSLOG_RE", Counting())
        self.p.start()
        return self.stats

    def __exit__(self, *exc):
        self.p.stop()


class TestSpeedtest(unittest.TestCase):
    RESULT = {"type": "result", "timestamp": "2026-11-21T22:56:14Z", "ping": {"jitter": 0.2, "latency": 2.35},
              "download": {"bandwidth": 289267655, "bytes": 4265847096}, "upload": {"bandwidth": 226395111, "bytes": 3312817765},
              "packetLoss": 0, "isp": "EXAMPLE ISP", "interface": {"internalIp": "192.168.15.2", "macAddr": "10:7C:61:9D:18:01"},
              "server": {"name": "Example ISP", "location": "Example City", "ip": "203.0.113.50"},
              "result": {"id": "abc-1", "persisted": True}}

    def test_normalize_and_history(self):
        r = ax.normalize_ookla_result(self.RESULT, "asus_ui")
        self.assertEqual(r["ts"], 1795301774)
        self.assertAlmostEqual(r["download_bps"], 289267655 * 8)
        self.assertEqual(r["url"], "https://www.speedtest.net/result/c/abc-1")
        self.assertNotIn("192.168.15.2", json.dumps(r))          # no IPs or MACs are kept
        self.assertNotIn("10:7C:61", json.dumps(r))
        older = dict(self.RESULT, timestamp="2026-11-20T10:00:00Z")
        text = json.dumps(older) + "\n\n" + json.dumps(self.RESULT) + "\n{broken\n"
        h = ax.read_ookla_history(text, "asus_ui")
        self.assertEqual([x["ts"] for x in h], [1795301774, 1795168800])
        self.assertIsNone(ax.normalize_ookla_result({"type": "download"}, "x"))

    def test_bufferbloat_summary(self):
        self.assertEqual([ax.bufferbloat_grade(x) for x in (1, 12, 45, 150, 300, 900)], ["A+", "A", "B", "C", "D", "F"])
        samples = ([("starting", 10.0)] * 4 + [("ping", 12.0)] * 3 + [("download", 40.0)] * 5 + [("download", None)]
                   + [("upload", 15.0)] * 4)
        r = ax.bufferbloat_summary(samples)
        self.assertEqual(r["idle_latency_ms"], 10.0)
        self.assertEqual(r["loaded_latency_download_ms"], 40.0)
        self.assertEqual(r["loaded_latency_upload_ms"], 15.0)
        self.assertEqual(r["loaded_loss_download"], round(1 / 6, 3))
        self.assertEqual((r["bufferbloat_ms"], r["bufferbloat_grade"]), (30.0, "B"))
        self.assertIsNone(ax.bufferbloat_summary([("ping", 5.0)] * 2 + [("download", 9.0)] * 5))   # too few idle

    def _st_module(self, name):
        import importlib.util as iu
        import sys
        sys.path.insert(0, os.path.join(HERE, "..", "collector"))
        sp = iu.spec_from_file_location(name, os.path.join(HERE, "..", "collector", "asus_speedtest.py"))
        st_mod = iu.module_from_spec(sp)
        sp.loader.exec_module(st_mod)
        return st_mod

    def test_listener_http_and_https_same_port(self):
        import shutil, ssl, subprocess, threading, urllib.request, urllib.error
        if not shutil.which("openssl"):
            self.skipTest("openssl CLI not available")
        st_mod = self._st_module("asus_speedtest_tls")
        self.assertEqual(st_mod.default_origins.__name__, "default_origins")
        with tempfile.TemporaryDirectory() as d:
            cert, key = os.path.join(d, "c.pem"), os.path.join(d, "k.pem")
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert,
                            "-days", "1", "-subj", "/CN=127.0.0.1"], check=True, capture_output=True)
            self.assertIsNone(st_mod.tls_context(os.path.join(d, "none"), key))      # missing cert: HTTP only
            lis = st_mod.Listener({"origins": ["https://ok:3000"], "tls_cert": cert, "tls_key": key}, "x")
            self.assertIsNotNone(lis.tls)
            sock = st_mod.listen("127.0.0.1", 0)
            done = []
            threading.Thread(target=lis.serve, args=([sock], lambda: done), daemon=True).start()
            port = sock.getsockname()[1]
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            try:
                for url, kw in ((f"http://127.0.0.1:{port}/nope", {}), (f"https://127.0.0.1:{port}/nope", {"context": ctx})):
                    req = urllib.request.Request(url, headers={"Origin": "https://ok:3000"})
                    with self.assertRaises(urllib.error.HTTPError) as cm:
                        urllib.request.urlopen(req, timeout=5, **kw)
                    with cm.exception as e:
                        self.assertEqual((e.code, e.headers.get("Access-Control-Allow-Origin")), (404, "https://ok:3000"))
            finally:
                done.append(1)
                sock.close()

    def test_firmware_config_url_in_libshared(self):
        # 3006.102.10 moved the embed URL from rc/httpd to libshared.so
        import builtins, io
        from unittest import mock
        st_mod = self._st_module("asus_speedtest_c")
        blobs = {"/sbin/rc": b"\x00ookla\x00", "/usr/sbin/httpd": b"\x00ookla_exec\x00",
                 "/usr/lib/libshared.so": b"\x00https://config.speedtest.net/v1/embed/0ptd555qj7mb2ccz/config\x00"
                                          b"https://config.speedtest.net/v1/embed/4tiouex6gsnzq55o/config\x00"}
        real_open = builtins.open
        def fake_open(path, mode="r", *a, **k):
            if path in blobs:
                return io.BytesIO(blobs[path])
            return real_open(path, mode, *a, **k)
        with mock.patch("builtins.open", fake_open):
            self.assertEqual(st_mod.firmware_config_url(),
                             "https://config.speedtest.net/v1/embed/0ptd555qj7mb2ccz/config")
        blobs["/sbin/rc"] = b"https://config.speedtest.net/v1/embed/oldrcurl/config"
        with mock.patch("builtins.open", fake_open):
            self.assertEqual(st_mod.firmware_config_url(), "https://config.speedtest.net/v1/embed/oldrcurl/config")

    def test_service_measures_bufferbloat(self):
        st_mod = self._st_module("asus_speedtest_b")
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "ookla")
            lines = [{"type": "ping", "ping": {"latency": 2.0, "progress": 1.0}},
                     {"type": "download", "download": {"bandwidth": 1000, "progress": 0.5}},
                     {"type": "upload", "upload": {"bandwidth": 1000, "progress": 0.5}},
                     {"type": "log", "level": "error", "message": "Error: [0] Timeout occurred in connect."}, self.RESULT]
            with open(fake, "w") as f:
                f.write("#!/bin/sh\n" + "".join(f"echo '{json.dumps(x)}'\nsleep 0.8\n" for x in lines))
            os.chmod(fake, 0o755)
            cfg = dict(ax.DEFAULTS, speedtest_binary=fake, speedtest_config_url="x", speedtest_asus_history=os.path.join(d, "none"),
                       speedtest_results_file=os.path.join(d, "st.json"), speedtest_bufferbloat_target="127.0.0.1",
                       speedtest_state_file=os.path.join(d, "state.json"))
            run = st_mod.Runner(cfg)

            class FakePinger:            # 8 ms idle, 80 ms while downloading, 20 ms while uploading
                def __init__(self, host):
                    pass
                def ping(self):
                    return {"download": 80.0, "upload": 20.0}.get(run.state.get("phase"), 8.0)
                def close(self):
                    pass
            run.pinger_factory = FakePinger
            self.assertEqual(run.run(), 0)
            with open(cfg["speedtest_state_file"]) as f:
                state = json.load(f)
            self.assertEqual(state["state"], "idle")
            self.assertIsNone(state["error"])              # recoverable ookla error, the test finished
            last = st_mod.load_history(cfg["speedtest_results_file"])[0]
            self.assertEqual(last["idle_latency_ms"], 8.0)
            self.assertEqual(last["loaded_latency_download_ms"], 80.0)
            self.assertEqual(last["loaded_latency_upload_ms"], 20.0)
            self.assertEqual((last["bufferbloat_ms"], last["bufferbloat_grade"]), (72.0, "C"))
            c = ax.Collector(cfg)
            c.collect_speedtest()
            out = c.reg.render()
            self.assertIn('asus_router_speedtest_bufferbloat_seconds{grade="C",target="127.0.0.1"} 0.072', out)
            self.assertIn('asus_router_speedtest_loaded_latency_seconds{direction="download"} 0.08', out)

    def test_service(self):
        """End to end: the listener starts the test in a child process (--run) and serves its live state."""
        import threading
        import time as _t
        import urllib.error
        import urllib.request
        st_mod = self._st_module("asus_speedtest")
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "ookla")
            lines = [{"type": "ping", "ping": {"latency": 2.0, "progress": 1.0}},
                     {"type": "download", "download": {"bandwidth": 1000, "progress": 0.5}}, self.RESULT]
            with open(fake, "w") as f:
                f.write("#!/bin/sh\nsleep 0.3\n" + "".join(f"echo '{json.dumps(x)}'\n" for x in lines))
            os.chmod(fake, 0o755)
            keys = dict(speedtest_binary=fake, speedtest_config_url="x", speedtest_asus_history=os.path.join(d, "none"),
                        speedtest_results_file=os.path.join(d, "st.json"), speedtest_cooldown_seconds="60",
                        speedtest_bufferbloat_target="", speedtest_state_file=os.path.join(d, "state.json"),
                        speedtest_bind="127.0.0.1", speedtest_origins="http://ok:3000")
            conf = os.path.join(d, "asus_exporter.conf")
            with open(conf, "w") as f:
                f.write("[main]\n" + "".join(f"{k} = {v}\n" for k, v in keys.items()))
            s = st_mod.read_settings(conf)             # child process, as on the router
            self.assertEqual((s["binds"], s["origins"]), (["127.0.0.1"], ["http://ok:3000"]))
            sock = st_mod.listen("127.0.0.1", 0)
            lis = st_mod.Listener(s, conf)
            done = []
            th = threading.Thread(target=lis.serve, args=([sock], lambda: done), daemon=True)
            th.start()
            base = f"http://127.0.0.1:{sock.getsockname()[1]}"

            def post(origin):
                req = urllib.request.Request(base + "/run", method="POST", headers={"Origin": origin} if origin else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, r.headers.get("Access-Control-Allow-Origin")
                except urllib.error.HTTPError as e:
                    with e:
                        return e.code, e.headers.get("Access-Control-Allow-Origin")

            def status():
                with urllib.request.urlopen(base + "/status") as r:
                    return json.load(r)
            try:
                self.assertEqual(post("http://evil:3000")[0], 403)
                self.assertEqual(post(None)[0], 403)
                self.assertEqual(post("http://ok:3000"), (202, "http://ok:3000"))
                self.assertEqual(post("http://ok:3000")[0], 409)          # one test at a time
                for _ in range(150):
                    if status()["state"] == "idle":
                        break
                    _t.sleep(0.1)
                st = status()
                self.assertEqual(st["state"], "idle")
                self.assertIsNone(st["error"])
                self.assertAlmostEqual(st["last"]["download_bps"], 289267655 * 8)
                self.assertGreater(st["cooldown_left"], 50)
                self.assertEqual(post("http://ok:3000")[0], 429)          # cooldown
                with open(keys["speedtest_results_file"]) as f:
                    self.assertEqual(len(json.load(f)["history"]), 1)
                self.assertEqual(st["ping_ms"], None)                       # live fields reset when idle
                with urllib.request.urlopen(base + "/history") as r:
                    h = json.load(r)["history"]
                self.assertEqual(len(h), 1)                                 # ASUS history file absent in the test
                self.assertIsNone(lis.child)                                # the test process exited and was reaped
                req = urllib.request.Request(base + "/run", method="OPTIONS", headers={"Origin": "http://ok:3000"})
                with urllib.request.urlopen(req) as r:
                    self.assertEqual((r.status, r.headers.get("Access-Control-Allow-Origin")), (204, "http://ok:3000"))
                # A test process that died without writing its final state is reported, not shown as running forever.
                st_mod.write_json(keys["speedtest_state_file"], dict(st_mod.idle_state(), state="running", pid=None))
                st = status()
                self.assertEqual(st["state"], "idle")
                self.assertIn("interrupted", st["error"])
            finally:
                done.append(1)
                th.join(5)
                sock.close()


class TestExtraSources(unittest.TestCase):
    """Parsers of the Command Center sources: DHCP pool, ARP table, NVRAM size, TX power, iptables, curl timing."""

    def test_leases_detail_and_ip(self):
        t = "1797150000 aa:bb:cc:9f:89:da 10.0.0.120 phone *\n0 AA:BB:CC:37:06:B1 192.168.52.10 * 01:aa\nbad line\n"
        L = ax.parse_leases_detail(t)
        self.assertEqual([(e["ip"], e["host"], e["expiry"]) for e in L], [("10.0.0.120", "phone", 1797150000), ("192.168.52.10", "", 0)])
        self.assertEqual(ax.ip_int("10.0.0.254") - ax.ip_int("10.0.0.100") + 1, 155)
        self.assertIsNone(ax.ip_int("10.0.0"))

    def test_arp_table(self):
        t = ("IP address HW type Flags HW address Mask Device\n"
             "10.0.0.21 0x1 0x2 aa:bb:cc:9f:89:da * br0\n"
             "10.0.0.99 0x1 0x0 00:00:00:00:00:00 * br0\n"
             "192.168.15.1 0x1 0x2 aa:bb:cc:c7:96:e1 * eth0\n")
        counts, ipmac = ax.parse_arp_table(t)
        self.assertEqual(counts, {("br0", "complete"): 1, ("br0", "incomplete"): 1, ("eth0", "complete"): 1})
        self.assertEqual(set(ipmac), {"10.0.0.21", "192.168.15.1"})

    def test_nvram_size_txpower_buildinfo(self):
        self.assertEqual(ax.parse_nvram_size("size: 171786 bytes (90358 left)"), (171786, 90358))
        self.assertIsNone(ax.parse_nvram_size("nothing"))
        self.assertEqual(ax.parse_txpower("Maximum Tx Power Target (chanspec:0xe22a):\t25.50  25.50  \n"), 25.5)
        self.assertIsNone(ax.parse_txpower("wl: Unsupported"))
        self.assertEqual(ax.parse_buildinfo("Sat Dec 12 17:55:51 UTC 2026"), 1797098151)
        self.assertEqual(ax.parse_buildinfo("Sat Dec 12 17:55:51 UTC 2026 root@86f37ff"), 1797098151)

    def test_iptables(self):
        t = ("Chain INPUT (policy DROP 7 packets, 420 bytes)\n"
             "    pkts      bytes target     prot opt in     out     source               destination\n"
             "       3      180 DROP       tcp  --  !lo    *       0.0.0.0/0            0.0.0.0/0  tcp dpt:9618\n"
             "   16288  1243263 ACCEPT     udp  --  *      *       0.0.0.0/0            0.0.0.0/0  udp dpt:53\n\n"
             "Chain logdrop (2 references)\n"
             "    pkts      bytes target     prot opt in     out     source               destination\n"
             "       5      300 DROP       all  --  *      *       0.0.0.0/0            0.0.0.0/0\n")
        c = ax.parse_iptables(t)
        self.assertEqual(c["INPUT"], {"rules": 2, "dropped": 10, "policy": "DROP"})
        self.assertEqual(c["logdrop"]["dropped"], 5)

    def test_routes(self):
        t = ("Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
             "eth0\t00000000\t010FA8C0\t0003\t0\t0\t0\t00000000\t0\t0\t0\n"
             "br0\t0000000A\t00000000\t0001\t0\t0\t0\t00FFFFFF\t0\t0\t0\n")
        self.assertEqual(ax.parse_routes(t), {"eth0": 1, "br0": 1})

    def test_dns_protection(self):
        toml = ("[dns]\n  upstreams = []\n  dnssec = true ### CHANGED, default = false\n  [dns.cache]\n  size = 1\n"
                "[dhcp]\n  dnssec = false\n")
        self.assertEqual(ax.parse_pihole_dnssec(toml), 1)
        self.assertEqual(ax.parse_pihole_dnssec("[dns]\ndnssec = false\n"), 0)
        self.assertIsNone(ax.parse_pihole_dnssec("[dhcp]\ndnssec = true\n"))
        self.assertEqual(ax.parse_failover_state("0 0 3140 0 1797383885\n"),
                         {"active": 0, "fails": 0, "oks": 3140, "since": 0, "checked": 1797383885})
        self.assertIsNone(ax.parse_failover_state("1 2 3"))
        self.assertIsNone(ax.parse_failover_state("a b c d e"))

    def test_curl_timing(self):
        r = ax.parse_curl_timing("204 0.012 0.030 0.080 0.120 0.121")
        self.assertEqual(r["code"], 204)
        self.assertAlmostEqual(r["tls"], 0.08)
        self.assertIsNone(ax.parse_curl_timing("000"))

if __name__ == "__main__":
    unittest.main()


class TestPortStatus(unittest.TestCase):
    def test_parses_ports_in_chassis_order(self):
        data = {"node_info": {}, "port_info": {"10:7C:61:9D:18:01": {
            "L2": {"is_on": 0, "link_rate": 0, "max_rate": 2500, "ui_display": "2.5G LAN-2", "ifname": "eth1"},
            "W0": {"is_on": 1, "link_rate": 2500, "max_rate": 10000, "ui_display": "10G WAN/LAN-1", "ifname": "eth0"},
            "L1": {"is_on": 1, "link_rate": "1000", "max_rate": 2500, "ui_display": "2.5G WAN/LAN-1"},
            "bogus": {"is_on": 1}}}}
        ports = ax.parse_port_status(data)
        self.assertEqual([p["port"] for p in ports], ["W0", "L1", "L2"])
        self.assertEqual(ports[0], {"port": "W0", "label": "10G WAN/LAN-1", "up": 1, "rate": 2500, "max_rate": 10000, "ifname": "eth0"})
        self.assertEqual((ports[1]["up"], ports[1]["rate"], ports[1]["ifname"]), (1, 1000, ""))
        self.assertEqual(ports[2]["up"], 0)

    def test_empty_or_malformed(self):
        self.assertEqual(ax.parse_port_status({}), [])
        self.assertEqual(ax.parse_port_status(None), [])
        self.assertEqual(ax.parse_port_status({"port_info": []}), [])
