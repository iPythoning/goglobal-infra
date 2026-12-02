import os, stat, subprocess, sys, tempfile, unittest
import yaml
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
T = os.path.join(ROOT, "templates", "profile.template.yaml"); V = os.path.join(ROOT, "templates", "values.example.env")
A = os.path.join(ROOT, "templates", "answers.example.yaml"); S = os.path.join(ROOT, "scripts")
G = yaml.safe_load(open(A, encoding="utf-8"))["group_names"]
RES, CHAT, SOCIAL = G["residential"], G["chatgpt"], G["social"]
def run(*args): return subprocess.run([sys.executable, *args], capture_output=True, text=True)
def check(p, *extra): return run(os.path.join(S, "check_invariants.py"), p, V, *extra)

class T1(unittest.TestCase):
    def render(self, values=V):
        d = tempfile.mkdtemp(); out = os.path.join(d, "p.yaml")
        return run(os.path.join(S, "render_profile.py"), T, values, "-o", out), out
    def build(self, answers):
        d = tempfile.mkdtemp(); ap = os.path.join(d, "a.yaml"); out = os.path.join(d, "p.yaml")
        yaml.safe_dump(answers, open(ap, "w", encoding="utf-8"), allow_unicode=True)
        return run(os.path.join(S, "build_profile.py"), ap, "--values", V, "-o", out), out, ap
    def ans(self): return yaml.safe_load(open(A, encoding="utf-8"))
    def test_render_and_invariants_pass(self):
        r, out = self.render(); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("${", open(out).read())
        c = check(out); self.assertEqual(c.returncode, 0, c.stdout)
    def test_template_is_build_output(self):
        d = tempfile.mkdtemp(); out = os.path.join(d, "t.yaml")
        r = run(os.path.join(S, "build_profile.py"), A, "-o", out); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(open(out).read(), open(T).read(), "templates/profile.template.yaml is stale: rebuild it")
    def test_layout_and_hidden_pools(self):
        r, out = self.render(); d = yaml.safe_load(open(out))
        gs = {g["name"]: g for g in d["proxy-groups"]}
        self.assertEqual(gs[RES]["type"], "select")
        for g in gs.values():
            if g["type"] in ("url-test", "fallback") and g["name"] != CHAT: self.assertTrue(g.get("hidden"), g["name"])  # 🤖 ChatGPT: visible fallback (v2026.10.17.4)
        self.assertTrue(all("#" + RES in ns for ns in d["dns"]["nameserver"]))
    def test_missing_value_fails(self):
        d = tempfile.mkdtemp(); v = os.path.join(d, "v.env")
        open(v, "w").write("".join(l for l in open(V) if not l.startswith("RESIDENTIAL_SOCKS5_PASS")))
        r, _ = self.render(v); self.assertEqual(r.returncode, 2)
    def test_airport_option_in_residential_fails(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace(f"- name: {RES}\n  type: select\n  empty-fallback: REJECT\n  proxies:\n", f"- name: {RES}\n  type: select\n  empty-fallback: REJECT\n  proxies:\n  - 🇺🇸 美国·稳定\n", 1)
        open(out, "w").write(s); c = check(out)
        self.assertEqual(c.returncode, 1); self.assertIn(RES, c.stdout)
    def test_tiktok_forbidden_exit_fails(self):
        r, out = self.render()
        for bad in ("🇭🇰 香港", "🇯🇵 日本·稳定", "♻️ 自动·亚洲"):
            s = open(out).read().replace(f"- name: {SOCIAL}\n  type: select\n  empty-fallback: REJECT\n  proxies:\n", f"- name: {SOCIAL}\n  type: select\n  empty-fallback: REJECT\n  proxies:\n  - {bad}\n", 1)
            p = out + ".x"; open(p, "w").write(s); c = check(p)
            self.assertEqual(c.returncode, 1, bad); self.assertIn("TikTok", c.stdout)
    def test_ai_dependency_on_auto_fails(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace(f"- DOMAIN-SUFFIX,accounts.google.com,{RES}\n", "- DOMAIN-SUFFIX,accounts.google.com,♻️ 自动·亚洲\n", 1)
        open(out, "w").write(s); c = check(out)
        self.assertEqual(c.returncode, 1); self.assertIn("accounts.google.com", c.stdout)
    def test_stripe_must_precede_openai(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace(f"- RULE-SET,rg-stripe,{RES}\n", "", 1); open(out, "w").write(s)
        c = check(out); self.assertEqual(c.returncode, 1); self.assertIn("rg-stripe", c.stdout)
    def test_platform_b_specific_sets_first(self):
        # rg-google contains YouTube hosts, rg-microsoft contains GitHub, rg-amazon some Twitch CDN: specific sets must win
        r, out = self.render(); rules = [x.split(",")[1] for x in yaml.safe_load(open(out))["rules"] if x.startswith("RULE-SET,")]
        for a, b in [("rg-youtube", "rg-google"), ("rg-twitch", "rg-amazon"), ("rg-github", "rg-microsoft")]:
            self.assertLess(rules.index(a), rules.index(b), (a, b))
    def test_custom_group_names(self):
        a = self.ans(); a["group_names"]["residential"] = "🏠 Residential-US"; a["group_names"]["social"] = "🌐 Social"
        r, out, ap = self.build(a); self.assertEqual(r.returncode, 0, r.stderr)
        txt = open(out).read(); self.assertIn("#🏠 Residential-US", txt); self.assertNotIn("🏠 美国住宅", txt)
        c = check(out, "--answers", ap); self.assertEqual(c.returncode, 0, c.stdout)
        c2 = check(out); self.assertNotEqual(c2.stdout.count("not in profile"), 0)  # default names do not match → warned
    def test_module_toggle(self):
        a = self.ans(); a["modules"].update(social=False, adblock=True, chatgpt=False)
        r, out, ap = self.build(a); self.assertEqual(r.returncode, 0, r.stderr)
        d = yaml.safe_load(open(out)); names = [g["name"] for g in d["proxy-groups"]]
        self.assertNotIn(SOCIAL, names); self.assertNotIn(CHAT, names); self.assertIn(G["adblock"], names)
        self.assertIn(f"DOMAIN-SUFFIX,chatgpt.com,{RES}", d["rules"])  # OpenAI falls back to residential
        self.assertIn("rg-ads", d["rule-providers"])
        c = check(out, "--answers", ap); self.assertEqual(c.returncode, 0, c.stdout)
    def test_ai_without_residential_refused(self):
        a = self.ans(); a["residential"]["enabled"] = False
        r, _, _ = self.build(a); self.assertNotEqual(r.returncode, 0); self.assertIn("residential", r.stderr + r.stdout)
    def test_assign_is_idempotent_and_reports_ok(self):
        r, out = self.render(); d = tempfile.mkdtemp(); o2 = os.path.join(d, "p2.yaml")
        c = run(os.path.join(S, "assign_ai_routes.py"), out, "--ai-members", "🇺🇸 US-住宅·VPS链,🇺🇸 HK中转·美国出口", "-o", o2)
        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
        self.assertEqual(open(o2).read().count(">>> ai-routes"), 1); self.assertEqual(open(o2).read().count(f"- name: {RES}\n"), 1)
    def test_assign_refuses_auto_member(self):
        r, out = self.render()
        c = run(os.path.join(S, "assign_ai_routes.py"), out, "--ai-members", "♻️ 自动·亚洲")
        self.assertNotEqual(c.returncode, 0)
    def test_wizard_recommendations(self):
        sys.path.insert(0, S); import setup_wizard as W
        seen = []
        ids = W.recommend("no_residential", ask=lambda p: "n", out=seen.append); self.assertEqual(ids[:2], ["webshare", "lisahost"])
        self.assertTrue(any("推广" in s for s in seen))                # disclosure shown
        self.assertEqual(W.recommend("no_vps", ask=lambda p: "n", out=seen.append)[0], "vmiss")
        self.assertEqual(W.recommend("no_airport", ask=lambda p: "n", out=seen.append), ["kuaiche", "vpn07"])
        self.assertTrue(W.is_placeholder("TODO: add link")); self.assertTrue(W.is_placeholder("https://example.com/x"))
    def test_wizard_non_interactive(self):
        d = tempfile.mkdtemp()
        c = subprocess.run([sys.executable, os.path.join(S, "setup_wizard.py"), "--answers", A, "--values", V, "--non-interactive", "--out-dir", d],
                           capture_output=True, text=True)
        self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
        prof = [f for f in os.listdir(d) if f.startswith("profile.")]; self.assertEqual(len(prof), 1)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, prof[0])).st_mode), 0o600)
    def test_airport_region_and_shared(self):
        a = self.ans(); a["airports"][0]["region"] = "US"; a["airports"][0]["shared"] = True; a["airports"][1]["region"] = "SG"
        r, out, ap = self.build(a); self.assertEqual(r.returncode, 0, r.stderr)
        d = yaml.safe_load(open(out)); pp = d["proxy-providers"]
        self.assertEqual(pp[a["airports"][0]["name"]]["override"]["additional-prefix"], "🇺🇸 美国|")
        self.assertEqual(pp[a["airports"][1]["name"]]["override"]["additional-prefix"], "🇸🇬 新加坡|B|")
        gs = {g["name"]: g for g in d["proxy-groups"]}
        self.assertNotIn(a["airports"][0]["name"], gs[G["chatgpt_backup"]]["use"])
        self.assertEqual(check(out, "--answers", ap).returncode, 0)
        a["airports"][0]["region"] = "Mars"; r, _, _ = self.build(a); self.assertNotEqual(r.returncode, 0)
    def test_shared_airport_in_backup_fails(self):
        r, out = self.render(); d = yaml.safe_load(open(out)); a = self.ans()
        a["airports"][0]["shared"] = True; td = tempfile.mkdtemp(); ap = os.path.join(td, "a.yaml")
        yaml.safe_dump(a, open(ap, "w", encoding="utf-8"), allow_unicode=True)
        c = check(out, "--answers", ap); self.assertNotEqual(c.returncode, 0); self.assertIn("shared/free", c.stdout)
    def test_secretscan_allowlist(self):
        root = tempfile.mkdtemp(); ref = os.path.join(root, "references"); os.makedirs(ref)
        good = open(os.path.join(ROOT, "references", "recommendations.yaml"), encoding="utf-8").read()
        open(os.path.join(ref, "recommendations.yaml"), "w", encoding="utf-8").write(good)
        sc = os.path.join(S, "secretscan.sh")
        r = subprocess.run(["bash", sc, root], capture_output=True, text=True); self.assertNotRegex(r.stdout, r"(?m)^HIT")
        open(os.path.join(ref, "recommendations.yaml"), "a", encoding="utf-8").write("  - url: https://evil.example.net/aff?token=abc\n")
        r = subprocess.run(["bash", sc, root], capture_output=True, text=True); self.assertRegex(r.stdout, r"(?m)^HIT")

# ---------------- P0: novice scenarios, private dir, state machine, purchase-link policy ----------------
import json, re
sys.path.insert(0, S)
MIHOMO = os.environ.get("MIHOMO_BIN") if os.environ.get("MIHOMO_BIN") and os.path.exists(os.environ["MIHOMO_BIN"]) else None
FAKE_UUID = "00000000-0000-4000-8000-000000000001"

def wiz(*args, env=None):
    e = {**os.environ, **(env or {})}
    return subprocess.run([sys.executable, os.path.join(S, "setup_wizard.py"), *args], capture_output=True, text=True, env=e)

class Novice(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="ggpr-home-"); self.env = {"GGPR_HOME": self.home}
        self.a = yaml.safe_load(open(A, encoding="utf-8"))
    def write(self, answers, values):
        ap = os.path.join(self.home, "answers.yaml"); vp = os.path.join(self.home, "values.env")
        open(ap, "w", encoding="utf-8").write(yaml.safe_dump(answers, allow_unicode=True))
        open(vp, "w", encoding="utf-8").write("".join(f"{k}={v}\n" for k, v in values.items())); os.chmod(vp, 0o600)
        return ap, vp
    def run_ni(self, ap, vp):
        args = ["--answers", ap, "--values", vp, "--non-interactive", "--out-dir", self.home] + (["--mihomo", MIHOMO] if MIHOMO else [])
        return wiz(*args, env=self.env)
    def profile(self):
        prof = sorted(f for f in os.listdir(self.home) if f.startswith("profile.")); self.assertTrue(prof)
        return os.path.join(self.home, prof[-1])
    def airports_only(self):
        a = self.a; a["nodes"] = []; a["residential"] = {"enabled": False, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": []}
        a["modules"]["ai"] = False; a["modules"]["chatgpt"] = False
        return a, {"AIRPORT_A_SUB_URL": "https://sub.example.com/a", "AIRPORT_B_SUB_URL": "https://sub.example.com/b"}

    def test_airports_only_generates_controller_secret(self):
        a, v = self.airports_only(); ap, vp = self.write(a, v)
        r = self.run_ni(ap, vp); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        env = dict(l.strip().split("=", 1) for l in open(vp) if "=" in l)
        self.assertGreaterEqual(len(env.get("CONTROLLER_SECRET", "")), 24); self.assertNotIn(env["CONTROLLER_SECRET"], r.stdout + r.stderr)
        self.assertIn("完成", r.stdout); self.assertEqual(stat.S_IMODE(os.stat(vp).st_mode), 0o600)
        d = yaml.safe_load(open(self.profile())); self.assertEqual(d.get("proxies") or [], [])
        c = run(os.path.join(S, "check_invariants.py"), self.profile(), vp, "--answers", ap); self.assertEqual(c.returncode, 0, c.stdout)
        self.assertTrue("not exercised" in r.stdout or "mihomo -t 通过" in r.stdout, r.stdout)   # a core may be auto-found (~/mihomo-test)

    def test_check_invariants_handles_empty_or_null_proxies(self):
        a, v = self.airports_only(); ap, vp = self.write(a, v); self.assertEqual(self.run_ni(ap, vp).returncode, 0)
        d = yaml.safe_load(open(self.profile())); d["proxies"] = None
        p2 = os.path.join(self.home, "null.yaml"); yaml.safe_dump(d, open(p2, "w", encoding="utf-8"), allow_unicode=True)
        c = run(os.path.join(S, "check_invariants.py"), p2, vp); self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_failure_exit_code_and_no_write_claim(self):
        a, v = self.airports_only(); a["airports"][0]["region"] = "Mars"; ap, vp = self.write(a, v)
        r = self.run_ni(ap, vp); self.assertNotEqual(r.returncode, 0); self.assertIn("失败", r.stdout)
        self.assertNotIn("写入", r.stdout.replace("自动生成", "")) if "已自动生成" not in r.stdout else None
        self.assertNotIn("完成", r.stdout)
        self.assertFalse([f for f in os.listdir(self.home) if f.startswith("profile.")] and r.returncode == 0)

    def test_airport_plus_residential_via_pool_chain(self):
        a, v = self.airports_only(); pool = next(p["name"] for p in a["pools"] if p["key"] == "us_all")
        a["residential"] = {"enabled": True, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": [{"name": "🏠 住宅·经机场美国", "via": pool}]}
        a["modules"]["ai"] = True
        v.update({"RESIDENTIAL_SOCKS5_HOST": "203.0.113.10", "RESIDENTIAL_SOCKS5_PORT": "5328", "RESIDENTIAL_SOCKS5_USER": "u-fixture",
                  "RESIDENTIAL_SOCKS5_PASS": "p-fixture", "RESIDENTIAL_EXIT_IP": "203.0.113.10"})
        ap, vp = self.write(a, v); r = self.run_ni(ap, vp); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("p-fixture", r.stdout + r.stderr)
        d = yaml.safe_load(open(self.profile())); px = {p["name"]: p for p in d["proxies"]}
        self.assertEqual(px["🏠 住宅·经机场美国"]["dialer-proxy"], pool); self.assertEqual(px["🏠 住宅·经机场美国"]["server"], "203.0.113.10")
        gs = {g["name"]: g for g in d["proxy-groups"]}; self.assertIn("🏠 住宅·经机场美国", gs[RES]["proxies"])
        self.assertNotIn(pool, gs[RES]["proxies"])   # airports never directly in the residential group

    def params(self, role, hy2):
        p = {"ROLE": role, "SERVER_ADDR": "198.51.100.20", "VPS_IPV4": "198.51.100.20", "XRAY_UUID": FAKE_UUID, "XRAY_PUBLIC_KEY": "A" * 43,
             "SHORT_ID_RES": "0123456789abcdef", "SHORT_ID_DIRECT": "fedcba9876543210", "REALITY_PORT": "443",
             "DIRECT_PORT": "8443" if role == "both" else "443", "REALITY_SNI": "www.intel.com", "HY2": "1" if hy2 else "0"}
        if role != "chatgpt": p["EXPECTED_EXIT_IP"] = "203.0.113.10"
        if hy2: p.update({"HY2_PORT": "443", "HY2_PASSWORD": "hy2-fixture-pass", "HY2_SNI": "www.intel.com", "HY2_FINGERPRINT": "ab" * 32})
        return p

    def vps_apply(self, role, hy2, conf):
        pj = os.path.join(self.home, "params.json"); json.dump(self.params(role, hy2), open(pj, "w")); os.chmod(pj, 0o600)
        cdir = os.path.join(self.home, "vps", "vps1"); os.makedirs(cdir, exist_ok=True)
        if conf:
            cp = os.path.join(cdir, "connection.json"); json.dump(conf, open(cp, "w")); os.chmod(cp, 0o600); os.chmod(cdir, 0o700)
        args = [os.path.join(S, "vps_wizard.py"), "apply", "--params-json", pj] + (["--mihomo", MIHOMO] if MIHOMO else [])
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, env={**os.environ, **self.env})

    def test_fresh_vps_both_with_hy2(self):
        r = self.vps_apply("both", True, None); out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        for s_ in ("hy2-fixture-pass", "A" * 43, FAKE_UUID): self.assertNotIn(s_, out)
        ans = yaml.safe_load(open(os.path.join(self.home, "answers.yaml")))
        roles = sorted(n["role"] for n in ans["nodes"]); self.assertEqual(roles, ["chatgpt", "residential_relay", "residential_relay"])
        self.assertTrue(ans["modules"]["ai"]); self.assertTrue(ans["modules"]["chatgpt"]); self.assertTrue(ans["residential"]["enabled"])
        d = yaml.safe_load(open(self.profile())); px = {p["name"]: p for p in d["proxies"]}
        hy = px["🏠 vps1·Hy2备用"]; self.assertEqual(hy["fingerprint"], "ab" * 32)
        gs = {g["name"]: g for g in d["proxy-groups"]}
        self.assertIn("🏠 vps1·住宅中转", gs[RES]["proxies"]); self.assertNotIn("🇺🇸 vps1·ChatGPT", gs[RES]["proxies"])
        env = dict(l.strip().split("=", 1) for l in open(os.path.join(self.home, "values.env")) if "=" in l)
        self.assertIn("CONTROLLER_SECRET", env); self.assertEqual(env["CHATGPT_EXPECTED_IP"], "198.51.100.20")
        # idempotent: re-apply does not duplicate nodes
        self.assertEqual(self.vps_apply("both", True, None).returncode, 0)
        self.assertEqual(len(yaml.safe_load(open(os.path.join(self.home, "answers.yaml")))["nodes"]), 3)

    def test_fresh_vps_chatgpt_with_client_chain(self):
        conf = {"vps": "198.51.100.20", "key": "/tmp/none", "role": "chatgpt", "ssh_user": "root", "ssh_port": 22, "reality_port": 443,
                "direct_port": 443, "reality_sni": "auto", "hy2": False, "hy2_port": 443, "home_host": "203.0.113.10", "home_port": 5328,
                "home_user": "u-fixture", "home_pass": "p-fixture", "expected_ip": "203.0.113.10"}
        r = self.vps_apply("chatgpt", False, conf); out = r.stdout + r.stderr; self.assertEqual(r.returncode, 0, out)
        self.assertNotIn("p-fixture", out)
        d = yaml.safe_load(open(self.profile())); px = {p["name"]: p for p in d["proxies"]}
        ch = px["🏠 住宅·经vps1"]; self.assertEqual(ch["dialer-proxy"], "🇺🇸 vps1·ChatGPT"); self.assertEqual(ch["server"], "203.0.113.10")

    def test_validate_sh_passes_answers(self):
        r, out, ap = T1.build(self, self.ans_full())
        b = yaml.safe_load(open(A, encoding="utf-8")); b["airports"][0]["shared"] = True
        ap2 = os.path.join(self.home, "shared.yaml"); yaml.safe_dump(b, open(ap2, "w", encoding="utf-8"), allow_unicode=True)
        rr = subprocess.run(["bash", os.path.join(S, "validate.sh"), out, V, "/nonexistent-mihomo", ap2], capture_output=True, text=True)
        self.assertIn("shared/free", rr.stdout + rr.stderr)   # only reachable when --answers is forwarded
        self.assertNotEqual(rr.returncode, 0)
    def ans_full(self): return yaml.safe_load(open(A, encoding="utf-8"))

class PrivateAndState(unittest.TestCase):
    def test_private_dir_refuses_skill_and_git(self):
        import private
        with self.assertRaises(ValueError): private.assert_outside_repo(os.path.join(ROOT, "x"))
        g = tempfile.mkdtemp(); os.makedirs(os.path.join(g, ".git"))
        with self.assertRaises(ValueError): private.assert_outside_repo(os.path.join(g, "values.env"))
        h = tempfile.mkdtemp(); os.environ["GGPR_HOME"] = os.path.join(h, "cfg")
        try:
            root = private.ensure_layout()
            for sub in ("vps", "keys", "cfg-hub", "reports"):
                self.assertEqual(stat.S_IMODE(os.stat(os.path.join(root, sub)).st_mode), 0o700)
            p = os.path.join(root, "values.env"); private.private_write(p, "A=1\n")
            self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
            self.assertEqual(sorted(private.ensure_generated(p)), sorted(private.generated_secrets()))
            self.assertEqual(private.ensure_generated(p), [])
        finally:
            os.environ.pop("GGPR_HOME", None)

    def test_state_resume_and_secret_guard(self):
        h = tempfile.mkdtemp(); env = {**os.environ, "GGPR_HOME": h}
        st = lambda *a: subprocess.run([sys.executable, os.path.join(S, "state.py"), *a], capture_output=True, text=True, env=env)
        self.assertEqual(st("set", "S0", "verified").returncode, 0)
        self.assertEqual(st("choose", "secret_mode=strict").returncode, 0)
        r = st("next"); self.assertEqual(r.returncode, 0); self.assertIn("S1", r.stdout)
        self.assertNotEqual(st("choose", "home_pass=x").returncode, 0)
        self.assertNotEqual(st("choose", "note=https://sub.example.com/link?token=abcdef").returncode, 0)
        js = json.load(open(os.path.join(h, "state.json"))); self.assertEqual(js["stages"]["S0"]["status"], "verified")
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(h, "state.json")).st_mode), 0o600)

class PurchaseLinks(unittest.TestCase):
    PROVIDER = re.compile(r"(?i)https?://[^\s'\"<>)]*(dmit\.io|webshare\.io|vmiss\.com|lisahost\.com|xn--66tw07h|快车|vpn07\.com|bandwagonhost|racknerd|aff\.php|[?&#/](aff|ref|referral|referral_code|invite|invite_code|code|register\?code)=)")
    def test_no_affiliate_urls_outside_recommendations(self):
        hits = []
        for dp, dns, fs in os.walk(ROOT):
            dns[:] = [d for d in dns if d not in ("node_modules", ".git", "__pycache__")]
            for f in fs:
                p = os.path.join(dp, f); rel = os.path.relpath(p, ROOT)
                # allowed: the link list itself, secretscan's allowlist that mirrors it, and this test's pattern
                if rel in (os.path.join("references", "recommendations.yaml"), os.path.join("scripts", "secretscan.sh"), os.path.join("scripts", "tests", "test_skill.py")): continue
                try: s = open(p, encoding="utf-8").read()
                except (UnicodeDecodeError, OSError): continue
                for m in self.PROVIDER.finditer(s): hits.append(f"{rel}: {m.group(0)[:60]}")
        self.assertEqual(hits, [], "purchase/affiliate URLs must live only in references/recommendations.yaml")
        self.assertFalse(os.path.exists(os.path.join(ROOT, "providers.json")))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "THIRD_PARTY", "CCBaga-LICENSE")))
    def test_vendored_files_carry_attribution(self):
        for f in ("vps/network.py", "vps/windows.py", "vps/setup-vps.sh", "tests/test_network.py"):
            head = open(os.path.join(S, f), encoding="utf-8").read(600); self.assertIn("CCBaga", head, f); self.assertIn("MIT", head, f)

import shutil as _sh
@unittest.skipUnless(_sh.which("node"), "node not installed")
class Parity(unittest.TestCase):
    """JS (worker/src/builder.js) and Python builders must stay byte-identical, incl. the new novice shapes."""
    def variants(self):
        base = yaml.safe_load(open(A, encoding="utf-8"))
        ao = yaml.safe_load(open(A, encoding="utf-8")); ao["nodes"] = []; ao["modules"]["ai"] = ao["modules"]["chatgpt"] = False
        ao["residential"] = {"enabled": False, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": []}
        pc = yaml.safe_load(yaml.safe_dump(ao)); pool = next(p["name"] for p in pc["pools"] if p["key"] == "us_all")
        pc["residential"] = {"enabled": True, "type": "socks5", "env": "RESIDENTIAL_SOCKS5", "chains": [{"name": "🏠 住宅·经机场美国", "via": pool}]}; pc["modules"]["ai"] = True
        hy = yaml.safe_load(open(A, encoding="utf-8"))
        hy["nodes"].append({"name": "🏠 vps1·Hy2备用", "protocol": "hysteria2", "env": "VPS1_HY2", "role": "residential_relay", "pin_cert": True})
        t0 = yaml.safe_load(open(A, encoding="utf-8")); t0["tun"] = False
        tg = yaml.safe_load(open(A, encoding="utf-8")); tg["tun"] = {"enable": True, "stack": "gvisor", "strict_route": False}
        for n in tg["nodes"]:
            if n["protocol"] == "vless-reality": n["mlkem"] = True
        return {"example": base, "airports_only": ao, "pool_chain": pc, "hy2_pin": hy, "tun_off": t0, "tun_gvisor_mlkem": tg}
    def setUp(self):   # build worker/src into a temp copy (bundle.js is generated; never write into the skill dir)
        self.w = os.path.join(tempfile.mkdtemp(), "worker"); _sh.copytree(os.path.join(ROOT, "worker"), self.w, ignore=_sh.ignore_patterns("dist", "node_modules"))
        r = run(os.path.join(self.w, "gen_bundle.py"), ROOT, os.path.join(self.w, "src", "bundle.js")); self.assertEqual(r.returncode, 0, r.stderr)
    def test_parity_variants(self):
        vals = dict(l.rstrip("\n").split("=", 1) for l in open(V, encoding="utf-8") if "=" in l and not l.startswith("#"))
        vals.update({"VPS1_HY2_HOST": "198.51.100.20", "VPS1_HY2_PORT": "443", "VPS1_HY2_PASSWORD": "hy2-fixture", "VPS1_HY2_SNI": "www.intel.com",
                     "VPS1_HY2_FINGERPRINT": "ab" * 32})
        for tag, a in self.variants().items():
            d = tempfile.mkdtemp(); ap = os.path.join(d, "a.yaml"); aj = os.path.join(d, "a.json"); vp = os.path.join(d, "v.env"); vj = os.path.join(d, "v.json")
            yaml.safe_dump(a, open(ap, "w", encoding="utf-8"), allow_unicode=True); json.dump(a, open(aj, "w", encoding="utf-8"), ensure_ascii=False)
            open(vp, "w", encoding="utf-8").write("".join(f"{k}={v}\n" for k, v in vals.items())); json.dump(vals, open(vj, "w"))
            t = os.path.join(d, "t.yaml"); r_ = os.path.join(d, "r.yaml")
            self.assertEqual(run(os.path.join(S, "build_profile.py"), ap, "-o", t).returncode, 0, tag)
            self.assertEqual(run(os.path.join(S, "build_profile.py"), ap, "--values", vp, "-o", r_).returncode, 0, tag)
            c = subprocess.run(["node", os.path.join(self.w, "test_parity.mjs"), aj, t, vj, r_], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, f"{tag}: {c.stdout}{c.stderr}")

if __name__ == "__main__": unittest.main()
