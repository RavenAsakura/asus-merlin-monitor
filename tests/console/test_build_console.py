"""Checks of the Console folder build (run: python3 -m unittest tests/console/test_build_console.py).
Kept outside the tests/ package discovery so the existing deploy.sh test run is unchanged."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_console as bu  # noqa: E402


class TestBuildUnifi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.build_id, cls.size = bu.build()
        cls.dash = {}
        for f in cls.files:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            cls.dash[d["uid"]] = d

    def test_one_dashboard_per_page(self):
        self.assertEqual(sorted(self.dash), sorted(f"console-{p}" for p, _ in bu.PAGES))
        for d in self.dash.values():
            self.assertEqual(len(d["panels"]), 1)
            self.assertEqual(d["panels"][0]["type"], "marcusolsson-dynamictext-panel")
            self.assertTrue(d["title"].startswith(bu.TITLE_PREFIX + " · "))

    def test_cfg_page_matches_uid(self):
        for uid, d in self.dash.items():
            code = d["panels"][0]["options"]["afterRender"]
            cfg = json.loads(re.match(r"const CFG = (\{.*?\});\n", code).group(1))
            self.assertEqual("console-" + cfg["page"], uid)
            self.assertEqual(cfg["ds"], bu.DS_UID)
            self.assertEqual(cfg["build"], self.build_id)

    def test_every_nav_page_is_registered(self):
        src = "".join(open(os.path.join(bu.SRC, f), encoding="utf-8").read() for f in bu.FILES)
        for page, _ in bu.PAGES:
            self.assertRegex(src, r"U\.pages\.%s = " % page, page)
            self.assertIn(f"'{page}'", src)   # present in the sidebar NAV

    def test_css_is_scoped(self):
        css = open(os.path.join(bu.SRC, "css.js"), encoding="utf-8").read()
        body = css[css.index("`") + 1: css.rindex("`")]
        body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
        for sel_group in re.findall(r"([^{}]+)\{", body):
            sel_group = sel_group.strip()
            if sel_group.startswith("@keyframes") or sel_group in ("to", "from") or sel_group.endswith("%"):
                continue
            for sel in sel_group.split(","):
                self.assertTrue(sel.strip().startswith(("#uni-root", "html.uni-on")), sel)

    def test_bundle_is_valid_javascript(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        code = next(iter(self.dash.values()))["panels"][0]["options"]["afterRender"]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
            fh.write("(function (context) {\n" + code + "\n});\n")
        try:
            r = subprocess.run([node, "--check", fh.name], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        finally:
            os.unlink(fh.name)

    def test_read_only(self):
        """The app must not write to the router: only GET queries and the on-demand speed test POST."""
        src = "".join(open(os.path.join(bu.SRC, f), encoding="utf-8").read() for f in bu.FILES)
        posts = re.findall(r"method:\s*'(POST|PUT|DELETE|PATCH)'", src)
        self.assertEqual(posts, ["POST"])
        self.assertIn("ST_URL + '/run', { method: 'POST'", src)


if __name__ == "__main__":
    unittest.main()
