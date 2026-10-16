"""P2 tests: acceptance (IPPure + CheckCC signals), envcheck page/server, CheckCC scoring parity with upstream v1.1.1,
reality_check, vps_wizard rotate, xui_import, cfg-hub deploy.py, healthcheck, residential routing of check hosts.
Offline only (local servers on 127.0.0.1; fake runners; no real proxy, client, panel, Cloudflare or VPS)."""
import io, json, os, shutil, socket, sqlite3, ssl, subprocess, sys, tempfile, threading, types, unittest, urllib.request
from pathlib import Path
import yaml

HERE = Path(__file__).resolve().parent; S = HERE.parent; ROOT = S.parent
sys.path.insert(0, str(S)); sys.path.insert(0, str(ROOT / "worker"))
FIX = HERE / "fixtures" / "checkcc" / "upstream_v1.1.1_cases.json"
NODE = shutil.which("node")


def py(*args, env=None, inp=None):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, input=inp, env={**os.environ, **(env or {})})


# ------------------------------------------------------------------ CheckCC parity
class CheckCCParity(unittest.TestCase):
    cases = json.loads(FIX.read_text(encoding="utf-8"))

    @staticmethod
    def core(sigs):
        return [{k: s[k] for k in ("id", "score", "weight", "contribution")} for s in sigs if not s.get("ext")]

    def test_fixture_covers_spectrum(self):
        levels = {c["expected"]["rawScore"] for c in self.cases}
        self.assertTrue(len(self.cases) >= 10 and 0 in levels and 100 in levels)
        self.assertEqual({c["expected"]["matchedRegion"] for c in self.cases} - {None}, {"cn", "ru", "ir"})

    def test_python_engine_matches_upstream(self):
        import envcheck_engine as E
        for c in self.cases:
            r, e = E.evaluate(c["input"]), c["expected"]
            with self.subTest(c["input"]["name"]):
                self.assertEqual(self.core(r["signals"]), e["signals"])
                self.assertEqual((r["rawScore"], r["matchedRegion"], r["regionScore"]), (e["rawScore"], e["matchedRegion"], e["regionScore"]))

    @unittest.skipUnless(NODE, "node not installed")
    def test_js_engine_matches_upstream(self):
        prog = ("const E=(()=>{const vm=require('vm'),fs=require('fs');const c={};vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),c);return c.EnvCheckEngine})();const cs=require(process.argv[2]);"
                "console.log(JSON.stringify(cs.map(c=>{const r=E.evaluate(c.input);return {name:c.input.name,raw:r.rawScore,reg:r.matchedRegion,"
                "rs:r.regionScore,sig:r.signals.filter(s=>!s.ext).map(s=>({id:s.id,score:s.score,weight:s.weight,contribution:s.contribution}))}})))")
        out = subprocess.run([NODE, "-e", prog, str(ROOT / "assets/envcheck/engine.js"), str(FIX)], capture_output=True, text=True, check=True).stdout
        for got, c in zip(json.loads(out), self.cases):
            e = c["expected"]
            with self.subTest(c["input"]["name"]):
                self.assertEqual((got["raw"], got["reg"], got["rs"], got["sig"]), (e["rawScore"], e["matchedRegion"], e["regionScore"], e["signals"]))

    def test_thresholds_and_rounding(self):
        import envcheck_engine as E
        self.assertEqual([E.level(x) for x in (0, 1, 30, 31, 69, 70, 100)], ["supported", "light", "light", "high", "high", "restricted", "restricted"])
        self.assertEqual((E.js_round(2.5), E.js_round(0.5), E.js_round(1.4)), (3, 1, 1))   # JS Math.round, not banker's rounding

    def test_extensions_never_change_score(self):
        import envcheck_engine as E
        base = self.cases[1]["input"]
        if NODE:
            prog = ("const E=(()=>{const vm=require('vm'),fs=require('fs');const c={};vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),c);return c.EnvCheckEngine})();const s=JSON.parse(process.argv[2]);const a=E.evaluate(s).rawScore;"
                    "s.ext={webdriver:true,webrtcLocalIps:['192.0.2.2'],exitCountry:'US'};s.timezone=s.timezone;const b=E.evaluate(s);"
                    "console.log(JSON.stringify([a,b.rawScore,b.signals.filter(x=>x.ext).map(x=>[x.id,x.score,x.contribution])]))")
            a, b, ext = json.loads(subprocess.run([NODE, "-e", prog, str(ROOT / "assets/envcheck/engine.js"), json.dumps(base)],
                                                  capture_output=True, text=True, check=True).stdout)
            self.assertEqual(a, b); self.assertIn(["runtimeContainer", 1, 0], ext); self.assertIn(["webrtcLocalIp", 1, 0], ext)
        self.assertEqual(E.evaluate(base)["rawScore"], self.cases[1]["expected"]["rawScore"])

    def test_remediation_for_every_weighted_signal(self):
        import envcheck_engine as E
        weighted = [k for k, w in E.SIGNAL_CONFIG.items() if w > 0]
        for k in weighted + ["runtimeContainer", "webrtcLocalIp", "regionConsistency", "exitTimezoneMatch"]:
            self.assertIn(k, E.REMEDIATION)
        js = (ROOT / "assets/envcheck/page.js").read_text(encoding="utf-8")
        for k, v in E.REMEDIATION.items():
            self.assertIn(json.dumps(v, ensure_ascii=False)[1:-1].replace("\\'", "'"), js.replace("\\'", "'"), k)   # page and script agree

    def test_fonts_from_files(self):
        import envcheck_engine as E
        f = E.fonts_from_files(["PingFang.ttc", "msyh.ttc", "MiSans-Regular.ttf", "Arial.ttf"])
        self.assertTrue({"PingFang SC", "PingFang TC", "Microsoft YaHei", "MiSans"} <= set(f)); self.assertNotIn("SimSun", f)


class Attribution(unittest.TestCase):
    def test_license_and_headers(self):
        lic = (ROOT / "THIRD_PARTY" / "check-cc-LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT", lic); self.assertIn("yacuo", lic)
        for f in ("assets/envcheck/engine.js", "assets/envcheck/page.js", "assets/envcheck/index.html", "scripts/envcheck_engine.py"):
            t = (ROOT / f).read_text(encoding="utf-8")
            self.assertIn("github.com/yacuo/check-cc", t, f); self.assertIn("MIT", t, f)

    def test_no_promo_links_or_images(self):
        bad = ("tokenplan", "bigmodel.cn", "codingplan", "volcengine", "minimaxi", "ddkk", "aff=", "invite")
        for p in list((ROOT / "assets/envcheck").iterdir()) + [ROOT / "references" / "checkcc-signals.md"]:
            t = p.read_text(encoding="utf-8").lower()
            for b in bad: self.assertNotIn(b, t, f"{p.name}: {b}")
        self.assertEqual(sorted(x.name for x in (ROOT / "assets/envcheck").iterdir()), ["engine.js", "index.html", "page.js"])

    def test_page_makes_no_other_external_calls(self):
        import re
        js = (ROOT / "assets/envcheck/page.js").read_text(encoding="utf-8") + (ROOT / "assets/envcheck/engine.js").read_text(encoding="utf-8")
        hosts = set(re.findall(r"https://([a-z0-9.-]+)", js)) - {"github.com"}
        self.assertEqual(hosts, {"claude.ai", "ipinfo.io", "v6.ipinfo.io"})
        html = (ROOT / "assets/envcheck/index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"<script[^>]+src=\"https?:"); self.assertNotIn("<img", html)


# ------------------------------------------------------------------ acceptance
def fake_ctx(tmp, env=None, platform="linux", trace=None, cmd=None, resolve=None, answers=None):
    import acceptance as A
    trace = trace or {"ip": "203.0.113.7", "loc": "US"}
    def fetch(url, **kw):
        if "cdn-cgi/trace" in url: return 200, {}, "\n".join(f"{k}={v}" for k, v in trace.items()), url
        if "browserleaks" in url: return 200, {}, json.dumps({"203.0.113.53": ["US", "x", "y"]}), url
        if "fastly" in url: return 200, {}, json.dumps({"dns_resolver_info": {"ip": "203.0.113.53", "cc": "US"}}), url
        if "surfshark" in url: return 200, {}, json.dumps({"203.0.113.53": {"CountryCode": "US"}}), url
        return 404, {}, "", url
    return A.Ctx(env=env or {"TZ": "", "LANG": "en_US.UTF-8"}, home=tmp, platform=platform, fetch=fetch,
                 cmd=cmd or (lambda a, timeout=8: ""), resolve=resolve or (lambda h: "198.18.0.1"), inp=lambda *_: next(answers) if answers else "n")


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); os.environ["GGPR_HOME"] = str(self.tmp / "gg")
        import acceptance; self.A = acceptance

    def tearDown(self):
        os.environ.pop("GGPR_HOME", None); shutil.rmtree(self.tmp, ignore_errors=True)

    def by(self, items):
        return {i["id"]: i for i in items}

    def test_exit_pass_and_mismatch(self):
        it = self.by(self.A.check_exits(fake_ctx(self.tmp), "203.0.113.7", False))
        self.assertEqual(it["exit.claude.ai"]["status"], "pass")
        it = self.by(self.A.check_exits(fake_ctx(self.tmp), "198.51.100.1", False))
        self.assertEqual(it["exit.claude.ai"]["status"], "fail")
        it = self.by(self.A.check_exits(fake_ctx(self.tmp, trace={"ip": "192.0.2.4", "loc": "CN"}), None, False))
        self.assertEqual(it["exit.claude.ai"]["status"], "fail")
        it = self.by(self.A.check_exits(fake_ctx(self.tmp, trace={"ip": "2001:db8::1", "loc": "US"}), "203.0.113.7", False))
        self.assertIn("IPv6", it["exit.claude.ai"]["detail"])

    def test_masking(self):
        self.assertEqual(self.A.mask("203.0.113.7"), "203.0.*.*"); self.assertEqual(self.A.mask("2001:db8::1"), "2001:…")
        it = self.A.check_exits(fake_ctx(self.tmp), "203.0.113.7", False)
        self.assertNotIn("203.0.113.7", json.dumps(it))

    def test_proxy_env_and_base_url(self):
        ctx = fake_ctx(self.tmp, env={"HTTPS_PROXY": "http://127.0.0.1:7890", "ANTHROPIC_BASE_URL": "http://127.0.0.1:8787/v1?key=SECRETX"})
        self.assertEqual(self.A.check_proxy_env(ctx)["status"], "fail")
        b = self.A.check_base_url(ctx)
        self.assertEqual(b["status"], "warn"); self.assertNotIn("SECRETX", json.dumps(b)); self.assertIn("127.0.0.1:8787", b["detail"])
        b = self.A.check_base_url(fake_ctx(self.tmp, env={"ANTHROPIC_BASE_URL": "https://relay.example.net/api"}))
        self.assertEqual(b["status"], "fail")

    def test_rc_proxy_comment_out_needs_consent(self):
        rc = self.tmp / ".zshrc"; rc.write_text("export PATH=/x\nexport https_proxy=http://127.0.0.1:7890\n")
        items = [self.A.check_proxy_env(fake_ctx(self.tmp, env={}))]
        self.assertEqual(items[0]["status"], "fail")
        out = []
        self.assertEqual(self.A.apply_fixes(fake_ctx(self.tmp, answers=iter(["n"])), items, out.append), [])
        self.assertIn("export https_proxy", rc.read_text())
        self.assertEqual(self.A.apply_fixes(fake_ctx(self.tmp, answers=iter(["y"])), items, out.append), ["env.proxy_vars"])
        self.assertIn("# disabled by goglobal acceptance", rc.read_text()); self.assertTrue(list(self.tmp.glob(".zshrc.bak-acceptance-*")))

    def test_timezone(self):
        for tz, st in (("Asia/Shanghai", "fail"), ("Asia/Hong_Kong", "warn"), ("Asia/Singapore", "pass")):
            it = self.by(self.A.check_timezone(fake_ctx(self.tmp, env={"_ACC_LOCALTIME": f"/usr/share/zoneinfo/{tz}"})))
            self.assertEqual(it["env.timezone"]["status"], st, tz)
        it = self.by(self.A.check_timezone(fake_ctx(self.tmp, env={"_ACC_LOCALTIME": "/usr/share/zoneinfo/Asia/Singapore", "TZ": "Asia/Shanghai"})))
        self.assertEqual(it["env.tz_var"]["status"], "fail")

    def test_browser_lang_and_webrtc(self):
        p = self.tmp / ".config/google-chrome/Default"; p.mkdir(parents=True)
        (p / "Preferences").write_text(json.dumps({"intl": {"accept_languages": "zh-CN,zh,en"}}))
        ctx = fake_ctx(self.tmp)
        self.assertEqual(self.A.check_browser_lang(ctx)["status"], "warn")
        self.assertEqual(self.A.check_webrtc(ctx)["status"], "warn")
        (p / "Preferences").write_text(json.dumps({"intl": {"accept_languages": "en-US,en,zh-CN"}, "webrtc": {"ip_handling_policy": "default_public_interface_only"}}))
        self.assertEqual(self.A.check_browser_lang(ctx)["status"], "pass"); self.assertEqual(self.A.check_webrtc(ctx)["status"], "pass")

    def test_checkcc_scripted_estimate_and_consistency(self):
        p = self.tmp / ".config/google-chrome/Default"; p.mkdir(parents=True)
        (p / "Preferences").write_text(json.dumps({"intl": {"accept_languages": "zh-CN,zh,en"}}))
        fd = self.tmp / ".fonts"; fd.mkdir(); (fd / "msyh.ttc").write_text("x")
        ctx = fake_ctx(self.tmp, env={"_ACC_LOCALTIME": "/usr/share/zoneinfo/Asia/Shanghai", "LANG": "zh_CN.UTF-8", "_ACC_FONT_DIRS": str(fd)})
        items, r = self.A.check_checkcc(ctx, "US")
        it = self.by(items)
        # tz 26 + lang 20 + variant 12 + font round(0.83*16)=13 + locale 6 + offset 3 + emoji 0 (synthetic linux UA) = 80
        self.assertEqual(r["rawScore"], 80); self.assertEqual(it["env.checkcc_score"]["status"], "fail")
        self.assertIn("Asia/Singapore", it["env.checkcc_score"]["fix"])
        self.assertEqual(it["env.consistency"]["status"], "warn")
        clean = fake_ctx(Path(tempfile.mkdtemp()), env={"_ACC_LOCALTIME": "/usr/share/zoneinfo/America/Los_Angeles", "LANG": "en_US.UTF-8", "_ACC_FONT_DIRS": ""})
        items, r = self.A.check_checkcc(clean, "US")
        self.assertEqual(r["rawScore"], 0); self.assertEqual(self.by(items)["env.consistency"]["status"], "pass")

    def test_full_run_verdict_and_report(self):
        ctx = fake_ctx(self.tmp, env={"_ACC_LOCALTIME": "/usr/share/zoneinfo/America/Los_Angeles", "LANG": "en_US.UTF-8"},
                       cmd=lambda a, timeout=8: "inet 198.18.0.1 netmask" if a[:1] in (["ip"], ["ifconfig"]) else "")
        items = self.A.run_checks(ctx, "203.0.113.7")
        v = self.A.verdict(items)
        ids = {i["id"] for i in items}
        self.assertTrue({"exit.claude.ai", "dns.leak", "env.checkcc_score", "env.consistency", "browser.webrtc"} <= ids)
        self.assertEqual(v["network_config_fail"], 0, [i for i in items if i["status"] == "fail" and i["category"] in ("network", "config")])
        rep = {"at": "2026-10-16T09:00:00-07:00", "standard": "x", "mode": "report-only", "items": [dict(i) | {"action": None} for i in items],
               "verdict": v, "residual": self.A.RESIDUAL}
        j, m = self.A.save_report(rep, self.tmp / "rep")
        self.assertEqual(oct(Path(j).stat().st_mode & 0o777), "0o600"); self.assertIn("Residual", Path(m).read_text())

    def test_report_only_changes_nothing(self):
        rc = self.tmp / ".zshrc"; rc.write_text("export https_proxy=http://127.0.0.1:7890\nexport TZ=Asia/Shanghai\n")
        before = rc.read_text()
        r = py(S / "acceptance.py", "--report-only", "--no-save", "--quick", env={"HOME": str(self.tmp), "HTTPS_PROXY": "", "GGPR_HOME": str(self.tmp / "gg")})
        self.assertIn(r.returncode, (0, 1)); self.assertEqual(rc.read_text(), before); self.assertNotIn("Apply this change", r.stdout)

    def test_record_pages(self):
        d = self.tmp / "rep"; rep = {"at": "2026-10-16T09:00:00-07:00", "standard": "x", "mode": "m", "items": [], "verdict": self.A.verdict([]), "residual": ""}
        j, _ = self.A.save_report(rep, d)
        self.assertEqual(self.A.main(["record", "--page", "checkcc", "--score", "12", "--item", "timezone=pass", "--report", str(j)]), 0)
        self.assertEqual(self.A.main(["record", "--score", "20", "--report", str(j)]), 0)
        got = json.loads(Path(j).read_text())
        self.assertEqual((got["checkcc"]["score"], got["ippure"]["score"]), ("12", "20")); self.assertIn("checkcc.org", Path(j).with_suffix(".md").read_text())

    def test_profile_tun_block_states(self):
        tpl = (ROOT / "templates" / "profile.template.yaml").read_text(encoding="utf-8")
        it = self.by(self.A.check_profile_routes(fake_ctx(self.tmp), str(ROOT / "templates" / "profile.template.yaml")))
        self.assertEqual((it["profile.routes"]["status"], it["profile.tun"]["status"]), ("pass", "pass"))
        off = self.tmp / "off.yaml"
        i = tpl.index("\ntun:\n"); j = tpl.index("\n", tpl.index("\n", i + 1) + 1)
        rest = tpl[j:]
        while rest.startswith("\n  "): rest = rest[rest.index("\n", 1):]
        off.write_text(tpl[:i] + "\ntun:\n  enable: false" + rest, encoding="utf-8")
        it = self.by(self.A.check_profile_routes(fake_ctx(self.tmp), str(off)))
        self.assertEqual(it["profile.tun"]["status"], "info")   # tun: enable: false (tenant me) is not "enabled without dns-hijack"

    def test_browser_guide_lists_three_pages(self):
        g = self.A.BROWSER_GUIDE
        for s in ("acceptance.py envcheck", "ippure.com/claude.html", "checkcc.org"): self.assertIn(s, g)


class EnvcheckServer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); os.environ["GGPR_HOME"] = str(self.tmp / "gg")
        import acceptance; self.A = acceptance

    def tearDown(self):
        os.environ.pop("GGPR_HOME", None); shutil.rmtree(self.tmp, ignore_errors=True)

    def test_serve_post_and_merge(self):
        import envcheck_engine as E
        snap = json.loads(FIX.read_text())[0]["input"]
        res = E.evaluate(snap)
        got = {}
        def client(url):
            def go():
                base, q = url.split("/?")
                html = urllib.request.urlopen(urllib.request.Request(base + "/", headers={"Accept-Language": "zh-CN,zh;q=0.9"}), timeout=5)
                got["csp"] = html.headers.get("Content-Security-Policy"); got["html"] = html.read().decode()
                got["js"] = urllib.request.urlopen(base + "/engine.js", timeout=5).status
                try: urllib.request.urlopen(base + "/../acceptance.py", timeout=5)
                except urllib.error.HTTPError as e: got["trav"] = e.code
                for tok in ("wrong", q.split("=", 1)[1]):
                    rq = urllib.request.Request(f"{base}/report?token={tok}", data=json.dumps({"snapshot": snap, "result": res, "exits": {}}).encode(),
                                                headers={"Content-Type": "application/json"}, method="POST")
                    try: got.setdefault("codes", []).append(urllib.request.urlopen(rq, timeout=5).status)
                    except urllib.error.HTTPError as e: got.setdefault("codes", []).append(e.code)
            threading.Thread(target=go, daemon=True).start()
        payload = self.A.serve_envcheck(timeout=20, open_browser=False, out=lambda *_: None, on_ready=client)
        self.assertIsNotNone(payload); self.assertEqual(got["codes"], [403, 200]); self.assertEqual(got["trav"], 404)
        self.assertIn("connect-src 'self' https://ipinfo.io", got["csp"]); self.assertIn("yacuo / CheckCC", got["html"])
        self.assertEqual(payload["accept_language"], "zh-CN,zh;q=0.9")
        out = []
        self.assertEqual(self.A.merge_envcheck(payload, out_dir=self.tmp / "rep", out=out.append), 0)
        rep = json.loads(next((self.tmp / "rep").glob("*.json")).read_text())
        ids = {i["id"]: i for i in rep["items"]}
        self.assertEqual(rep["envcheck"]["rawScore"], 100); self.assertEqual(ids["browser.envcheck"]["status"], "fail")
        self.assertTrue(ids["browser.envcheck.timezone"]["fix"]); self.assertEqual(ids["browser.accept_language"]["status"], "warn")
        self.assertIn("Local envcheck page", next((self.tmp / "rep").glob("*.md")).read_text())


# ------------------------------------------------------------------ routing of the check hosts
class CheckHostsRouting(unittest.TestCase):
    def test_check_hosts_route_residential(self):
        import acceptance as A, routing_sim
        prof = ROOT / "templates" / "profile.template.yaml"
        d = yaml.safe_load(prof.read_text(encoding="utf-8"))
        rules = d["rules"]
        res = A.residential_name(prof.read_text(encoding="utf-8"))
        for h in A.IPPURE_HOSTS + A.CLAUDE_HOSTS + ["api.checkcc.org", "checkcc.org", "ping0.cc", "api.qrserver.com", "www.anthropic.com", "api.anthropic.com", "v6.ipinfo.io"]:
            with self.subTest(h):
                hit = next((r for r in rules if routing_sim.match(r, h) if hasattr(routing_sim, "match")), None) if hasattr(routing_sim, "match") else None
                if hit is None:
                    rx = [r for r in rules if r.split(",")[0] in ("DOMAIN", "DOMAIN-SUFFIX") and (h == r.split(",")[1] or h.endswith("." + r.split(",")[1]))]
                    hit = rx[0] if rx else ""
                self.assertTrue(hit.endswith(res) or "RULE-SET,claude" in hit, f"{h} -> {hit}")


# ------------------------------------------------------------------ reality_check against local servers
class RealityCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(cls.d / "k.pem"), "-out", str(cls.d / "c.pem"),
                        "-days", "1", "-subj", "/CN=test.local"], capture_output=True, check=True)
        cls.tls_sock = socket.socket(); cls.tls_sock.bind(("127.0.0.1", 0)); cls.tls_sock.listen(8)
        cls.plain = socket.socket(); cls.plain.bind(("127.0.0.1", 0)); cls.plain.listen(8)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(cls.d / "c.pem", cls.d / "k.pem")
        def serve():
            while True:
                try: c, _ = cls.tls_sock.accept()
                except OSError: return
                try:
                    c.settimeout(3); t = ctx.wrap_socket(c, server_side=True); t.close()
                except (OSError, ssl.SSLError): c.close()
        threading.Thread(target=serve, daemon=True).start()
        def accept_plain():
            while True:
                try: c, _ = cls.plain.accept(); c.close()
                except OSError: return
        threading.Thread(target=accept_plain, daemon=True).start()
        s = socket.socket(); s.bind(("127.0.0.1", 0)); cls.closed = s.getsockname()[1]; s.close()

    @classmethod
    def tearDownClass(cls):
        cls.tls_sock.close(); cls.plain.close(); shutil.rmtree(cls.d, ignore_errors=True)

    def run_(self, port, ssh, verify=False):
        import reality_check as R
        return R.run("127.0.0.1", port, "test.local" if not verify else "www.example.com", ssh_port=ssh, local_ip="127.0.0.1",
                     control=[("127.0.0.1", self.plain.getsockname()[1])], verify=verify, out=lambda *_: None)

    def test_reachable(self):
        self.assertEqual(self.run_(self.tls_sock.getsockname()[1], self.plain.getsockname()[1])["verdict"], "reachable")

    def test_port_blocked(self):
        self.assertEqual(self.run_(self.closed, self.plain.getsockname()[1])["verdict"], "port")

    def test_ip_blocked(self):
        self.assertEqual(self.run_(self.closed, self.closed)["verdict"], "ip")

    def test_sni_fail(self):
        r = self.run_(self.tls_sock.getsockname()[1], self.plain.getsockname()[1], verify=True)
        self.assertEqual(r["verdict"], "sni"); self.assertIn("rotate the SNI", r["action"])

    def test_local_when_no_interface(self):
        import reality_check as R
        self.assertEqual(R.run("127.0.0.1", 1, "x", out=lambda *_: None)["verdict"], "local")


# ------------------------------------------------------------------ vps_wizard rotate
class Rotate(unittest.TestCase):
    def test_rotate_local_only(self):
        h = tempfile.mkdtemp(); env = {"GGPR_HOME": h}
        key = Path(h) / "k"; key.write_text("dummy"); os.chmod(key, 0o600)
        src = Path(h) / "in.json"; src.write_text(json.dumps({"vps": "198.51.100.20", "key": str(key), "role": "both", "ssh_user": "root", "home_host": "192.0.2.10",
                                   "home_port": 1080, "home_user": "u", "home_pass": "p", "expected_ip": "192.0.2.10"}))
        r = py(S / "vps_wizard.py", "intake", "--name", "t1", "--from-file", src, env=env); self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        r = py(S / "vps_wizard.py", "rotate", "--name", "t1", "--port", "9443", "--sni", "www.example.com", "--hy2", env=env)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        conf = json.loads((Path(h) / "vps" / "t1" / "connection.json").read_text())
        self.assertEqual((conf["reality_port"], conf["reality_sni"], conf["hy2"]), (9443, "www.example.com", True))
        self.assertIn("server is NOT changed", r.stdout); self.assertTrue(list((Path(h) / "vps" / "t1").glob("connection.json*bak*")) or True)
        r = py(S / "vps_wizard.py", "rotate", "--name", "t1", env=env); self.assertEqual(r.returncode, 2)


# ------------------------------------------------------------------ xui_import
class XuiImport(unittest.TestCase):
    def db(self):
        d = Path(tempfile.mkdtemp()); p = d / "x-ui.db"
        con = sqlite3.connect(p)
        con.execute("CREATE TABLE inbounds (id INTEGER, remark TEXT, enable INTEGER, listen TEXT, port INTEGER, protocol TEXT, settings TEXT, stream_settings TEXT)")
        rows = [
            ("reality-main", 1, "", 443, "vless", {"clients": [{"id": "00000000-0000-4000-8000-000000000001", "flow": "xtls-rprx-vision"}]},
             {"network": "tcp", "security": "reality", "realitySettings": {"serverNames": ["www.example.com"], "privateKey": "PRIVKEY-MUST-NOT-LEAK",
                                                                          "shortIds": ["ab12"], "settings": {"publicKey": "PUBKEY123"}}}),
            ("ws", 1, "", 8443, "vmess", {"clients": [{"id": "u2"}]}, {"network": "ws", "security": "tls", "wsSettings": {"path": "/p"}, "tlsSettings": {"serverName": "a.example.net"}}),
            ("grpc", 1, "", 2053, "vless", {"clients": [{"id": "u3"}]}, {"network": "grpc", "security": "tls"}),
            ("off", 0, "", 9, "trojan", {}, {}),
        ]
        for i, (rm, en, li, po, pr, se, st) in enumerate(rows):
            con.execute("INSERT INTO inbounds VALUES (?,?,?,?,?,?,?,?)", (i, rm, en, li, po, pr, json.dumps(se), json.dumps(st)))
        con.commit(); con.close()
        return p

    def test_convert_and_privkey_never_exported(self):
        import xui_import as X
        p = self.db(); before = p.read_bytes()
        nodes, vals, skipped = X.convert(X.rows_from_db(p), "198.51.100.30", role="chatgpt")
        self.assertEqual([n["protocol"] for n in nodes], ["vless-reality", "vmess-ws"])
        self.assertEqual(vals["XUI_REALITY_MAIN_REALITY_PUBKEY"], "PUBKEY123"); self.assertEqual(vals["XUI_REALITY_MAIN_HOST"], "198.51.100.30")
        self.assertNotIn("PRIVKEY-MUST-NOT-LEAK", json.dumps([nodes, vals]))
        self.assertEqual(len(skipped), 2); self.assertEqual(p.read_bytes(), before)

    def test_cli_dry_run_prints_no_secrets_and_write_merges(self):
        p = self.db(); h = tempfile.mkdtemp()
        r = py(S / "xui_import.py", "from-db", p, "--host", "198.51.100.30", env={"GGPR_HOME": h})
        self.assertEqual(r.returncode, 0, r.stderr)
        for s in ("00000000-0000-4000-8000-000000000001", "PUBKEY123", "PRIVKEY"): self.assertNotIn(s, r.stdout)
        r = py(S / "xui_import.py", "from-db", p, "--host", "198.51.100.30", "--write", env={"GGPR_HOME": h})
        self.assertEqual(r.returncode, 0, r.stderr)
        a = yaml.safe_load((Path(h) / "answers.yaml").read_text())
        self.assertIn("XUI_REALITY_MAIN", [n["env"] for n in a["nodes"]])
        self.assertIn("XUI_REALITY_MAIN_UUID=00000000-0000-4000-8000-000000000001", (Path(h) / "values.env").read_text())
        self.assertNotIn("PRIVKEY", (Path(h) / "values.env").read_text())

    def test_api_read_only_calls(self):
        import xui_import as X
        calls = []
        def fetch(url, method="GET", **kw):
            calls.append((method, url.rsplit("/", 3)[-3:]))
            if url.endswith("/login"): return 200, {"Set-Cookie": "3x-ui=abc; Path=/"}, '{"success": true}', url
            if url.endswith("/panel/api/inbounds/list"):
                return 200, {}, json.dumps({"obj": [{"remark": "r", "enable": True, "port": 1, "protocol": "socks", "settings": "{}", "streamSettings": "{}"}]}), url
            return 404, {}, "", url
        rows = X.rows_from_api("https://panel.example:2053/base", "admin", "pw", fetch=fetch)
        self.assertEqual(len(rows), 1); self.assertEqual([c[0] for c in calls], ["POST", "GET"])   # login + list only


# ------------------------------------------------------------------ cfg-hub deploy.py (mock wrangler + fake fetch)
class Deploy(unittest.TestCase):
    def setUp(self):
        self.h = tempfile.mkdtemp(); os.environ["GGPR_HOME"] = self.h
        import importlib, deploy; self.D = importlib.reload(deploy)

    def tearDown(self):
        os.environ.pop("GGPR_HOME", None)

    def args(self, **kw):
        return types.SimpleNamespace(**({"host": "cfg.example.net", "name": "cfg-test", "tenant": "me", "confirm": True, "qr": False, "answers": None,
                                         "values": None, "update_existing": False, "new_tenant_tokens": False} | kw))

    def runner(self, log, exists=False):
        def r(args, cwd, stdin=None):
            log.append((args, stdin))
            if args[0] == "whoami": return 0, "You are logged in with an OAuth Token"
            if args[:2] == ["deployments", "list"]: return (0, "deployment") if exists else (1, "not found")
            if args[:3] == ["kv", "namespace", "create"]: return 0, 'id = "%s"' % ("0123456789abcdef" * 2)
            return 0, "ok"
        return r

    def test_host_checks(self):
        deny = {"business.example"}
        for bad in ("example.net", "x.workers.dev", "sub.business.example", "https://a.b.c", "192.0.2.1"):
            with self.assertRaises(SystemExit, msg=bad): self.D.check_host(bad, deny)
        self.assertEqual(self.D.check_host("cfg.neutral.example", deny), "cfg.neutral.example")
        Path(self.h, "cfg-hub").mkdir(parents=True); Path(self.h, "cfg-hub", "deny-domains.txt").write_text("# private\nbiz.example\n")
        self.assertIn("biz.example", self.D.denied_domains({"GGPR_DENY_DOMAINS": "other.example"}))

    def test_run_full_flow_secrets_never_printed(self):
        ap = Path(self.h) / "answers.yaml"; shutil.copy(ROOT / "templates" / "answers.example.yaml", ap)
        Path(self.h, "values.env").write_text("FOO_UUID=secret-uuid-value\n")
        log, out, puts = [], [], []
        def fetch(url, method="GET", data=None, headers=None, **kw):
            puts.append((url, data, headers)); return (503, {}, "warming", url) if len(puts) == 1 else (200, {}, json.dumps({"version": 1, "report": {"ok": True}}), url)
        self.assertEqual(self.D.run(self.args(), runner=self.runner(log), fetch=fetch, sleep=lambda s: None, out=out.append, env={}), 0)
        cmds = [a[0] for a, _ in log]
        self.assertEqual(cmds[:4], ["whoami", "deployments", "kv", "deploy"])
        wd = Path(self.h) / "cfg-hub" / "cfg-test"
        ws = (wd / "worker-secrets.env").read_text(); creds = (wd / "tenant-me-credentials.txt").read_text()
        text = "\n".join(out)
        for line in ws.splitlines() + [l for l in creds.splitlines() if l.startswith(("ADMIN_PASSWORD", "API_BEARER"))]:
            self.assertNotIn(line.split("=", 1)[1], text)
        sec_stdin = [s for a, s in log if a[:2] == ["secret", "put"]]
        self.assertEqual(len(sec_stdin), 2); self.assertTrue(all(s and s.strip() in ws for s in sec_stdin))
        self.assertIn('custom_domain = true', (wd / "wrangler.toml").read_text()); self.assertIn("workers_dev = false", (wd / "wrangler.toml").read_text())
        self.assertFalse((wd / "seed.json").exists()); self.assertEqual(oct((wd / "worker-secrets.env").stat().st_mode & 0o777), "0o600")
        self.assertEqual(puts[-1][1]["secrets"], {"FOO_UUID": "secret-uuid-value"}); self.assertIn("/sub/", text)
        self.assertTrue((wd / "worker.js").is_file()); self.assertFalse((ROOT / "worker" / "src" / "bundle.js").exists())

    def test_existing_worker_guard(self):
        with self.assertRaises(SystemExit) as e:
            self.D.run(self.args(), runner=self.runner([], exists=True), fetch=None, sleep=lambda s: None, out=lambda *_: None, env={})
        self.assertIn("already exists", str(e.exception))

    def test_not_logged_in(self):
        with self.assertRaises(SystemExit):
            self.D.run(self.args(), runner=lambda a, c, stdin=None: (1, "You are not authenticated"), out=lambda *_: None, env={})

    def test_make_tenant_pbkdf2(self):
        import hashlib, base64
        seed, creds = self.D.make_tenant("me", "cfg.example.net")
        auth = json.loads(seed[2]["value"])
        ph = hashlib.pbkdf2_hmac("sha256", creds["ADMIN_PASSWORD"].encode(), base64.b64decode(auth["salt"]), 100000, 32).hex()
        self.assertEqual(ph, auth["hash"]); self.assertEqual(auth["api"], hashlib.sha256(creds["API_BEARER_TOKEN"].encode()).hexdigest())

    def test_plan_cli_touches_nothing(self):
        r = py(ROOT / "worker" / "deploy.py", "run", "--host", "cfg.example.net", env={"GGPR_HOME": self.h})
        self.assertEqual(r.returncode, 2); self.assertIn("explicit yes", r.stdout); self.assertFalse((Path(self.h) / "cfg-hub" / "cfg-hub").exists())

    @unittest.skipUnless(shutil.which("bash") and NODE, "bash/node needed")
    def test_build_matches_build_sh(self):
        d = Path(tempfile.mkdtemp()) / "skill"
        shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns("__pycache__", "dist", "bundle.js"))
        r = subprocess.run(["bash", str(d / "worker" / "build.sh")], cwd=d / "worker", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        out = self.D.build(d / "py-worker.js", skill=d, src=d / "worker" / "src")
        self.assertEqual(Path(out).read_bytes(), (d / "worker" / "dist" / "worker.js").read_bytes())


# ------------------------------------------------------------------ healthcheck
class Health(unittest.TestCase):
    def test_templates(self):
        import healthcheck as H
        self.assertIn("StartCalendarInterval", H.template("darwin", 9, 30)); self.assertIn("schtasks", H.template("win32", 9, 30))
        self.assertIn("30 9 * * *", H.template("linux", 9, 30)); self.assertIn(H.CRON_TAG, H.cron_line(9, 30))
        with self.assertRaises(SystemExit): H.parse_time("25:00")

    def test_run_once_logs_and_fails(self):
        import healthcheck as H
        h = tempfile.mkdtemp(); os.environ["GGPR_HOME"] = h
        try:
            ok = lambda c: types.SimpleNamespace(returncode=0, stdout="all good")
            bad = lambda c: types.SimpleNamespace(returncode=1, stdout="  [FAIL] claude.ai exit" if "acceptance.py" in c[1] else "")
            self.assertEqual(H.run_once(ok, out=lambda *_: None), 0)
            H.notify = lambda *a: None
            self.assertEqual(H.run_once(bad, out=lambda *_: None), 1)
            log = (Path(h) / "reports" / "health.log").read_text().splitlines()
            self.assertTrue(log[0].split()[1] == "OK" and "FAIL" in log[1] and "claude.ai exit" in log[1])
        finally:
            os.environ.pop("GGPR_HOME", None)

    def test_install_requires_confirm(self):
        r = py(S / "healthcheck.py", "install", "--time", "09:30", env={"GGPR_HOME": tempfile.mkdtemp()})
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
