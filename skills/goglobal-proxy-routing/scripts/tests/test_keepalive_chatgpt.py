"""v2026.10.17.4 (user decision, 2026-10-17): fix for the ChatGPT desktop app / Codex tasks stuck on "Reconnecting…".
1. Top-level TCP keep-alive: keep-alive-interval 30, keep-alive-idle 60; disable-keep-alive and tcp-concurrent not set.
2. 🤖 ChatGPT is a fallback group: [dedicated ChatGPT node, 🛟 ChatGPT·机场备用], url https://chatgpt.com/cdn-cgi/trace,
   interval 120, lazy false, empty-fallback REJECT. It never reaches DIRECT or the residential group, and the backup
   stays airport-only (no HK / residential / shared airports). The Worker builder (worker/src/builder.js) emits the same."""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S)); sys.path.insert(0, str(HERE))
from routing_sim import resolve
from test_direct_apps import build

V = ROOT / "templates" / "values.example.env"
NODE = shutil.which("node")


def check(profile_dict):
    d = tempfile.mkdtemp(); t = os.path.join(d, "t.yaml"); p = os.path.join(d, "p.yaml")
    with open(t, "w", encoding="utf-8") as fh: yaml.safe_dump(profile_dict, fh, allow_unicode=True, sort_keys=False)
    r = subprocess.run([sys.executable, str(S / "render_profile.py"), t, str(V), "-o", p], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    return subprocess.run([sys.executable, str(S / "check_invariants.py"), p, str(V)], capture_output=True, text=True)


class KeepAlive(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.a, cls.p = build()

    def test_keepalive_keys(self):
        self.assertEqual(self.p.get("keep-alive-interval"), 30)
        self.assertEqual(self.p.get("keep-alive-idle"), 60)

    def test_keepalive_not_disabled_and_tcp_concurrent_untouched(self):
        self.assertNotIn("disable-keep-alive", self.p)
        self.assertNotIn("tcp-concurrent", self.p)

    def test_base_settings_source(self):
        b = yaml.safe_load((ROOT / "templates" / "base-settings.yaml").read_text(encoding="utf-8").replace("{{dns_group}}", "X"))
        self.assertEqual((b["keep-alive-interval"], b["keep-alive-idle"]), (30, 60))


class ChatGPTFallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.p = build()
        G = cls.a["group_names"]; cls.RES, cls.CHAT, cls.BACKUP = G["residential"], G["chatgpt"], G["chatgpt_backup"]
        cls.groups = {g["name"]: g for g in cls.p["proxy-groups"]}
        cls.proxies = {x["name"]: x for x in (cls.p.get("proxies") or [])}
        cls.node = next(n["name"] for n in cls.a["nodes"] if n.get("role") == "chatgpt")

    def test_shape(self):
        g = self.groups[self.CHAT]
        self.assertEqual(g["type"], "fallback")
        self.assertEqual(g["proxies"], [self.node, self.BACKUP])
        self.assertEqual(g["url"], "https://chatgpt.com/cdn-cgi/trace")
        self.assertEqual(g["interval"], 120)
        self.assertIs(g["lazy"], False)
        self.assertEqual(str(g["empty-fallback"]).upper(), "REJECT")
        self.assertNotIn("use", g); self.assertFalse(g.get("hidden"))   # visible: the user still sees which exit is live

    def test_never_direct_or_residential(self):
        kinds = {k for k, _, _ in resolve(self.groups, self.proxies, self.CHAT)}
        self.assertNotIn("DIRECT", kinds); self.assertNotIn("MISSING", kinds)
        leaves = {n for k, n, _ in resolve(self.groups, self.proxies, self.CHAT) if k == "NODE"}
        self.assertEqual(leaves, {self.node})
        for n in leaves: self.assertNotEqual(self.proxies[n].get("type"), "socks5")
        def reach(n, path=()):
            if n in path or n not in self.groups: return {n}
            return {n}.union(*[reach(m, path + (n,)) for m in self.groups[n].get("proxies", [])])
        self.assertNotIn(self.RES, reach(self.CHAT))

    def test_backup_is_reviewed_airports_only(self):
        b = self.groups[self.BACKUP]
        self.assertEqual(b["type"], "fallback"); self.assertTrue(b.get("hidden"))
        self.assertEqual(str(b["empty-fallback"]).upper(), "REJECT")
        for tok in ("香港", "住宅", "家宽"): self.assertIn(tok, b["exclude-filter"])
        shared = {x["name"] for x in self.a.get("airports", []) if x.get("shared")}
        self.assertFalse(set(b.get("use") or []) & shared)
        self.assertNotIn("DIRECT", b.get("proxies") or [])

    def test_invariants_pass(self):
        r = check(self.p); self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn(f"pool '{self.CHAT}' is not hidden", r.stdout)

    def test_invariants_fail_on_direct_or_residential(self):
        for bad in ("DIRECT", self.RES):
            p = copy.deepcopy(self.p)
            g = next(x for x in p["proxy-groups"] if x["name"] == self.CHAT); g["proxies"].append(bad)
            r = check(p)
            with self.subTest(bad=bad):
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertTrue(f"reachable from '{self.CHAT}') lists DIRECT" in r.stdout or f"can reach the residential group" in r.stdout, r.stdout)

    @unittest.skipUnless(NODE, "node not installed")
    def test_worker_builder_matches(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copy(ROOT / "worker" / "src" / "builder.js", Path(t) / "builder.js")
            subprocess.run([sys.executable, str(ROOT / "worker" / "gen_bundle.py"), str(ROOT), str(Path(t) / "bundle.js")], check=True, capture_output=True)
            (Path(t) / "package.json").write_text('{"type":"module"}')
            ap = Path(t) / "a.json"; ap.write_text(json.dumps(yaml.safe_load((ROOT / "templates" / "answers.example.yaml").read_text(encoding="utf-8"))))
            js = Path(t) / "run.mjs"
            js.write_text('import { build } from "./builder.js"; import fs from "node:fs";\n'
                          'const { text, model } = build(JSON.parse(fs.readFileSync(process.argv[2], "utf8")));\n'
                          'fs.writeFileSync(process.argv[3], text); console.log(JSON.stringify(model.groups.find((g) => g.name === process.argv[4])));\n')
            out = Path(t) / "t.yaml"
            r = subprocess.run([NODE, str(js), str(ap), str(out), self.CHAT], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["type"], "fallback")
            self.assertEqual(out.read_text(encoding="utf-8"), (ROOT / "templates" / "profile.template.yaml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
