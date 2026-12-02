"""v2026.10.17.2: geosite openai/anthropic lists, shared SaaS -> residential, Arkose -> ChatGPT, QUIC by rule set,
empty-fallback: REJECT, no-resolve on IP rule sets, real rule-set snapshots in routing_sim, dead-rule cleanup.
Offline: trimmed real snapshots live in fixtures/rulesets (see its README)."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S)); sys.path.insert(0, str(HERE))
from routing_sim import first_match, probes_for
import ruleset_snapshot as RS
from test_direct_apps import build

FX = HERE / "fixtures" / "rulesets"


class Rulesets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.p = build()
        G = cls.a["group_names"]; cls.RES, cls.CHAT, cls.G = G["residential"], G["chatgpt"], G
        cls.rules = cls.p["rules"]; cls.rp = cls.p["rule-providers"]
        cls.PF = RS.provider_files(FX)
        cls.cat = yaml.safe_load((ROOT / "references" / "ai-services.yaml").read_text(encoding="utf-8"))

    def fm(self, h): return first_match(self.rules, h, self.PF)

    def test_providers_are_geosite(self):
        self.assertTrue(self.rp["openai"]["url"].endswith("/geo/geosite/openai.mrs"))
        self.assertEqual((self.rp["openai"]["behavior"], self.rp["openai"]["format"]), ("domain", "mrs"))
        self.assertTrue(self.rp["claude"]["url"].endswith("/geo/geosite/anthropic.mrs"))
        self.assertEqual(self.rp["claude"]["path"], "./rule-providers/claude.mrs")  # new path: never parse the old yaml cache as mrs
        txt = yaml.safe_dump(self.p, allow_unicode=True)
        self.assertNotIn("blackmatrix7", txt); self.assertNotIn("IP-ASN", txt)

    def test_every_group_has_empty_fallback_reject(self):
        for g in self.p["proxy-groups"]:
            self.assertEqual(g.get("empty-fallback"), "REJECT", g["name"])

    def test_empty_fallback_missing_fails(self):
        from test_skill import check, run, T, V
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "p.yaml")
            self.assertEqual(run(str(S / "render_profile.py"), T, V, "-o", out).returncode, 0)
            self.assertEqual(check(out).returncode, 0, check(out).stdout)
            s = Path(out).read_text(encoding="utf-8")
            bad = s.replace(f"- name: {self.RES}\n  type: select\n  empty-fallback: REJECT\n", f"- name: {self.RES}\n  type: select\n", 1)
            self.assertNotEqual(bad, s)
            Path(out).write_text(bad, encoding="utf-8")
            c = check(out)
            self.assertEqual(c.returncode, 1, c.stdout); self.assertIn("empty-fallback", c.stdout)

    def test_ip_rule_sets_no_resolve(self):
        last = max(i for i, r in enumerate(self.rules) if not r.startswith("MATCH"))
        for i, r in enumerate(self.rules):
            p = r.split(",")
            if p[0] == "RULE-SET" and i != last and self.rp.get(p[1], {}).get("behavior") in ("ipcidr", "classical"):
                self.assertIn("no-resolve", p[3:], r)

    def test_quic_by_rule_set(self):
        for rs in ("claude", "routing-ai-global"):
            self.assertIn(f"AND,((NETWORK,UDP),(DST-PORT,443),(RULE-SET,{rs})),REJECT", self.rules)
        g = self.rules.index("AND,((NETWORK,UDP),(DST-PORT,443),(RULE-SET,rg-google)),REJECT")
        self.assertTrue(self.rules[g + 1].startswith("RULE-SET,rg-google,"))
        yt = next(i for i, r in enumerate(self.rules) if r.startswith("RULE-SET,rg-youtube,"))
        self.assertLess(yt, g, "YouTube must keep QUIC: rg-youtube before the Google QUIC reject")
        # ChatGPT keeps its domain-level QUIC rejects (current behaviour)
        self.assertIn("AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,chatgpt.com)),REJECT", self.rules)

    def test_chatgpt_login_and_arkose(self):
        for h in ("chatgpt.com", "auth.openai.com", "auth0.openai.com", "tcr9i.chat.openai.com", "cdn.oaistatic.com",
                  "files.oaiusercontent.com", "sora.com", "openai-api.arkoselabs.com", "client-api.arkoselabs.com",
                  "chat.com", "ab.chatgpt.com", "oaistatsig.com"):
            self.assertEqual(self.fm(h)["target"], self.CHAT, h)
        oa = next(i for i, r in enumerate(self.rules) if r.startswith("RULE-SET,openai,"))
        for d in ("openai-api.arkoselabs.com", "client-api.arkoselabs.com"):
            self.assertLess(self.rules.index(f"DOMAIN,{d},{self.CHAT}"), oa)

    def test_shared_saas_residential(self):
        for h in ("o33249.ingest.sentry.io", "browser-intake-datadoghq.com", "events.statsigapi.net", "api.statsig.com",
                  "static.cloudflareinsights.com", "widget.intercom.io", "js.intercomcdn.com", "cdn.auth0.com",
                  "api.segment.io", "app.launchdarkly.com", "featuregates.org", "x.algolia.net", "identrust.com"):
            self.assertEqual(self.fm(h)["target"], self.RES, h)
        oa = next(i for i, r in enumerate(self.rules) if r.startswith("RULE-SET,openai,"))
        self.assertLess(self.rules.index(f"DOMAIN-SUFFIX,sentry.io,{self.RES}"), oa)

    def test_claude_and_ai_exits(self):
        for h in ("claude.ai", "api.anthropic.com", "claude.dev", "claudemcpclient.com", "x.claudemcpcontent.com",
                  "clau.de", "servd-anthropic-website.b-cdn.net", "cdn.usefathom.com"):
            self.assertEqual(self.fm(h)["target"], self.RES, h)
        for svc in self.cat["services"]:
            want = self.RES if svc["exit"] == "residential" else self.CHAT
            for h in probes_for(svc):
                self.assertEqual(self.fm(h)["target"], want, f"{svc['id']} {h}")

    def test_cn_vendor_choice(self):
        # foreign-hosted AI -> residential; China-hosted AI (incl. DeepSeek, v2026.10.17.3) stays DIRECT
        for h in ("z.ai", "chat.z.ai", "klingai.com", "hailuoai.com", "kimi.ai", "moonshot.ai"):
            self.assertEqual(self.fm(h)["target"], self.RES, h)
        for h in ("chat.deepseek.com", "api.deepseek.com", "kimi.com", "kimi.moonshot.cn", "qwen.ai", "minimaxi.com",
                  "dashscope.aliyuncs.com"):
            self.assertEqual(self.fm(h)["target"], "DIRECT", h)

    def test_no_dead_rules_to_strict_groups(self):
        dead = [(i, r, pr) for i, r, j, pr, same in RS.shadowed(self.rules, self.PF)
                if not same and r.split(",")[2] in (self.RES, self.CHAT)]
        self.assertEqual(dead, [])

    def test_base_tail_has_no_cn_duplicates(self):
        base = yaml.safe_load((ROOT / "modules" / "base.yaml").read_text(encoding="utf-8"))
        tail = base["rules"]["tail"]
        for d in ("qq.com", "baidu.com", "bilibili.com", "taobao.com", "163.com"):
            self.assertNotIn(f"DOMAIN-SUFFIX,{d},DIRECT", tail)
        self.assertEqual(len(tail), len(set(tail)))

    def test_snapshot_from_dir_and_shadow(self):
        with tempfile.TemporaryDirectory() as t:
            raw = Path(t, "raw"); raw.mkdir()
            Path(raw, "cls.yaml").write_text("payload:\n  - DOMAIN-SUFFIX,a.com\n  - IP-CIDR,192.0.2.0/24,no-resolve\n", encoding="utf-8")
            Path(raw, "txt.list").write_text("# c\nDOMAIN,b.com\n", encoding="utf-8")
            prov = {"cls": {"type": "http", "behavior": "classical", "format": "yaml", "url": "https://x/cls.yaml"},
                    "txt": {"type": "http", "behavior": "classical", "format": "text", "url": "https://x/txt.list"}}
            man, errs = RS.snapshot(prov, Path(t, "snap"), from_dir=raw, out=lambda *_: None)
            self.assertEqual(errs, []); self.assertEqual(man["cls"]["entries"], 2)
            pf = RS.provider_files(Path(t, "snap"))
            rules = ["RULE-SET,cls,P", "DOMAIN-SUFFIX,a.com,Q", "DOMAIN,b.com,R", "RULE-SET,txt,R", "MATCH,P"]
            self.assertEqual(first_match(rules, "x.a.com", pf)["target"], "P")
            sh = RS.shadowed(rules, pf)
            self.assertEqual([(i, same) for i, _, _, _, same in sh], [(1, False)])

    @unittest.skipUnless(os.environ.get("MIHOMO_BIN") or shutil.which("mihomo"), "needs a mihomo binary")
    def test_snapshot_converts_mrs(self):
        binary = os.environ.get("MIHOMO_BIN") or shutil.which("mihomo")
        lines = RS.convert_mrs(binary, "domain", (FX / "anthropic.mrs").read_bytes())
        self.assertIn("+.claude.ai", lines); self.assertIn("+.claude.dev", lines)


if __name__ == "__main__":
    unittest.main()
