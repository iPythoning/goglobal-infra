import os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
T = os.path.join(ROOT, "templates", "profile.template.yaml"); V = os.path.join(ROOT, "templates", "values.example.env")
S = os.path.join(ROOT, "scripts")
class T1(unittest.TestCase):
    def render(self, values=V):
        d = tempfile.mkdtemp(); out = os.path.join(d, "p.yaml")
        r = subprocess.run([sys.executable, os.path.join(S, "render_profile.py"), T, values, "-o", out], capture_output=True, text=True)
        return r, out
    def test_render_and_invariants_pass(self):
        r, out = self.render(); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("${", open(out).read())
        c = subprocess.run([sys.executable, os.path.join(S, "check_invariants.py"), out, V], capture_output=True, text=True)
        self.assertEqual(c.returncode, 0, c.stdout)
    def test_missing_value_fails(self):
        d = tempfile.mkdtemp(); v = os.path.join(d, "v.env")
        open(v, "w").write("".join(l for l in open(V) if not l.startswith("RESIDENTIAL_SOCKS5_PASS")))
        r, _ = self.render(v); self.assertEqual(r.returncode, 2)
    def test_airport_option_in_claude_fails(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace("- name: 🇺🇸 Claude\n  type: select\n  proxies:\n", "- name: 🇺🇸 Claude\n  type: select\n  proxies:\n  - 🇺🇸 美国·稳定\n", 1)
        open(out, "w").write(s)
        c = subprocess.run([sys.executable, os.path.join(S, "check_invariants.py"), out, V], capture_output=True, text=True)
        self.assertEqual(c.returncode, 1); self.assertIn("🇺🇸 Claude", c.stdout)
    def test_tiktok_hk_fails(self):
        r, out = self.render(); s = open(out).read()
        s = s.replace("- name: 🎵 TikTok\n  type: select\n  proxies:\n", "- name: 🎵 TikTok\n  type: select\n  proxies:\n  - 🇭🇰 香港\n", 1)
        open(out, "w").write(s)
        c = subprocess.run([sys.executable, os.path.join(S, "check_invariants.py"), out, V], capture_output=True, text=True)
        self.assertEqual(c.returncode, 1); self.assertIn("TikTok", c.stdout)
if __name__ == "__main__": unittest.main()
