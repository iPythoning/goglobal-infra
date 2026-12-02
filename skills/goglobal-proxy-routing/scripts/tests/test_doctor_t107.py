"""doctor: client override check (FlClash 0.9.0 picked keys) and controller checks (rule-provider status, empty groups)."""
import json, sys, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
import doctor

PROF = """dns:
  enable: true
  nameserver: ['https://1.1.1.1/dns-query#G']
  nameserver-policy: {'geosite:cn,private': ['https://223.5.5.5/dns-query']}
  respect-rules: true
  enhanced-mode: fake-ip
find-process-mode: always
sniffer: {enable: true}
"""


def lines(fn):
    out = []; r = doctor.Report(out.append); fn(r); return r, "\n".join(out)


class Overrides(unittest.TestCase):
    def test_same_config_ok(self):
        r, o = lines(lambda r: doctor.check_client_overrides(r, PROF, PROF + "mode: rule\n"))
        self.assertEqual(r.fails, 0, o)

    def test_dns_override_fails_without_values(self):
        cli = PROF.replace("https://1.1.1.1/dns-query#G", "https://secret-resolver.example/dns-query").replace("always", "off")
        r, o = lines(lambda r: doctor.check_client_overrides(r, PROF, cli))
        self.assertEqual(r.fails, 1); self.assertIn("dns.nameserver", o); self.assertIn("find-process-mode", o)
        self.assertNotIn("secret-resolver", o)

    def test_sniffer_override_warns(self):
        r, o = lines(lambda r: doctor.check_client_overrides(r, PROF, PROF.replace("sniffer: {enable: true}", "sniffer: {enable: false}")))
        self.assertEqual(r.fails, 0); self.assertIn("sniffer.enable", o)


def fake(prov, prox):
    def f(url, **kw):
        if url.endswith("/providers/rules"): return 200, {}, json.dumps({"providers": prov}), url
        if url.endswith("/proxies"): return 200, {}, json.dumps({"proxies": prox}), url
        return 404, {}, "", url
    return f


class Controller(unittest.TestCase):
    NOW = 1792300000  # 2026-10-17

    def test_healthy(self):
        prov = {"openai": {"ruleCount": 22, "updatedAt": "2026-10-17T01:00:00.000Z"}}
        prox = {"G": {"type": "Selector", "now": "n1", "all": ["n1", "n2"]}, "GLOBAL": {"all": []}, "n1": {"type": "Vless"}}
        r, o = lines(lambda r: doctor.check_controller(r, "http://c", fetch=fake(prov, prox), now=self.NOW))
        self.assertEqual(r.fails, 0, o)

    def test_empty_provider_and_group(self):
        prov = {"claude": {"ruleCount": 0, "updatedAt": "2026-10-01T01:00:00.000Z"}, "ok": {"ruleCount": 3, "updatedAt": "2026-10-10T00:00:00Z"}}
        prox = {"P": {"type": "URLTest", "now": "COMPATIBLE", "all": ["COMPATIBLE"]},
                "Q": {"type": "Selector", "now": "REJECT", "all": ["REJECT"]}}
        r, o = lines(lambda r: doctor.check_controller(r, "http://c", fetch=fake(prov, prox), now=self.NOW))
        self.assertEqual(r.fails, 2, o); self.assertIn("claude", o); self.assertIn("P, Q", o); self.assertIn(">3 days", o)


if __name__ == "__main__":
    unittest.main()
