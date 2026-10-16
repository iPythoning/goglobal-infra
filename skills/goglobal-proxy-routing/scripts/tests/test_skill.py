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
            if g["type"] in ("url-test", "fallback"): self.assertTrue(g.get("hidden"), g["name"])
        self.assertTrue(all("#" + RES in ns for ns in d["dns"]["nameserver"]))
    def test_missing_value_fails(self):
        d = tempfile.mkdtemp(); v = os.path.join(d, "v.env")
        open(v, "w").write("".join(l for l in open(V) if not l.startswith("RESIDENTIAL_SOCKS5_PASS")))
        r, _ = self.render(v); self.assertEqual(r.returncode, 2)
    def test_airport_option_in_residential_fails(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace(f"- name: {RES}\n  type: select\n  proxies:\n", f"- name: {RES}\n  type: select\n  proxies:\n  - 🇺🇸 美国·稳定\n", 1)
        open(out, "w").write(s); c = check(out)
        self.assertEqual(c.returncode, 1); self.assertIn(RES, c.stdout)
    def test_tiktok_forbidden_exit_fails(self):
        r, out = self.render()
        for bad in ("🇭🇰 香港", "🇯🇵 日本·稳定", "♻️ 自动·亚洲"):
            s = open(out).read().replace(f"- name: {SOCIAL}\n  type: select\n  proxies:\n", f"- name: {SOCIAL}\n  type: select\n  proxies:\n  - {bad}\n", 1)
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
    def test_secretscan_allowlist(self):
        root = tempfile.mkdtemp(); ref = os.path.join(root, "references"); os.makedirs(ref)
        good = open(os.path.join(ROOT, "references", "recommendations.yaml"), encoding="utf-8").read()
        open(os.path.join(ref, "recommendations.yaml"), "w", encoding="utf-8").write(good)
        sc = os.path.join(S, "secretscan.sh")
        r = subprocess.run(["bash", sc, root], capture_output=True, text=True); self.assertNotRegex(r.stdout, r"(?m)^HIT")
        open(os.path.join(ref, "recommendations.yaml"), "a", encoding="utf-8").write("  - url: https://evil.example.net/aff?token=abc\n")
        r = subprocess.run(["bash", sc, root], capture_output=True, text=True); self.assertRegex(r.stdout, r"(?m)^HIT")
if __name__ == "__main__": unittest.main()
