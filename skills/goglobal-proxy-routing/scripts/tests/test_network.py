#!/usr/bin/env python3
# Derived from liseami/CCBaga skills/ccbaga-network/scripts/test_network.py (MIT, commit 30a171f; see THIRD_PARTY/).
# Adapted to scripts/vps/network.py (roles, generic keys, private dir); purchase-link test removed; ssh-dependent tests
# skip when OpenSSH is absent; new: role validation, existing-stack refusal, SNI pick, server-config generation.
# Offline only: never connects to a real VPS or uses real credentials.
import importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('network', SCRIPTS / 'vps' / 'network.py')
n = importlib.util.module_from_spec(spec); spec.loader.exec_module(n)
SETUP = (SCRIPTS / 'vps' / 'setup-vps.sh').read_text(encoding='utf-8')
HAVE_SSH = shutil.which('ssh-keygen') is not None and shutil.which('ssh') is not None


def block(marker):
    m = re.search(r"# >>> %s.*?\n(.*?)# <<< %s" % (marker, marker), SETUP, re.S)
    return m.group(1)


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ggpr-net-test-'); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        os.environ['GGPR_HOME'] = str(self.root / 'home')

    def config(self, role='residential_relay'):
        c = {'vps': 'vps.example.com', 'key': '/tmp/id_ed25519', 'role': role}
        if role != 'chatgpt':
            c.update({'home_host': '203.0.113.1', 'home_port': 5328, 'expected_ip': '203.0.113.1', 'home_user': 'fixture-user', 'home_pass': 'fixture-secret'})
        return c

    def test_no_purchase_links_in_network_layer(self):
        src = (SCRIPTS / 'vps' / 'network.py').read_text(encoding='utf-8')
        self.assertNotIn('providers.json', src.replace('# Derived', ''))  # header mention only
        self.assertFalse(hasattr(n, 'provider_url'))
        self.assertNotRegex(src + SETUP, r'aff\.php|referral_code=|[?&]aff=')

    def test_deploy_payload_is_read_as_utf8_and_has_no_http_subscription(self):
        self.assertIn('set -euo pipefail', SETUP)
        self.assertNotIn('http.server', SETUP); self.assertNotIn('CC_SUB_URL', SETUP)
        self.assertIn('FORCE_EXISTING', SETUP); self.assertIn('ubuntu:24.04', SETUP)
        self.assertNotIn('stripe.com', SETUP)   # payments must exit at the residential IP, no VPS-direct exception

    def test_roles_and_validation(self):
        for role in n.ROLES:
            c = n.validate_config(self.config(role)); self.assertEqual(c['role'], role)
        self.assertEqual(n.validate_config(self.config('both'))['direct_port'], 8443)
        self.assertEqual(n.validate_config(self.config('chatgpt'))['direct_port'], 443)
        bad = [{**self.config(), 'role': 'proxy'}, {**self.config(), 'home_port': 0}, {k: v for k, v in self.config().items() if k != 'home_pass'},
               {**self.config(), 'expected_ip': 16909060}, {**self.config(), 'reality_sni': 'www.microsoft.com'},
               {**self.config('both'), 'direct_port': 443}, {**self.config(), 'ssh_user': 'root;id'}, {**self.config(), 'extra': 1}]
        for conf in bad:
            with self.assertRaises(ValueError, msg=str(conf)): n.validate_config(dict(conf))

    def test_config_is_private_and_rejects_link_or_command_host(self):
        path = self.root / 'p' / 'connection.json'
        n.configure(path, io.StringIO(json.dumps(self.config())))
        self.assertEqual(n.read_config(path)['home_pass'], 'fixture-secret')
        with self.assertRaises(FileExistsError): n.configure(path, io.StringIO(json.dumps(self.config())))
        n.configure(path, io.StringIO(json.dumps(self.config('both'))), replace=True)
        self.assertTrue(any(p.name.startswith('connection.json.bak-') for p in path.parent.iterdir()))
        if os.name != 'nt':
            self.assertEqual(path.stat().st_mode & 0o777, 0o600); path.chmod(0o644)
            with self.assertRaises(ValueError): n.read_config(path)
        for host in ['-oProxyCommand=id', 'user@host', 'host;id', 'ssh://host', 'host\nwhoami']:
            self.assertFalse(n.host_valid(host))
        self.assertTrue(n.host_valid('2001:db8::1'))

    def test_configure_refuses_git_and_skill_dirs_and_never_prints_secrets(self):
        repo = self.root / 'project'; (repo / '.git').mkdir(parents=True)
        with self.assertRaises(ValueError): n.configure(repo / 'connection.json', io.StringIO(json.dumps(self.config())))
        with self.assertRaises(ValueError): n.configure(SCRIPTS / 'x.json', io.StringIO(json.dumps(self.config())))
        r = subprocess.run([sys.executable, str(SCRIPTS / 'vps' / 'network.py'), 'configure', '--config', str(self.root / 'cli' / 'connection.json')],
                           input=json.dumps(self.config()), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertNotIn('fixture-secret', r.stdout + r.stderr)

    @unittest.skipUnless(HAVE_SSH, 'OpenSSH client not installed')
    def test_generic_key_and_bundle_pairing(self):
        pem = self.root / 'id_rsa.pem'
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(pem)], check=True)
        pub = self.root / 'id_rsa.pub'; (self.root / 'id_rsa.pem.pub').rename(pub)
        algorithm, blob = pub.read_text().split()[:2]
        ppk = self.root / 'id_rsa.ppk'; ppk.write_text(f'PuTTY-User-Key-File-3: {algorithm}\nPublic-Lines: 1\n{blob}\nPrivate-Lines: 1\nfixture\n')
        pem.chmod(0o644)
        for conf in [{'key': str(pem)}, {'key': str(pem), 'pub': str(pub)}, {'key': str(pem), 'pub': str(pub), 'ppk': str(ppk)}]:
            with n.Key(conf) as key:
                self.assertEqual(key.stat().st_mode & 0o777, 0o600) if os.name != 'nt' else None
                copy = key
            self.assertFalse(copy.exists())
        self.assertEqual(pem.stat().st_mode & 0o777, 0o644)  # original untouched
        other = self.root / 'other'; subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(other)], check=True)
        with self.assertRaises(ValueError): n.Key({'key': str(pem), 'pub': str(other) + '.pub'})
        enc = self.root / 'enc'; subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', 'pw-fixture', '-f', str(enc)], check=True)
        with self.assertRaisesRegex(ValueError, 'passphrase'): n.Key({'key': str(enc)})
        linked = self.root / 'linked.pem'; linked.symlink_to(pem)
        with self.assertRaisesRegex(ValueError, 'linked'): n.Key({'key': str(linked)})

    @unittest.skipUnless(HAVE_SSH, 'OpenSSH client not installed')
    def test_credentials_travel_only_in_quoted_stdin(self):
        conf = n.validate_config(self.config('both')); marker = self.root / 'injected'
        conf['home_pass'] = "p'$(touch " + str(marker) + ')'
        out = n.execute(['/bin/bash', '-s'], n.exports(conf) + 'printf %s "$HOME_PASS"\n')
        self.assertEqual(out, conf['home_pass']); self.assertFalse(marker.exists())
        args = n.ssh_args(conf, Path('/tmp/key'), self.root / 'connection.json')
        self.assertNotIn(conf['home_pass'], ' '.join(args))
        for opt in ('StrictHostKeyChecking=yes', 'IdentityAgent=none', 'PasswordAuthentication=no', 'BatchMode=yes'): self.assertIn(opt, args)
        self.assertIn(json.dumps(conf['home_user'] + ':' + conf['home_pass']), n.curl_config(conf))
        self.assertEqual(n.remote_shell({**conf, 'ssh_user': 'ubuntu'}), 'sudo -n bash -s')

    def test_failed_or_timed_out_process_never_returns_success(self):
        with self.assertRaises(RuntimeError): n.execute([sys.executable, '-c', 'raise SystemExit(1)'])
        with self.assertRaises(RuntimeError): n.execute([sys.executable, '-c', 'import time;time.sleep(5)'], timeout=.05)
        self.assertEqual(len(n.execute([sys.executable, '-c', 'print("x"*100000,end="")'])), 65536)
        # failure output: only marker lines surface, never arbitrary text (could hold credentials)
        try:
            n.execute([sys.executable, '-c', 'print("GG_EXISTING=3x-ui");print("pass=fixture-secret");raise SystemExit(1)'])
        except RuntimeError as e:
            self.assertIn('GG_EXISTING=3x-ui', str(e)); self.assertNotIn('fixture-secret', str(e))

    def test_check_markers_existing_stack_and_sni_pick(self):
        out = '\n'.join(['GG_OS=ubuntu:24.04', 'GG_AUTHKEYS=yes', 'GG_OURS=no', 'GG_EXISTING=3x-ui,xray-running', 'GG_BUSY=443/tcp',
                         'GG_SNI=www.microsoft.com 2 0.010', 'GG_SNI=www.nvidia.com 2 0.120', 'GG_SNI=www.intel.com 2 0.080',
                         'GG_SNI=www.amd.com 1.1 0.020', 'GG_SNI=www.dell.com 0 0', 'GG_CHECK_DONE=1'])
        info = n.parse_markers(out)
        self.assertEqual(info['EXISTING'], '3x-ui,xray-running'); self.assertEqual(info['BUSY'], ['443/tcp'])
        self.assertEqual(n.pick_sni(info['SNI']), 'www.intel.com')   # over-used and non-h2 skipped
        self.assertIsNone(n.pick_sni([('www.apple.com', '2', 0.01)]))
        self.assertNotIn('www.microsoft.com', n.SNI_CANDIDATES)
        self.assertIn('pgrep -x xray', n.PREFLIGHT); self.assertIn('x-ui', n.PREFLIGHT)

    def test_deploy_refuses_existing_stack_without_force(self):
        calls = []
        orig_check, orig_exec = n.check, n.execute
        n.check = lambda *a, **k: {'EXISTING': '3x-ui', 'BUSY': [], 'OURS': 'no', 'SNI_PICK': 'www.intel.com', 'SNI': []}
        n.execute = lambda *a, **k: calls.append(a) or 'GG_DEPLOY_OK=1'
        try:
            with self.assertRaisesRegex(RuntimeError, 'Existing proxy stack'):
                n.deploy(n.validate_config(self.config()), Path('/tmp/k'), self.root / 'c.json')
            self.assertEqual(calls, [])
        finally:
            n.check, n.execute = orig_check, orig_exec
        r = subprocess.run([sys.executable, str(SCRIPTS / 'vps' / 'network.py'), 'configure', '--config', str(self.root / 'd' / 'connection.json')],
                           input=json.dumps(self.config()), text=True, capture_output=True)
        r = subprocess.run([sys.executable, str(SCRIPTS / 'vps' / 'network.py'), 'deploy', '--config', str(self.root / 'd' / 'connection.json')],
                           text=True, capture_output=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn('--confirm', r.stdout + r.stderr)

    def run_block(self, marker, role, out, extra=None):
        env = {**os.environ, 'ROLE': role, 'XRAY_UUID': '00000000-0000-4000-8000-000000000001', 'XRAY_PRIVATE_KEY': 'A' * 43,
               'SHORT_ID_RES': '0123456789abcdef', 'SHORT_ID_DIRECT': 'fedcba9876543210', 'REALITY_PORT': '443', 'DIRECT_PORT': '8443',
               'REALITY_SNI': 'www.intel.com', 'HOME_HOST': '203.0.113.1', 'HOME_PORT': '5328', 'HOME_USER': 'u', 'HOME_PASS': 'p"\'x',
               'HY2_PORT': '443', 'HY2_PASSWORD': 'hy2-fixture', 'HY2_SNI': 'www.intel.com', **(extra or {})}
        subprocess.run([sys.executable, '-', str(out)], input=block(marker), text=True, env=env, check=True)

    def test_xray_config_per_role(self):
        for role in n.ROLES:
            out = self.root / f'x-{role}.json'; self.run_block('xray-config', role, out); c = json.loads(out.read_text())
            tags = {i['tag'] for i in c['inbounds']}; obs = {o['tag'] for o in c['outbounds']}
            rules = c['routing']['rules']
            if role != 'chatgpt':
                self.assertIn('in-res', tags); self.assertIn('home', obs)
                self.assertIn({'type': 'field', 'inboundTag': ['in-res'], 'network': 'udp', 'outboundTag': 'block'}, rules)
                self.assertIn({'type': 'field', 'inboundTag': ['in-res'], 'network': 'tcp', 'outboundTag': 'home'}, rules)
            if role != 'residential_relay':
                self.assertIn('in-direct', tags); self.assertIn('direct', obs)
            if role == 'chatgpt': self.assertNotIn('home', obs)
            self.assertFalse(any('stripe' in json.dumps(r) for r in rules))
            xray = os.environ.get('XRAY_BIN') or shutil.which('xray')
            if xray:
                r = subprocess.run([xray, 'run', '-test', '-config', str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_hy2_config_relay_blocks_udp_and_uses_home(self):
        import yaml
        for role, relay in (('residential_relay', True), ('chatgpt', False)):
            out = self.root / f'h-{role}.yaml'; self.run_block('hy2-config', role, out); c = yaml.safe_load(out.read_text())
            self.assertEqual(c['auth']['password'], 'hy2-fixture')
            if relay:
                self.assertEqual(c['outbounds'][0]['socks5']['password'], 'p"\'x')
                self.assertIn('reject(all, udp/*)', c['acl']['inline']); self.assertEqual(c['acl']['inline'][-1], 'home(all)')
            else:
                self.assertEqual(c['outbounds'][0]['type'], 'direct')


if __name__ == '__main__':
    unittest.main()
