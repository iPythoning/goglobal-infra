"""v2026.10.17.2: rule-provider mirror (answers.rule_provider_mirror -> https://<cfg-hub host>/rp/<name>.<ext>), DNS split by
rule-set (no geodata), CN-IP tail via RULE-SET, and doctor's mirror status check. Offline."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S)); sys.path.insert(0, str(HERE))
import doctor
from test_direct_apps import EXAMPLE

MIRROR = "https://cfg.example.net/rp/"


def build(extra):
    a = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8")); a.update(extra)
    with tempfile.TemporaryDirectory() as t:
        ap, out = Path(t, "a.yaml"), Path(t, "p.yaml")
        ap.write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
        r = subprocess.run([sys.executable, str(S / "build_profile.py"), str(ap), "-o", str(out), "--force"], capture_output=True, text=True)
        return r, (yaml.safe_load(out.read_text(encoding="utf-8")) if r.returncode == 0 else None)


class Mirror(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r0, cls.p0 = build({})
        cls.r1, cls.p1 = build({"rule_provider_mirror": MIRROR})

    def test_urls_rewritten_paths_kept(self):
        self.assertEqual(self.r1.returncode, 0, self.r1.stderr)
        ext = {"mrs": "mrs", "yaml": "yaml", "text": "list"}
        for n, spec in self.p1["rule-providers"].items():
            self.assertEqual(spec["url"], f"{MIRROR}{n}.{ext[spec['format']]}")
            self.assertEqual(spec["path"], self.p0["rule-providers"][n]["path"])
        self.assertEqual(self.p1["rules"], self.p0["rules"])

    def test_default_is_upstream(self):
        for spec in self.p0["rule-providers"].values():
            self.assertTrue(spec["url"].startswith("https://raw.githubusercontent.com/"), spec["url"])

    def test_bad_mirror_rejected(self):
        for bad in ("http://cfg.example.net/rp/", "https://cfg.example.net/rp", "ftp://x/"):
            r, _ = build({"rule_provider_mirror": bad})
            self.assertNotEqual(r.returncode, 0, bad)

    def test_dns_split_by_rule_set_no_geodata(self):
        d = self.p0
        self.assertIs(d["geodata-mode"], False)
        self.assertEqual(list(d["dns"]["nameserver-policy"]), ["rule-set:routing-cn-domain,routing-private-domain"])
        for n in ("routing-cn-domain", "routing-private-domain"): self.assertIn(n, d["rule-providers"])
        self.assertFalse([r for r in d["rules"] if r.startswith(("GEOIP", "GEOSITE"))])
        self.assertEqual(d["rules"][-2:], ["RULE-SET,routing-cn-ip,DIRECT", d["rules"][-1]])
        self.assertTrue(d["rules"][-1].startswith("MATCH,"))
        self.assertTrue(d["dns"]["respect-rules"]); self.assertNotIn("fallback", d["dns"])


class MirrorDoctor(unittest.TestCase):
    NOW = 1792300000

    def run_check(self, status):
        out = []; r = doctor.Report(out.append)
        doctor.check_rp_mirror(r, MIRROR, fetch=lambda url, **kw: (200, {}, json.dumps(status), url), now=self.NOW)
        return r, "\n".join(out)

    def test_fresh(self):
        r, o = self.run_check({"last_ok": (self.NOW - 3600) * 1000, "pinned": 34, "sources": 34, "errors": [], "candidates": {}})
        self.assertEqual(r.fails, 0, o)

    def test_stale_and_held(self):
        r, o = self.run_check({"last_ok": (self.NOW - 3 * 86400) * 1000, "errors": ["claude: HTTP 503"],
                               "candidates": {"openai": {"at": (self.NOW - 8 * 86400) * 1000, "reason": "held"}}})
        self.assertEqual(r.fails, 1); self.assertIn("openai", o); self.assertIn("claude: HTTP 503", o)

    def test_unreachable(self):
        out = []; r = doctor.Report(out.append)
        doctor.check_rp_mirror(r, MIRROR, fetch=lambda url, **kw: (0, {}, "timeout", url), now=self.NOW)
        self.assertEqual(r.fails, 1)


if __name__ == "__main__":
    unittest.main()
