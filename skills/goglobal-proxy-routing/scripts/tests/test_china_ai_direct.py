"""Design decision (user, 2026-10-17, v2026.10.17.3): China-hosted AI stays DIRECT.
DeepSeek, Kimi CN, Qwen CN, Doubao and Zhipu bigmodel/chatglm run on mainland servers (OpenCode uses the DeepSeek CN
endpoint), so they must never be pulled onto the residential / ChatGPT / any proxy group again. z.ai (Zhipu
international, Singapore-hosted) and Kimi international stay residential. Source of truth:
references/platform-regions.yaml china_hosted_ai; enforced in modules/ai.yaml slot ai."""
import sys, unittest
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S)); sys.path.insert(0, str(HERE))
from routing_sim import first_match
import ruleset_snapshot as RS
from test_direct_apps import build

FX = HERE / "fixtures" / "rulesets"
PR = yaml.safe_load((ROOT / "references" / "platform-regions.yaml").read_text(encoding="utf-8"))
CHA = PR["china_hosted_ai"]
DOMAINS = [d for v in CHA["vendors"].values() for d in v]
SUBHOSTS = ["api.deepseek.com", "chat.deepseek.com", "platform.deepseek.com", "cdn.deepseek.com", "x.deepseeksvc.com",
            "kimi.moonshot.cn", "platform.moonshot.cn", "open.bigmodel.cn", "chatglm.cn", "www.doubao.com",
            "tongyi.aliyun.com", "www.qianwen.com"]


class ChinaHostedAIDirect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.p = build()
        G = cls.a["group_names"]; cls.RES, cls.CHAT = G["residential"], G["chatgpt"]
        cls.rules = cls.p["rules"]; cls.PF = RS.provider_files(FX)
        cls.ai = yaml.safe_load((ROOT / "modules" / "ai.yaml").read_text(encoding="utf-8"))
        cls.cat = yaml.safe_load((ROOT / "references" / "ai-services.yaml").read_text(encoding="utf-8"))

    def fm(self, h): return first_match(self.rules, h, self.PF)

    def test_table_is_direct_and_covers_deepseek(self):
        self.assertEqual(CHA["exit"], "DIRECT")
        for d in ("deepseek.com", "deepseeksvc.com", "kimi.com", "moonshot.cn", "bigmodel.cn", "doubao.com"):
            self.assertIn(d, DOMAINS)
        self.assertIn("z.ai", CHA["international_residential"]); self.assertNotIn("z.ai", DOMAINS)

    def test_ai_module_has_explicit_direct_lines_in_sync(self):
        lines = [r for r in self.ai["rules"]["ai"] if r.endswith(",DIRECT")]
        got = sorted(r.split(",")[1] for r in lines)
        self.assertEqual(got, sorted(DOMAINS), "modules/ai.yaml slot ai and platform-regions.yaml china_hosted_ai drifted")
        for r in lines: self.assertTrue(r.startswith("DOMAIN-SUFFIX,"), r)

    def test_rendered_rules_direct_before_catalog(self):
        for d in DOMAINS:
            r = f"DOMAIN-SUFFIX,{d},DIRECT"
            self.assertIn(r, self.rules)
            for t in (self.RES, self.CHAT):
                bad = f"DOMAIN-SUFFIX,{d},{t}"
                if bad in self.rules: self.assertLess(self.rules.index(r), self.rules.index(bad), d)

    def test_every_host_matches_direct(self):
        for h in DOMAINS + SUBHOSTS:
            self.assertEqual(self.fm(h)["target"], "DIRECT", h)

    def test_international_stays_residential(self):
        for h in ("z.ai", "api.z.ai", "chat.z.ai", "kimi.ai", "moonshot.ai"):
            self.assertEqual(self.fm(h)["target"], self.RES, h)

    def test_catalog_has_no_china_hosted_ai(self):
        for svc in self.cat["services"]:
            for k in ("domain", "domain_suffix", "probe"):
                for d in svc.get(k) or []:
                    for c in DOMAINS:
                        self.assertFalse(d == c or d.endswith("." + c), f"{svc['id']}: {d} is China-hosted AI (must stay DIRECT)")


if __name__ == "__main__":
    unittest.main()
