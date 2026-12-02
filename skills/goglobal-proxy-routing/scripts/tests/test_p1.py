#!/usr/bin/env python3
"""P1 tests: Agent Skills layout, TUN block, pinned test core download, Python ports (validate/doctor/reconnect),
controller node selection, plain-language wizard presets, purchase checklists, mlkem decision, share page. Offline only
(local HTTP servers on 127.0.0.1; no real proxy, client or VPS)."""
import gzip, hashlib, http.server, io, json, os, re, shutil, stat, subprocess, sys, tempfile, threading, unittest, zipfile
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S))
A = ROOT / "templates" / "answers.example.yaml"; V = ROOT / "templates" / "values.example.env"
MIHOMO = os.environ.get("MIHOMO_BIN") if os.environ.get("MIHOMO_BIN") and os.path.exists(os.environ["MIHOMO_BIN"]) else None


def py(*args, env=None, inp=None):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, input=inp, env={**os.environ, **(env or {})})


def ans():
    return yaml.safe_load(A.read_text(encoding="utf-8"))


def build(a, values=None):
    d = Path(tempfile.mkdtemp()); ap = d / "a.yaml"; out = d / "p.yaml"
    ap.write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
    r = py(S / "build_profile.py", ap, *(["--values", values] if values else []), "-o", out)
    return r, out, ap


class Server:
    """Tiny threaded HTTP server; handler(method, path, headers, body) -> (status, bytes, content_type)."""
    def __init__(self, handler):
        outer = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _go(self):
                n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else b""
                st, data, ct = handler(self.command, self.path, self.headers, body)
                self.send_response(st); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(data))); self.end_headers()
                self.wfile.write(data)
            do_GET = do_PUT = do_DELETE = do_POST = _go
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
    def close(self): self.httpd.shutdown(); self.httpd.server_close()


class SkillLayout(unittest.TestCase):
    def test_agent_skills_spec_frontmatter(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        fm = yaml.safe_load(text.split("---")[1])
        self.assertEqual(fm["name"], ROOT.name)                              # must match the parent directory
        self.assertRegex(fm["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$"); self.assertLessEqual(len(fm["name"]), 64)
        self.assertIsInstance(fm["description"], str); self.assertTrue(0 < len(fm["description"]) <= 1024)
        self.assertEqual(ROOT.parent.name, "skills")                          # repo layout skills/<name>/SKILL.md (installer search path)

    def test_install_doc_has_verified_commands(self):
        t = (ROOT / "references" / "install.md").read_text(encoding="utf-8")
        for s in ("DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra --skill goglobal-proxy-routing --global --agent",
                  "$env:DO_NOT_TRACK='1'", "registry.npmmirror.com", "pypi.tuna.tsinghua.edu.cn", "mirrors.aliyun.com", "`claude-code`", "`codex`",
                  "`cursor`", "`opencode`", "`github-copilot`", "~/.agents/skills", "trust warning"):
            self.assertIn(s, t)

    def test_install_doc_primary_is_download_page(self):
        u = "https://www.paibaowork.com/skills/goglobal-proxy-routing"
        t = (ROOT / "references" / "install.md").read_text(encoding="utf-8")
        self.assertLess(t.index(u + "/install.sh"), t.index("npx --yes skills add iPythoning"))   # page first, npx optional
        self.assertIn("Optional after GitHub is restored", t); self.assertIn(u + "/install.ps1", t)
        for f in ("SKILL.md", "README.md"):
            self.assertIn(u + "/install.sh", (ROOT / f).read_text(encoding="utf-8"), f)
        self.assertIn(u + "/latest/goglobal-proxy-skill.tar.gz", (S / "share_page.py").read_text(encoding="utf-8"))

    def test_wrappers_are_thin(self):
        for n in ("doctor", "validate", "chatgpt_reconnect"):
            sh = (S / f"{n}.sh").read_text(encoding="utf-8")
            self.assertIn(f'{n}.py" "$@"', sh); self.assertLess(len(sh.splitlines()), 8)
            self.assertNotIn("curl", sh)


class Tun(unittest.TestCase):
    def test_default_tun_block(self):
        r, out, _ = build(ans(), V); self.assertEqual(r.returncode, 0, r.stderr)
        t = yaml.safe_load(out.read_text())["tun"]
        self.assertEqual(t, {"enable": True, "stack": "mixed", "auto-route": True, "auto-detect-interface": True, "strict-route": True,
                             "dns-hijack": ["any:53", "tcp://any:53"]})
        self.assertIn("tun:", (ROOT / "templates" / "profile.template.yaml").read_text())

    def test_tun_off_warns_and_bad_values_fail(self):
        a = ans(); a["tun"] = False; r, out, ap = build(a, V); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(yaml.safe_load(out.read_text())["tun"], {"enable": False})
        c = py(S / "check_invariants.py", out, V, "--answers", ap); self.assertEqual(c.returncode, 0, c.stdout); self.assertIn("tun.enable is not true", c.stdout)
        a = ans(); a["tun"] = {"stack": "lwip"}; r, _, _ = build(a); self.assertNotEqual(r.returncode, 0); self.assertIn("tun.stack", r.stderr + r.stdout)
        a = ans(); a.pop("tun"); r, out, _ = build(a, V); self.assertTrue(yaml.safe_load(out.read_text())["tun"]["enable"])  # absent = on

    def test_tun_without_hijack_fails(self):
        r, out, ap = build(ans(), V)
        s = out.read_text().replace("  dns-hijack:\n  - any:53\n  - tcp://any:53\n", "")
        p = out.with_suffix(".nohijack.yaml"); p.write_text(s)
        c = py(S / "check_invariants.py", p, V, "--answers", ap); self.assertNotEqual(c.returncode, 0); self.assertIn("dns-hijack", c.stdout)

    @unittest.skipUnless(MIHOMO, "MIHOMO_BIN not set")
    def test_tun_profile_passes_mihomo_t(self):
        r, out, ap = build(ans(), V)
        c = py(S / "validate.py", out, V, MIHOMO, ap); self.assertEqual(c.returncode, 0, c.stdout + c.stderr)


class CoreDownload(unittest.TestCase):
    def setUp(self):
        import mihomo_core
        self.m = mihomo_core; self.home = tempfile.mkdtemp(); os.environ["GGPR_HOME"] = self.home
        self.binary = b"#!/bin/sh\necho 'Mihomo Meta v1.19.32 test with go1.26.8'\n"
        self.gz = gzip.compress(self.binary); zb = io.BytesIO()
        with zipfile.ZipFile(zb, "w") as z: z.writestr("mihomo-windows-amd64.exe", self.binary)
        self.zip = zb.getvalue()
        files = {"/github/x.gz": self.gz, "/github/x.zip": self.zip, "/bad/x.gz": b"tampered" + self.gz}
        def h(method, path, headers, body):
            for prefix, data in (("/m-good/", self.gz), ("/m-bad/", b"tampered")):
                if path.startswith(prefix): return 200, data, "application/octet-stream"
            if path.startswith("/m-404/"): return 404, b"", "text/plain"
            return (200, files[path], "application/octet-stream") if path in files else (404, b"", "text/plain")
        self.srv = Server(h)
    def tearDown(self):
        self.srv.close(); os.environ.pop("GGPR_HOME", None)

    def test_checksum_mismatch_rejected_then_good_mirror_accepted(self):
        orig = self.m.BASE; self.m.BASE = "https://github.example/releases/"
        try:
            seen = []
            mirrors = [self.srv.url + "/m-404/", self.srv.url + "/m-bad/", self.srv.url + "/m-good/"]
            b = self.m.download("x.gz", hashlib.sha256(self.gz).hexdigest(), mirrors, out=seen.append)
            self.assertEqual(b, self.gz)
            self.assertTrue(any("HTTP 404" in s for s in seen)); self.assertTrue(any("MISMATCH" in s for s in seen))
            with self.assertRaises(SystemExit):
                self.m.download("x.gz", hashlib.sha256(self.gz).hexdigest(), [self.srv.url + "/m-bad/"], out=seen.append)
        finally:
            self.m.BASE = orig

    def test_fetch_installs_gz_and_zip(self):
        orig = self.m.BASE; self.m.BASE = self.srv.url + "/github/"
        try:
            assets = {("linux", "amd64"): ("x.gz", hashlib.sha256(self.gz).hexdigest()), ("windows", "amd64"): ("x.zip", hashlib.sha256(self.zip).hexdigest())}
            p = self.m.fetch_core(no_mirror=True, out=lambda *_: None, assets=assets, tgt=("linux", "amd64"))
            self.assertEqual(Path(p).read_bytes(), self.binary); self.assertTrue(os.access(p, os.X_OK))
            self.assertTrue(str(p).startswith(self.home))
            p2 = self.m.fetch_core(no_mirror=True, out=lambda *_: None, assets=assets, tgt=("windows", "amd64"), dest=Path(self.home) / "bin" / "w.exe")
            self.assertEqual(Path(p2).read_bytes(), self.binary)
        finally:
            self.m.BASE = orig

    def test_pinned_table_is_complete_and_hex(self):
        for k in (("darwin", "arm64"), ("darwin", "amd64"), ("linux", "amd64"), ("linux", "arm64"), ("windows", "amd64"), ("windows", "arm64")):
            asset, d = self.m.ASSETS[k]; self.assertIn(self.m.VERSION, asset); self.assertRegex(d, r"^[0-9a-f]{64}$")
        self.assertEqual(self.m.mirrors(no_mirror=True), [""]); self.assertEqual(self.m.mirrors()[0], "")


class Validate(unittest.TestCase):
    def test_no_core_is_not_exercised_exit3(self):
        r, out, ap = build(ans(), V); h = tempfile.mkdtemp()
        env = {"GGPR_HOME": h, "HOME": h, "USERPROFILE": h, "MIHOMO_BIN": "", "PATH": os.path.dirname(sys.executable),
               "PYTHONPATH": str(Path(yaml.__file__).resolve().parent.parent)}
        c = py(S / "validate.py", out, V, "", ap, env=env)
        self.assertEqual(c.returncode, 3, c.stdout + c.stderr); self.assertIn("NOT exercised", c.stdout)
        c = subprocess.run(["bash", S / "validate.sh", out, V, "/nonexistent-core", ap], capture_output=True, text=True, env={**os.environ, **env, "PATH": os.environ["PATH"]})
        self.assertEqual(c.returncode, 3, c.stdout + c.stderr)

    def test_invariant_failure_stops_before_core(self):
        r, out, ap = build(ans(), V); b = ans(); b["airports"][0]["shared"] = True
        ap2 = Path(tempfile.mkdtemp()) / "s.yaml"; ap2.write_text(yaml.safe_dump(b, allow_unicode=True), encoding="utf-8")
        c = py(S / "validate.py", out, V, "/nonexistent", ap2)
        self.assertNotIn(c.returncode, (0, 3)); self.assertIn("shared/free", c.stdout); self.assertNotIn("core version", c.stdout)


def fake_fetch(table):
    def f(url, proxy=None, **kw):
        key = ("direct" if kw.get("direct") else "proxy" if proxy else "plain", url)
        return table.get(key) or table.get(("*", url)) or (0, {}, "URLError: refused", url)
    return f


class Doctor(unittest.TestCase):
    def args(self, **kw):
        import argparse
        return argparse.Namespace(**{"include_residential": False, "proxy": "http://127.0.0.1:7890", "profile": None, "client_config": None,
                                     "res_group": "🏠 美国住宅", **kw})
    def test_doctor_flags_hk_tiktok_proxy_env_and_base_url(self):
        import doctor
        T = {("proxy", "https://www.gstatic.com/generate_204"): (204, {}, "", ""),
             ("direct", "https://www.cloudflare.com/cdn-cgi/trace"): (200, {}, "ip=192.0.2.9\nloc=SG\n", ""),
             ("proxy", "https://chatgpt.com/cdn-cgi/trace"): (200, {}, "ip=198.51.100.20\nloc=US\n", ""),
             ("proxy", "https://www.tiktok.com/explore"): (200, {}, "TikTok has discontinued operating TikTok in Hong Kong", ""),
             ("proxy", "https://www.youtube.com/"): (200, {}, "", ""), ("direct", "https://www.baidu.com"): (200, {}, "", "")}
        r, out, _ = build(ans(), V); lines = []
        env = {"CHATGPT_EXPECTED_IP": "198.51.100.20", "HTTPS_PROXY": "http://127.0.0.1:7890", "ANTHROPIC_BASE_URL": "https://relay.example.com"}
        rc = doctor.run(self.args(profile=str(out)), env=env, fetch=fake_fetch(T), out=lines.append)
        txt = "\n".join(lines)
        self.assertEqual(rc, 1); self.assertIn("[FAIL] TikTok exiting via Hong Kong", txt)
        self.assertIn("[OK]  expected", txt); self.assertIn("proxy env vars set (HTTPS_PROXY)", txt)
        self.assertIn("ANTHROPIC_BASE_URL is set", txt); self.assertIn("[OK]  tun block with dns-hijack", txt)
        self.assertIn("TUN is on", txt); self.assertNotIn("J. residential exit", txt)

    def test_doctor_residential_only_with_flag(self):
        import doctor
        T = {("proxy", "https://ipinfo.io/ip"): (200, {}, "203.0.113.10\n", ""), ("proxy", "https://www.linkedin.com/"): (200, {}, "", "")}
        lines = []
        doctor.run(self.args(include_residential=True), env={"RESIDENTIAL_EXIT_IP": "203.0.113.10"}, fetch=fake_fetch(T), out=lines.append)
        self.assertIn("residential path exits at the residential IP", "\n".join(lines))


class Reconnect(unittest.TestCase):
    def test_dead_local_lines_and_backup(self):
        import chatgpt_reconnect as C
        d = Path(tempfile.mkdtemp()); cfg = d / "config.toml"
        cfg.write_text('model = "x"\nopenai_base_url = "http://127.0.0.1:1/v1"\nproxy = "http://localhost:2"\n', encoding="utf-8")
        dead = C.dead_local_lines(cfg.read_text(), listening=lambda p: p == "2")
        self.assertEqual(dead, [(2, 1)])
        bak = C.disable_lines(cfg, [2]); self.assertTrue(bak.exists())
        self.assertIn("# disabled by chatgpt_reconnect: openai_base_url", cfg.read_text()); self.assertIn("127.0.0.1:1", bak.read_text())

    def test_closes_only_openai_connections_with_fix(self):
        import argparse, chatgpt_reconnect as C
        deleted = []
        conns = {"connections": [{"id": "a", "metadata": {"host": "chatgpt.com"}}, {"id": "b", "metadata": {"host": "example.org"}}]}
        def h(method, path, headers, body):
            if headers.get("Authorization") != "Bearer s3cret-fixture": return 401, b"{}", "application/json"
            if method == "GET" and path == "/connections": return 200, json.dumps(conns).encode(), "application/json"
            if method == "DELETE": deleted.append(path); return 204, b"", "application/json"
            return 404, b"", "text/plain"
        srv = Server(h)
        try:
            lines = []
            from unittest import mock
            with mock.patch.object(C, "flush_dns", return_value=False):   # never sudo during tests
              C.run(argparse.Namespace(fix=True, restart_app=False, proxy="http://127.0.0.1:1"),
                  env={"CONTROLLER": srv.url, "CONTROLLER_SECRET": "s3cret-fixture", "CODEX_CONFIG": "/nonexistent"},
                  fetch=fake_fetch({}), out=lines.append)
            self.assertEqual(deleted, ["/connections/a"]); self.assertNotIn("s3cret-fixture", "\n".join(lines))
        finally:
            srv.close()


class SelectNodes(unittest.TestCase):
    def setUp(self):
        self.state = {"🏠 美国住宅": {"now": "DIRECT?", "all": ["🏠 住宅·经机场美国", "🏠 vps1·住宅中转"]},
                      "🤖 ChatGPT": {"now": "🛟 ChatGPT·机场备用", "all": ["🇺🇸 vps1·ChatGPT", "🛟 ChatGPT·机场备用"]}}
        st = self.state
        def h(method, path, headers, body):
            import urllib.parse
            if headers.get("Authorization") != "Bearer ctl-fixture": return 401, b'{"message":"Unauthorized"}', "application/json"
            if method == "GET" and path == "/proxies": return 200, json.dumps({"proxies": st}).encode(), "application/json"
            if path.startswith("/proxies/"):
                g = urllib.parse.unquote(path[len("/proxies/"):])
                if g not in st: return 404, b"{}", "application/json"
                if method == "PUT":
                    name = json.loads(body)["name"]
                    if name not in st[g]["all"]: return 400, b"{}", "application/json"
                    st[g]["now"] = name; return 204, b"", "application/json"
                return 200, json.dumps(st[g]).encode(), "application/json"
            return 404, b"", "text/plain"
        self.srv = Server(h); self.d = Path(tempfile.mkdtemp())
        a = ans(); a["nodes"] = [{"name": "🏠 vps1·住宅中转", "protocol": "vless-reality", "env": "VPS1_RES", "role": "residential_relay"},
                                 {"name": "🇺🇸 vps1·ChatGPT", "protocol": "vless-reality", "env": "VPS1_CG", "role": "chatgpt"}]
        a["residential"]["chains"] = []
        (self.d / "answers.yaml").write_text(yaml.safe_dump(a, allow_unicode=True), encoding="utf-8")
        (self.d / "values.env").write_text("CONTROLLER_SECRET=ctl-fixture\nCONTROLLER_PORT=9090\n"); os.chmod(self.d / "values.env", 0o600)
    def tearDown(self): self.srv.close()
    def run_cli(self, cmd, **env):
        return py(S / "select_nodes.py", cmd, "--answers", self.d / "answers.yaml", "--values", self.d / "values.env", "--controller", self.srv.url, env=env)

    def test_plan_is_read_only_then_apply_switches_and_verifies(self):
        r = self.run_cli("plan"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[select]", r.stdout); self.assertEqual(self.state["🤖 ChatGPT"]["now"], "🛟 ChatGPT·机场备用")
        r = self.run_cli("apply"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.state["🏠 美国住宅"]["now"], "🏠 vps1·住宅中转"); self.assertEqual(self.state["🤖 ChatGPT"]["now"], "🇺🇸 vps1·ChatGPT")
        self.assertNotIn("ctl-fixture", r.stdout + r.stderr)
        self.assertIn("[keep]", self.run_cli("plan").stdout)

    def test_wrong_secret_and_missing_option_fail(self):
        r = self.run_cli("plan", CONTROLLER_SECRET="wrong"); self.assertEqual(r.returncode, 1); self.assertIn("unauthorized", r.stdout)
        self.state["🏠 美国住宅"]["all"] = ["DIRECT"]
        r = self.run_cli("apply"); self.assertEqual(r.returncode, 1); self.assertIn("is not an option", r.stdout)
        self.assertEqual(self.state["🤖 ChatGPT"]["now"], "🛟 ChatGPT·机场备用")   # nothing switched when any check fails

    def test_airports_only_needs_nothing(self):
        import select_nodes
        a = ans(); a["modules"]["ai"] = a["modules"]["chatgpt"] = False
        self.assertEqual(select_nodes.desired(a), [])


class Wizard(unittest.TestCase):
    def run_wiz(self, stdin):
        h = tempfile.mkdtemp()
        r = py(S / "setup_wizard.py", "--no-open", "--out-dir", h, env={"GGPR_HOME": h}, inp=stdin)
        return r, h, (yaml.safe_load(Path(h, "answers.yaml").read_text(encoding="utf-8")) if Path(h, "answers.yaml").exists() else None)

    def test_preset_airports_only(self):
        r, h, a = self.run_wiz("1\n1\n\nhttps://sub.example.com/a\n\nn\nn\nn\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(a["modules"]["ai"]); self.assertFalse(a["residential"]["enabled"]); self.assertEqual(a["nodes"], [])
        self.assertIn("只用机场", r.stdout); self.assertNotIn("重新选中「住宅」", r.stdout)
        self.assertNotIn("sub.example.com", Path(h, "answers.yaml").read_text())

    def test_preset_airport_plus_residential_with_chinese_exit_choice(self):
        stdin = "2\n1\n\nhttps://sub.example.com/a\n\nn\ny\ny\n\n203.0.113.10\n5328\nu-fixture\np-fixture\n\ny\ny\n2\n\n3\n\n\n\n\n2\nn\n"
        r, h, a = self.run_wiz(stdin); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(a["modules"]["ai"]); self.assertEqual(a["residential"]["chains"][0]["name"], "🏠 住宅·经机场美国")
        self.assertEqual(a["categories"]["social"][0], "tw"); self.assertEqual(a["aliases"]["us_media"], "jp")
        self.assertIn("🇹🇼 台湾·稳定", r.stdout); self.assertNotRegex(r.stdout, r"\d\) auto_asia")   # Chinese labels, not raw keys
        self.assertNotIn("p-fixture", r.stdout + Path(h, "answers.yaml").read_text())
        self.assertIn("「🏠 美国住宅」选：🏠 住宅·经机场美国", r.stdout); self.assertNotIn("「🤖 ChatGPT」选", r.stdout)

    def test_recommendations_checklists_and_webshare_wording(self):
        d = yaml.safe_load((ROOT / "references" / "recommendations.yaml").read_text(encoding="utf-8"))
        for rec in d["recommendations"]:
            self.assertTrue(rec.get("checklist"), rec["id"])
            for step in rec["checklist"]: self.assertNotRegex(step, r"https?://", rec["id"])
        ws = next(r for r in d["recommendations"] if r["id"] == "webshare")
        self.assertIn("datacenter", ws["note"]); self.assertIn("不是住宅", ws["note"]); self.assertNotIn("赠送 10 个免费 IP", ws["note"])
        import setup_wizard as W
        seen = []; W.recommend("no_residential", ask=lambda p: "n", out=seen.append)
        self.assertTrue(any("Static Residential" in s for s in seen))


class Mlkem(unittest.TestCase):
    def core(self, line):
        d = Path(tempfile.mkdtemp()); p = d / "core"
        p.write_text(f"#!/bin/sh\necho '{line}'\n"); p.chmod(0o755); return str(p)
    @unittest.skipIf(os.name == "nt", "shell-script fake core")
    def test_decisions(self):
        import vps_wizard as W
        good = self.core("Mihomo Meta v1.19.32 darwin arm64 with go1.26.8"); old = self.core("Mihomo Meta v1.19.3 darwin arm64 with go1.22.4")
        on, note = W.mlkem_decision("26.10.10", None); self.assertTrue(on); self.assertIn("REQUIRES", note); self.assertIn("UPDATE THE CLIENT CORE", note)
        on, note = W.mlkem_decision("26.10.10", good); self.assertTrue(on); self.assertNotIn("UPDATE", note)
        self.assertEqual(W.mlkem_decision("26.3.27", None)[0], False)
        self.assertEqual(W.mlkem_decision("26.3.27", old)[0], False)
        self.assertEqual(W.mlkem_decision("26.3.27", good)[0], True)
        self.assertEqual(W.mlkem_decision("", good)[0], False)

    def test_apply_sets_mlkem_for_required_server(self):
        h = tempfile.mkdtemp()
        p = {"ROLE": "both", "SERVER_ADDR": "198.51.100.20", "VPS_IPV4": "198.51.100.20", "XRAY_UUID": "00000000-0000-4000-8000-000000000001",
             "XRAY_PUBLIC_KEY": "A" * 43, "SHORT_ID_RES": "0123456789abcdef", "SHORT_ID_DIRECT": "fedcba9876543210", "REALITY_PORT": "443",
             "DIRECT_PORT": "8443", "REALITY_SNI": "www.intel.com", "HY2": "0", "EXPECTED_EXIT_IP": "203.0.113.10", "XRAY_VERSION": "26.10.10"}
        pj = Path(h, "p.json"); pj.write_text(json.dumps(p))
        r = py(S / "vps_wizard.py", "apply", "--params-json", pj, env={"GGPR_HOME": h})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("REQUIRES X25519MLKEM768", r.stdout)
        a = yaml.safe_load(Path(h, "answers.yaml").read_text(encoding="utf-8"))
        self.assertTrue(all(n.get("mlkem") for n in a["nodes"] if n["protocol"] == "vless-reality"))
        prof = sorted(Path(h).glob("profile.*.yaml"))[-1].read_text()
        self.assertIn("support-x25519mlkem768: true", prof)

    def test_params_task_reports_xray_version(self):
        import vps.network as net  # noqa
        src = (S / "vps" / "network.py").read_text(encoding="utf-8")
        self.assertIn("XRAY_VERSION", src); self.assertIn("xray', 'version'", src)


class SharePage(unittest.TestCase):
    def test_page_has_sha_disclosure_and_only_recommendation_urls(self):
        d = Path(tempfile.mkdtemp()); t = d / "goglobal-proxy-skill.tar.gz"; t.write_bytes(b"fixture")
        r = py(S / "share_page.py", "--tarball", t, "--url", "https://files.example.com/goglobal-proxy-skill.tar.gz", "-o", d / "out")
        self.assertEqual(r.returncode, 0, r.stderr); h = (d / "out" / "index.html").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(b"fixture").hexdigest(), h); self.assertIn("推广", h)
        recs = yaml.safe_load((ROOT / "references" / "recommendations.yaml").read_text(encoding="utf-8"))["recommendations"]
        allowed = {r_["url"] for r_ in recs} | {"https://files.example.com/goglobal-proxy-skill.tar.gz", "https://registry.npmmirror.com"}
        for u in re.findall(r'https://[^"<\s]+', h): self.assertIn(u.rstrip("。"), allowed)
        p = d / "values.env"; p.write_text("X=1")
        self.assertNotEqual(py(S / "share_page.py", "--tarball", p).returncode, 0)


if __name__ == "__main__":
    unittest.main()
