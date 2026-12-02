"""Platform / exit-region table (references/platform-regions.yaml): schema, name → country detection, selection
exclusion, check_invariants FAIL/WARN, doctor, JS mirror, and the informational-only rule for markets/exchanges.
Offline only."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S))
import platform_regions as PR  # noqa: E402

TABLE = ROOT / "references" / "platform-regions.yaml"
ANS = ROOT / "templates" / "answers.example.yaml"; VAL = ROOT / "templates" / "values.example.env"
D = yaml.safe_load(TABLE.read_text(encoding="utf-8"))
NODE = shutil.which("node")


def build(a):
    td = tempfile.mkdtemp(); ap = os.path.join(td, "a.yaml"); out = os.path.join(td, "p.yaml")
    Path(ap).write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
    r = subprocess.run([sys.executable, str(S / "build_profile.py"), ap, "--values", str(VAL), "-o", out], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return ap, out


def check(out, ap):
    return subprocess.run([sys.executable, str(S / "check_invariants.py"), out, str(VAL), "--answers", ap], capture_output=True, text=True)


def ans():
    return yaml.safe_load(ANS.read_text(encoding="utf-8"))


class Schema(unittest.TestCase):
    def test_groups_match_group_names_and_codes(self):
        G = ans()["group_names"]
        for k, g in D["groups"].items():
            self.assertIn(k, G, k); self.assertIn(g["severity"], ("fail", "warn"))
            for c in g["disallow"]: self.assertRegex(c, r"^[A-Z]{2}$"); self.assertIn(c, D["country_tokens"], c)
        self.assertEqual(D["baseline_disallow"], ["CN"])

    def test_hard_ai_lists(self):
        for k in ("residential", "chatgpt", "chatgpt_backup"):
            g = D["groups"][k]; self.assertEqual(g["severity"], "fail")
            self.assertTrue({"CN", "HK", "MO", "RU", "IR", "KP", "CU", "SY", "BY"} <= set(g["disallow"]), k)
        self.assertTrue({"HK", "IN", "CN"} <= set(D["groups"]["social"]["disallow"]))

    def test_every_entry_has_source_and_date(self):
        for sec in ("platforms", "informational"):
            for k, p in D[sec].items():
                self.assertEqual(str(p["checked"]), "2026-10-16", k)
                if p.get("verified") == "unverified": continue   # listed as unverified in the md, no source claimed
                self.assertTrue(str(p["source"]).startswith("https://"), k)
        self.assertEqual(str(D["checked"]), "2026-10-16")
        md = (ROOT / "references" / "platform-regions.md").read_text(encoding="utf-8")
        for sec in ("platforms", "informational"):
            for k, p in D[sec].items():
                if p.get("source"): self.assertIn(p["source"].split("?")[0], md, k)
        for g in D["groups"].values():
            for p in g.get("platforms") or []: self.assertIn(p, D["platforms"], p)

    def test_markets_and_exchanges_are_informational_only(self):
        """No routing group, module rule, answers key or Worker bundle entry may target prediction markets / exchanges."""
        names = {"polymarket", "binance", "okx", "bybit", "coinbase"}
        self.assertEqual(set(D["informational"]), names)
        self.assertFalse(names & set(D["groups"]))
        blob = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "modules").glob("*.yaml")) + ANS.read_text(encoding="utf-8")
        code = "\n".join(l.split("#", 1)[0] for l in blob.splitlines())   # comments may explain the exclusion
        self.assertFalse(re.search(r"(?i)polymarket|binance|okx|bybit|coinbase|backpack|jup\.ag|gmgn|photon", code))
        md = (ROOT / "references" / "platform-regions.md").read_text(encoding="utf-8")
        self.assertIn("遵守平台条款", md); self.assertIn("不提供", md)


class Scanner(unittest.TestCase):
    def test_source_url_slugs_pass_but_keys_still_hit(self):
        import base64, secrets
        d = Path(tempfile.mkdtemp()); key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
        (d / "a.md").write_text("https://example.org/news/tiktok-denies-india-comeback-after-reports-of-x\nrisk-compliance-disclosure-page\n", encoding="utf-8")
        r = subprocess.run(["bash", str(S / "secretscan.sh"), str(d)], capture_output=True, text=True); self.assertNotRegex(r.stdout, r"(?m)^HIT")
        (d / "b.txt").write_text(f"k: {key}\n" + "sk" + "-abcdefghijklmnopqrstu\n", encoding="utf-8")
        r = subprocess.run(["bash", str(S / "secretscan.sh"), str(d)], capture_output=True, text=True)
        self.assertIn("HIT [token]", r.stdout); self.assertIn("HIT [reality-key?]", r.stdout)


class Detect(unittest.TestCase):
    CASES = {"🇭🇰 香港 01": {"HK"}, "SG01": {"SG"}, "AWSJP-1": set(), "美国一区 02": {"US"}, "🇺🇸 HK中转·美国出口": {"US"},
             "香港 | 大陆中转": {"HK"}, "美国 CN2 GIA": {"US"}, "relay-hk us-1": {"US"}, "Japan落地": {"JP"}, "回国 上海": {"CN"},
             "🇮🇳 India 1": {"IN"}, "Dubai-01": {"AE"}, "trojan-sg": {"SG"}, "macOS test": set()}
    def test_node_names(self):
        for n, want in self.CASES.items(): self.assertEqual(PR.countries(n, node=True), want, n)

    def test_pool_filter_minus_exclude(self):
        self.assertEqual(PR.pool_countries({"filter": "新加坡|日本|美国|台湾", "exclude-filter": "香港"}), {"SG", "JP", "US", "TW"})
        self.assertEqual(PR.pool_countries({"filter": "香港|日本", "exclude-filter": "香港"}), {"JP"})
        self.assertIsNone(PR.pool_countries({"use": ["A"]}))

    def test_allowed_nodes_excludes_disallowed(self):
        self.assertEqual(PR.allowed_nodes("chatgpt", ["🇭🇰 HK-VPS", "🇯🇵 JP-VPS", "🇺🇸 US-VPS"]), ["🇯🇵 JP-VPS", "🇺🇸 US-VPS"])
        self.assertEqual(PR.allowed_nodes("social", ["印度-1", "台湾-1"]), ["台湾-1"])
        self.assertEqual(PR.allowed_nodes("media", ["香港-1"]), ["香港-1"])   # streaming may use HK


class Select(unittest.TestCase):
    def test_desired_skips_hk_chatgpt_node(self):
        import select_nodes as SN
        a = ans(); a["nodes"].insert(1, {"name": "🇭🇰 HK-VPS·ChatGPT", "protocol": "vless-reality", "env": "HKV", "role": "chatgpt"})
        got = dict(SN.desired(a)); self.assertEqual(got[a["group_names"]["chatgpt"]], "🇺🇸 US-VPS·Reality")
        self.assertEqual(got[a["group_names"]["residential"]], "🇺🇸 US-住宅·VPS链")

    def test_plan_warns_on_live_disallowed_exit(self):
        import io, contextlib, select_nodes as SN
        G = ans()["group_names"]
        px = {G["social"]: {"all": ["🇺🇸 美国·稳定", "🇭🇰 香港"], "now": "🇭🇰 香港"},
              "🇭🇰 香港": {"all": ["香港 01"], "now": "香港 01"}, "香港 01": {},
              G["residential"]: {"all": ["🇺🇸 HK中转·美国出口"], "now": "🇺🇸 HK中转·美国出口"}}
        w = SN.region_warnings(px, G, known={"🇺🇸 HK中转·美国出口"})
        self.assertEqual(w, [(G["social"], "香港 01", ["HK"])])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): SN.plan(lambda m, p, b=None: (200, {"proxies": px}), [], G)
        self.assertIn("[WARN]", buf.getvalue()); self.assertIn("香港 01", buf.getvalue())


class Invariants(unittest.TestCase):
    def test_example_profile_clean(self):
        ap, out = build(ans()); r = check(out, ap)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertNotIn("platform-regions", r.stdout)

    def test_hk_pool_in_social_warns(self):
        a = ans(); a["categories"]["social"] = ["us", "hk"]; a["constraints"]["tiktok_forbidden_filters"] = ["日本一区"]
        ap, out = build(a); r = check(out, ap)
        self.assertIn("WARN  platform-regions: '🌐 社媒电商' can reach pool '🇭🇰 香港' that exits in HK", r.stdout)

    def test_ru_in_chatgpt_backup_fails(self):
        a = ans(); a["chatgpt_backup"]["filter"] = "新加坡|俄罗斯"
        ap, out = build(a); r = check(out, ap)
        self.assertEqual(r.returncode, 1); self.assertIn("FAIL  platform-regions:", r.stdout); self.assertIn("exits in RU", r.stdout)

    def test_telecom_uae_warns_and_cli(self):
        a = ans(); a["pools"].append({"key": "ae", "name": "🇦🇪 阿联酋", "filter": "阿联酋|迪拜"}); a["categories"]["telecom"] = ["sg", "ae"]
        ap, out = build(a); r = check(out, ap)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertIn("exits in AE", r.stdout)
        c = subprocess.run([sys.executable, str(S / "platform_regions.py"), "check", out, "--answers", ap], capture_output=True, text=True)
        self.assertEqual(c.returncode, 0); self.assertIn("exits in AE", c.stdout)


def crypto_ans():
    a = ans(); a["modules"]["crypto"] = True; return a


def first(out, host):
    from routing_sim import first_match
    d = yaml.safe_load(Path(out).read_text(encoding="utf-8")); return first_match(d["rules"], host)["target"]


class Crypto(unittest.TestCase):
    """₿ 加密: non-custodial tooling only, never HK/CN, exchanges / Polymarket / CN-excluding frontends never routed."""
    def test_group_built_clean_and_defaults_to_jp(self):
        a = crypto_ans(); ap, out = build(a); r = check(out, ap)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertNotIn("platform-regions", r.stdout)
        d = yaml.safe_load(Path(out).read_text(encoding="utf-8")); g = {x["name"]: x for x in d["proxy-groups"]}
        self.assertEqual(g["₿ 加密"]["proxies"], ["🇯🇵 日本·稳定", "🇸🇬 新加坡·稳定", "🇹🇼 台湾·稳定"])
        G = a["group_names"]
        for h in ("phantom.app", "api.phantom.app", "mainnet.helius-rpc.com", "api.mainnet-beta.solana.com", "solscan.io",
                  "etherscan.io", "raydium.io", "pump.fun", "dexscreener.com", "api.coingecko.com", "defillama.com", "mainnet.infura.io"):
            self.assertEqual(first(out, h), G["crypto"], h)
        for h in PR.not_routed_hosts(): self.assertNotIn(first(out, h), (G["crypto"], G["residential"], G["chatgpt"]), h)
        self.assertEqual(first(out, "gemini.com"), G["proxy"]); self.assertEqual(first(out, "gemini.google.com"), G["residential"])

    def test_off_by_default(self):
        ap, out = build(ans()); self.assertNotIn("₿ 加密", Path(out).read_text(encoding="utf-8"))

    def test_hk_exit_fails_us_exit_warns(self):
        a = crypto_ans(); a["categories"]["crypto"] = ["jp", "hk"]; ap, out = build(a); r = check(out, ap)
        self.assertEqual(r.returncode, 1); self.assertIn("FAIL  platform-regions: '₿ 加密' can reach pool '🇭🇰 香港' that exits in HK", r.stdout)
        a = crypto_ans(); a["categories"]["crypto"] = ["jp", "us"]; ap, out = build(a); r = check(out, ap)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertIn("WARN  platform-regions: '₿ 加密' can reach pool '🇺🇸 美国·稳定' that exits in US", r.stdout)

    def test_routing_an_exchange_or_cn_excluding_frontend_fails(self):
        for rule in ("DOMAIN-SUFFIX,jup.ag,{{crypto}}", "DOMAIN-SUFFIX,polymarket.com,{{residential}}", "DOMAIN-KEYWORD,okx,{{crypto}}"):
            a = crypto_ans(); a["custom_rules"] = {"hard_top": [rule]}; ap, out = build(a); r = check(out, ap)
            self.assertEqual(r.returncode, 1, rule); self.assertIn("FAIL  not-routed host", r.stdout)

    def test_missing_group_name_is_a_clear_error(self):
        a = crypto_ans(); del a["group_names"]["crypto"]
        td = tempfile.mkdtemp(); ap = os.path.join(td, "a.yaml"); Path(ap).write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
        r = subprocess.run([sys.executable, str(S / "build_profile.py"), ap, "-o", os.path.join(td, "p.yaml")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("group_names.crypto", r.stderr)


class Regroup(unittest.TestCase):
    """Audit moves: Signal → 通讯, cloud consoles → 开发者 ahead of rg-amazon, cloud AI APIs stay on 住宅, ecommerce → 社媒电商."""
    def test_moves(self):
        a = ans(); G = a["group_names"]; ap, out = build(a)
        want = {"signal.org": "telecom", "updates.signal.org": "telecom", "console.aws.amazon.com": "dev", "s3.amazonaws.com": "dev",
                "portal.azure.com": "dev", "cloud.digitalocean.com": "dev", "gitlab.com": "dev", "crates.io": "dev",
                "admin.shopify.com": "social", "x.myshopify.com": "social", "www.ebay.com": "social", "i.pinimg.com": "social",
                "www.crunchyroll.com": "media", "bedrock-runtime.us-east-1.amazonaws.com": "residential",
                "x.openai.azure.com": "residential", "us-central1-aiplatform.googleapis.com": "residential",
                "checkout.paddle.com": "residential", "www.linkedin.com": "residential", "web.whatsapp.com": "social"}
        for h, k in want.items(): self.assertEqual(first(out, h), G[k], h)
        self.assertNotIn("DOMAIN-SUFFIX,signal.org," + G["proxy"], Path(out).read_text(encoding="utf-8"))
        rules = yaml.safe_load(Path(out).read_text(encoding="utf-8"))["rules"]
        az = rules.index("DOMAIN-SUFFIX,openai.azure.com," + G["residential"]); oa = rules.index("RULE-SET,openai," + G["chatgpt"])
        self.assertLess(az, oa)   # RULE-SET,openai has DOMAIN-KEYWORD,openai → Azure OpenAI must match first


class Doctor(unittest.TestCase):
    def test_chatgpt_exit_in_unsupported_country_fails(self):
        import argparse, doctor
        T = {("proxy", "https://chatgpt.com/cdn-cgi/trace"): (200, {}, "ip=198.51.100.20\nloc=VE\n", ""),
             ("proxy", "https://www.tiktok.com/explore"): (200, {}, '{"region":"IN"}', "")}
        f = lambda url, proxy=None, **kw: T.get(("proxy" if proxy else "x", url)) or (0, {}, "", url)  # noqa: E731
        lines = []
        a = argparse.Namespace(include_residential=False, proxy="http://127.0.0.1:7890", profile=None, client_config=None, res_group="🏠 美国住宅")
        doctor.run(a, env={}, fetch=f, out=lines.append); txt = "\n".join(lines)
        self.assertIn("[FAIL] ChatGPT exits in VE", txt); self.assertIn("[WARN] TikTok sees region IN", txt)


@unittest.skipUnless(NODE, "node not installed")
class JSMirror(unittest.TestCase):
    def test_worker_check_matches_python(self):
        wd = Path(tempfile.mkdtemp()); shutil.copy(ROOT / "worker" / "src" / "builder.js", wd / "builder.js")  # never write into the skill tree
        subprocess.run([sys.executable, str(ROOT / "worker" / "gen_bundle.py"), str(ROOT), str(wd / "bundle.js")], check=True, capture_output=True)
        a = ans(); a["categories"]["social"] = ["us", "hk"]; a["chatgpt_backup"]["filter"] = "新加坡|俄罗斯"
        ap, out = build(a)
        py_lines = sorted(l.split("  ", 1)[1] for l in check(out, ap).stdout.splitlines() if "platform-regions" in l)
        td = tempfile.mkdtemp(); aj = os.path.join(td, "a.json"); vj = os.path.join(td, "v.json")
        Path(aj).write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        from render_profile import load_env
        Path(vj).write_text(json.dumps(load_env(str(VAL))), encoding="utf-8")
        js = ("import('%s').then(m=>{const fs=require('fs');const r=m.renderProfile(JSON.parse(fs.readFileSync(process.argv[1])),"
              "JSON.parse(fs.readFileSync(process.argv[2])));console.log(JSON.stringify([...r.report.fails,...r.report.warns]"
              ".filter(x=>x.startsWith('platform-regions'))))})") % (wd / "builder.js").as_uri()
        r = subprocess.run([NODE, "-e", js, aj, vj], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(json.loads(r.stdout)), py_lines)
        self.assertTrue(py_lines)

    def test_worker_crypto_and_not_routed_match_python(self):
        wd = Path(tempfile.mkdtemp()); shutil.copy(ROOT / "worker" / "src" / "builder.js", wd / "builder.js")
        subprocess.run([sys.executable, str(ROOT / "worker" / "gen_bundle.py"), str(ROOT), str(wd / "bundle.js")], check=True, capture_output=True)
        a = crypto_ans(); a["categories"]["crypto"] = ["jp", "hk"]; a["custom_rules"] = {"hard_top": ["DOMAIN-SUFFIX,jup.ag,{{crypto}}"]}
        ap, out = build(a); py = check(out, ap).stdout
        td = tempfile.mkdtemp(); aj = os.path.join(td, "a.json"); vj = os.path.join(td, "v.json")
        Path(aj).write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        from render_profile import load_env
        Path(vj).write_text(json.dumps(load_env(str(VAL))), encoding="utf-8")
        js = ("import('%s').then(m=>{const fs=require('fs');const r=m.renderProfile(JSON.parse(fs.readFileSync(process.argv[1])),"
              "JSON.parse(fs.readFileSync(process.argv[2])));console.log(JSON.stringify({fails:r.report.fails,yaml:r.yaml}))})") % (wd / "builder.js").as_uri()
        r = subprocess.run([NODE, "-e", js, aj, vj], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads(r.stdout)
        self.assertEqual(res["yaml"], Path(out).read_text(encoding="utf-8"))   # byte-identical with crypto on
        self.assertTrue(any(f.startswith("not-routed host jup.ag") for f in res["fails"])); self.assertIn("not-routed host jup.ag", py)
        self.assertTrue(any("'₿ 加密' can reach pool '🇭🇰 香港' that exits in HK" in f for f in res["fails"]))


if __name__ == "__main__":
    unittest.main()
