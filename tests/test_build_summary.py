import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import build_summary as bs  # noqa: E402
import build_sections as bsec  # noqa: E402


class TestSummaryDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dash = bs.build()
        cls.panels = cls.dash["panels"]

    def test_own_uid_not_the_overview(self):
        self.assertEqual(self.dash["uid"], "asus-home-summary")
        self.assertNotEqual(self.dash["uid"], bs.OVERVIEW)

    def test_cards_use_the_summary_renderer(self):
        cards = [p for p in self.panels if p["type"] == "marcusolsson-dynamictext-panel"]
        self.assertGreaterEqual(len(cards), 9)
        for p in cards:
            ar = p["options"]["afterRender"]
            self.assertIn("const CFG = ", ar)
            card = ar.split('"card": "')[1].split('"')[0]
            # Bundled per card (tools/jsbundle.py): ends by calling the card's own function, carries no other card.
            self.assertTrue(ar.rstrip().endswith("();"), card)
            self.assertNotIn("[CFG.card]", ar)
            # budget: the chart card carries the whole chart engine (59.8 k before view.dots was added, 2026-12-16)
            self.assertLess(len(ar), 62_000, card)


    def test_ids_unique(self):
        ids = [p["id"] for p in self.panels]
        self.assertEqual(len(ids), len(set(ids)))

    def test_grid_fits_and_no_overlap(self):
        cells = {}
        for p in self.panels:
            g = p["gridPos"]
            self.assertLessEqual(g["x"] + g["w"], 24, p.get("title"))
            self.assertGreater(g["w"], 0, p.get("title"))
            for cx in range(g["x"], g["x"] + g["w"]):
                for cy in range(g["y"], g["y"] + g["h"]):
                    self.assertNotIn((cx, cy), cells, f"{p['id']} overlaps {cells.get((cx, cy))}")
                    cells[(cx, cy)] = p["id"]

    def test_no_overview_variables(self):
        # The summary has no $client / $iface selectors: a cloned panel that used one would show nothing.
        for p in self.panels:
            for t in p.get("targets", []):
                self.assertNotRegex(t.get("expr", ""), r"\$\{?(client|iface)\b", str(p["id"]))

    def test_every_panel_has_a_query(self):
        for p in self.panels:
            if p["type"] != "row":
                self.assertTrue(any(t.get("expr") for t in p.get("targets", [])), p.get("title") or p["type"])


class TestJsBundle(unittest.TestCase):
    """Every bundled card must still be valid JavaScript (checked with node when it is installed)."""

    def test_bundled_cards_parse(self):
        import glob
        import shutil
        import subprocess
        import tempfile
        if not shutil.which("node"):
            self.skipTest("node not installed")
        import build_sections as bsec
        dashes = [bs.build()] + [bsec.build(u) for u in bsec.DASHES]
        with tempfile.TemporaryDirectory() as tmp:
            for d in dashes:
                for p in d["panels"]:
                    ar = p.get("options", {}).get("afterRender")
                    if not ar:
                        continue
                    fn = os.path.join(tmp, "card.js")
                    with open(fn, "w") as fh:
                        fh.write("(function (context) {\n" + ar + "\n})")
                    r = subprocess.run(["node", "--check", fn], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, f"{d['uid']} panel {p['id']}: {r.stderr[:300]}")

    def test_lexer_keeps_templates_and_regex(self):
        import jsbundle
        src = ("const CFG = {\"card\": \"a\"};\nconst unused = 1;\nconst CSS = `\n.x{color:red}\nfunction fake() {}\n`;\n"
               "const re = /[`'\"]\\//g;\nfunction a() { return CSS + re.source; }\n"
               "(({ a })[CFG.card])();\n")
        out = jsbundle.bundle(src, "a")
        self.assertNotIn("unused", out)
        self.assertIn("function fake() {}", out)          # template text is not code
        self.assertIn("/[`'\"]\\//g", out)
        self.assertTrue(out.rstrip().endswith("a();"))


class TestSectionDashboards(unittest.TestCase):
    """The six sections of the ASUS Network Command Center: same rules as the summary, plus the shared tab bar."""

    @classmethod
    def setUpClass(cls):
        cls.dashes = {uid: bsec.build(uid) for uid in bsec.DASHES}

    def test_uids_and_tab_bar(self):
        tabs_uids = {"asus-home-summary", *bsec.DASHES}
        for uid, d in self.dashes.items():
            self.assertEqual(d["uid"], uid)
            top = [p for p in d["panels"] if p["gridPos"]["y"] == 0]
            self.assertEqual(len(top), 1, uid)
            ar = top[0]["options"]["afterRender"]
            self.assertIn('"card": "tabs"', ar)
            for u in tabs_uids:                      # every tab points at a dashboard this project deploys
                self.assertIn(f"'{u}'", ar)

    def test_summary_has_the_tab_bar(self):
        top = [p for p in bs.build()["panels"] if p["gridPos"]["y"] == 0]
        self.assertEqual(len(top), 1)
        self.assertIn('"card": "tabs"', top[0]["options"]["afterRender"])

    def test_cards_known_to_the_renderer(self):
        for d in self.dashes.values():
            for p in d["panels"]:
                ar = p.get("options", {}).get("afterRender", "")
                if '"card": "' in ar:
                    card = ar.split('"card": "')[1].split('"')[0]
                    entry = ar.rstrip().splitlines()[-1].rstrip(";").rstrip("()")   # bundles end calling the card
                    self.assertIn(f"function {entry}(", ar, card)

    def test_grid_ids_queries_and_variables(self):
        for uid, d in self.dashes.items():
            ids = [p["id"] for p in d["panels"]]
            self.assertEqual(len(ids), len(set(ids)), uid)
            cells = {}
            for p in d["panels"]:
                g = p["gridPos"]
                self.assertLessEqual(g["x"] + g["w"], 24, f"{uid} {p['id']}")
                for cx in range(g["x"], g["x"] + g["w"]):
                    for cy in range(g["y"], g["y"] + g["h"]):
                        self.assertNotIn((cx, cy), cells, f"{uid}: {p['id']} overlaps {cells.get((cx, cy))}")
                        cells[(cx, cy)] = p["id"]
                self.assertTrue(any(t.get("expr") for t in p.get("targets", [])), f"{uid} {p['id']}")
                # only the device page has the $client menu; no page has $iface
                bad = r"\$\{?iface\b" if uid in bsec.CLIENT_PAGES else r"\$\{?(client|iface)\b"
                for t in p.get("targets", []):
                    self.assertNotRegex(t.get("expr", ""), bad, f"{uid} {p['id']}")
            names = {v["name"] for v in d["templating"]["list"]}
            self.assertEqual("client" in names, uid in bsec.CLIENT_PAGES, uid)


if __name__ == "__main__":
    unittest.main()
