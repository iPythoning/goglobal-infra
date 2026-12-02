"""direct-apps module: P2P / remote-desktop / meeting apps go DIRECT without ever shadowing AI, residential,
LinkedIn or payment rules. Offline: builds profiles from templates/answers.example.yaml and simulates first match."""
import copy, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S))
from routing_sim import first_match, probes_for

MOD = ROOT / "modules" / "direct-apps.yaml"
EXAMPLE = ROOT / "templates" / "answers.example.yaml"
EQ = Path("/workspace/cfg-hub/eqcheck")  # optional local copies of rule-sets; tests do not depend on them


def build(modules_patch=None):
    a = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    a["modules"].update(modules_patch or {})
    with tempfile.TemporaryDirectory() as t:
        ap, out = Path(t) / "a.yaml", Path(t) / "p.yaml"
        ap.write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
        r = subprocess.run([sys.executable, str(S / "build_profile.py"), str(ap), "-o", str(out), "--force"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr + r.stdout
        return a, yaml.safe_load(out.read_text(encoding="utf-8"))


class DirectApps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = yaml.safe_load(MOD.read_text(encoding="utf-8"))
        cls.block = cls.m["rules"]["platform_a"]
        cls.a, cls.on = build()
        rs = cls.on["rules"]; cls.start = rs.index(cls.block[0]); cls.end = cls.start + len(cls.block) - 1
        cls.off_a, cls.off = build({"direct-apps": False})
        G = cls.a["group_names"]; cls.RES, cls.CHAT = G["residential"], G["chatgpt"]
        cls.cat = yaml.safe_load((ROOT / "references" / "ai-services.yaml").read_text(encoding="utf-8"))

    def test_module_shape(self):
        self.assertEqual(self.m["id"], "direct-apps")
        self.assertTrue(self.m["default_enabled"])
        self.assertEqual(set(self.m["rules"]), {"platform_a"}, "direct-apps only contributes to platform_a")
        for r in self.block:
            p = r.split(",")
            self.assertIn(p[0], ("PROCESS-NAME", "DOMAIN-SUFFIX"), r)
            self.assertEqual((len(p), p[-1]), (3, "DIRECT"), r)
        self.assertEqual(len(self.block), len(set(r.lower() for r in self.block)), "duplicate rule (PROCESS-NAME is case-insensitive)")
        procs = {r.split(",")[1] for r in self.block if r.startswith("PROCESS-NAME")}
        for must in ("UURemote", "UURemoteDaemon", "ToDesk", "SunloginClient", "TencentMeeting", "tailscaled", "zerotier-one", "DingTalk", "WXWork.exe"):
            self.assertIn(must, procs)
        self.assertFalse({p for p in procs if p.lower().startswith("steam")}, "no Steam process rule (it would also route store/community)")

    def test_position_after_every_ai_residential_linkedin_rule(self):
        rules = self.on["rules"]
        start, end = self.start, self.end
        self.assertEqual(rules[start:end + 1], self.block, "block is contiguous and in module order")
        strict = [i for i, r in enumerate(rules) if not r.startswith("AND,") and (r.endswith("," + self.RES) or r.endswith("," + self.CHAT) or "linkedin" in r.lower())]
        self.assertLess(max(strict), start, f"strict rule after direct-apps: {rules[max(strict)]}")
        broad = next(i for i, r in enumerate(rules) if re.match(r"(RULE-SET,routing-cn-domain|GEOIP,CN|MATCH)", r))
        self.assertLess(end, broad)
        social = next(i for i, r in enumerate(rules) if "rg-tiktok" in r)
        self.assertLess(end, social, "domain rules of the airport groups come after direct-apps")

    def test_strict_rules_unchanged(self):
        rs = self.on["rules"]
        self.assertEqual(rs[:self.start] + rs[self.end + 1:], self.off["rules"], "enabling direct-apps only inserts its own block")

    def test_ai_catalog_and_claude_first_match_unchanged(self):
        hosts = {"claude.ai", "api.anthropic.com", "claude.com", "console.anthropic.com", "www.linkedin.com", "chatgpt.com", "api.openai.com",
                 "gemini.google.com", "accounts.google.com", "www.paypal.com", "wise.com", "checkcc.org"}
        for svc in self.cat["services"]: hosts.update(probes_for(svc))
        for h in sorted(hosts):
            with self.subTest(h):
                a, b = first_match(self.on["rules"], h), first_match(self.off["rules"], h)
                self.assertEqual(a["target"], b["target"])
                self.assertNotEqual(a["target"], "DIRECT") if b["target"] != "DIRECT" else None
        for h in ("claude.ai", "api.anthropic.com", "claude.com", "www.linkedin.com"):
            self.assertEqual(first_match(self.on["rules"], h)["target"], self.RES, h)

    def test_domains_do_not_overlap_foreign_groups(self):
        mine = [r.split(",")[1].lower() for r in self.block if r.startswith("DOMAIN-SUFFIX")]
        for r in self.off["rules"]:
            p = r.split(",")
            if p[0] not in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD") or len(p) < 3 or p[2] == "DIRECT": continue
            v = p[1].lower()
            for d in mine:
                with self.subTest(rule=r, domain=d):
                    if p[0] == "DOMAIN-KEYWORD": self.assertNotIn(v, d)
                    else: self.assertFalse(d == v or d.endswith("." + v) or v.endswith("." + d))
        for svc in self.cat["services"]:
            for h in probes_for(svc):
                for d in mine: self.assertFalse(h == d or h.endswith("." + d), f"{h} (AI {svc.get('id')}) under direct domain {d}")
        for name in ("rg-google", "rg-microsoft", "rg-github", "rg-amazon", "rg-youtube", "ai", "openai", "claude", "routing-ai-global"):
            f = EQ / f"{name}.txt"
            if not f.exists(): continue
            for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                v = line.strip().lstrip("+.").split(",")[-1].strip().lower()
                if not v or v.startswith("#"): continue
                for d in mine: self.assertFalse(v == d or v.endswith("." + d), f"{name}: {v} is under direct domain {d}")

    def test_base_settings_process_mode_and_fake_ip_filter(self):
        on = self.on
        self.assertEqual(on.get("find-process-mode"), "always")
        f = on["dns"]["fake-ip-filter"]
        for keep in ("+.stun.*.*", "+.stun.*.*.*", "+.stun.*.*.*.*", "stun.l.google.com"): self.assertIn(keep, f)
        for add in ("+.gameviewer.cn", "+.oray.com", "+.todesk.com", "+.uuyc.163.com"): self.assertIn(add, f)

    def test_disabled_module_has_no_process_rules(self):
        self.assertFalse([r for r in self.off["rules"] if r.startswith("PROCESS-NAME")])

    def test_docs(self):
        ts = (ROOT / "references" / "troubleshooting.md").read_text(encoding="utf-8")
        for s in ("direct-apps", "不使用代理", "PROCESS-NAME", "查找进程"): self.assertIn(s, ts)
        self.assertIn("direct-apps", (ROOT / "modules" / "README.md").read_text(encoding="utf-8"))
        self.assertIn("direct-apps", (ROOT / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
