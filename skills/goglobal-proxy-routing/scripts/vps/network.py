#!/usr/bin/env python3
# Derived from liseami/CCBaga skills/ccbaga-network/scripts/network.py (MIT, commit 30a171f; see THIRD_PARTY/).
# Modified for goglobal-proxy-routing: private config under ~/.config/goglobal-proxy/vps/<name>/, any OpenSSH key
# (PEM/PPK/PUB bundle check kept), keygen + one-time hidden-password copy-id, roles residential_relay/chatgpt/both,
# Debian 12/13 + Ubuntu 22.04/24.04 (root or passwordless sudo), read-only check detects existing 3x-ui/xray and probes
# Reality SNIs, deploy refuses existing stacks unless --force-existing, node params read back over SSH (no HTTP
# subscription), no purchase links (they live only in references/recommendations.yaml).
"""Staged VPS + residential-exit operations. These commands are for the AGENT, not tasks for the user.

  network.py keygen    --name vps1          # new ed25519 key in ~/.config/goglobal-proxy/keys/ (prints the PUBLIC key only)
  network.py configure --name vps1 [--replace] < connection.json   # JSON on stdin; validated; never printed
  network.py copy-id   --name vps1          # USER runs this in their own terminal once: VPS password typed into ssh's hidden prompt
  network.py identity  --name vps1          # first SSH contact (TOFU) → host-key fingerprint to compare with the provider console
  network.py check     --name vps1          # read-only: OS, root/sudo, existing panels, ports, SNI candidates, residential exit from VPS
  network.py deploy    --name vps1 --confirm [--force-existing]   # ONLY after the user approved the listed server changes
  network.py params    --name vps1          # read node parameters over SSH (prints key names only; vps_wizard writes values.env)
  network.py tun-check --name vps1          # system exit ignoring proxy env == expected residential IP (CLI path only)
  network.py keys --pem a.pem --ppk a.ppk --pub a.pub   # optional: verify a provider's 3-file key bundle
connection.json fields: vps, key, role (residential_relay|chatgpt|both); optional ssh_user (root), ssh_port (22), pub, ppk,
home_host, home_port, home_user, home_pass, expected_ip (required for residential roles), reality_port (443),
direct_port (8443 for both), reality_sni ("auto"), hy2 (false), hy2_port (443).
"""
import argparse, base64, ipaddress, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
SKILL = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
import private  # noqa: E402
if os.name == 'nt':
    sys.path.insert(0, str(HERE))
    import windows as win  # noqa: E402

ROLES = ('residential_relay', 'chatgpt', 'both')
SUPPORTED_OS = ('debian:12', 'debian:13', 'ubuntu:22.04', 'ubuntu:24.04')
OVERUSED_SNI = {'www.microsoft.com', 'www.apple.com', 'apple.com', 'addons.mozilla.org', 'www.lovelive-anime.jp', 'dl.google.com',
                'www.google.com', 'www.cloudflare.com', 'www.yahoo.com', 'itunes.apple.com', 'swdist.apple.com', 'gateway.icloud.com',
                'www.icloud.com', 'www.bing.com', 'www.amazon.com', 'aws.amazon.com', 'www.speedtest.net'}
SNI_CANDIDATES = ['www.nvidia.com', 'www.amd.com', 'www.intel.com', 'www.samsung.com', 'www.dell.com', 'www.hp.com', 'www.lenovo.com',
                  'www.asus.com', 'www.logitech.com', 'www.cisco.com', 'www.oracle.com', 'www.ibm.com', 'www.tesla.com', 'www.sony.com',
                  's0.awsstatic.com', 'd1.awsstatic.com']
FIELDS = {'vps', 'key', 'role', 'ssh_user', 'ssh_port', 'pub', 'ppk', 'home_host', 'home_port', 'home_user', 'home_pass', 'expected_ip',
          'reality_port', 'direct_port', 'reality_sni', 'hy2', 'hy2_port'}
RES_FIELDS = ('home_host', 'home_port', 'home_user', 'home_pass', 'expected_ip')
STATE_KEYS = ('ROLE', 'SERVER_ADDR', 'VPS_IPV4', 'REALITY_PORT', 'DIRECT_PORT', 'REALITY_SNI', 'XRAY_UUID', 'XRAY_PUBLIC_KEY',
              'SHORT_ID_RES', 'SHORT_ID_DIRECT', 'HY2', 'HY2_PORT', 'HY2_PASSWORD', 'HY2_SNI', 'HY2_FINGERPRINT', 'EXPECTED_EXIT_IP')


def default_config(name):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,31}', name or ''):
        raise ValueError('VPS name: lowercase letters, digits, - or _ (max 32)')
    return private.config_dir() / 'vps' / name / 'connection.json'


def program(name):
    if os.name == 'nt':
        base = Path(os.environ.get('SystemRoot', r'C:\Windows'))
        path = base/'System32/OpenSSH'/f'{name}.exe' if name in ['ssh', 'ssh-keygen'] else base/'System32'/f'{name}.exe'
        if path.is_file(): return str(path)
        if name in ['ssh', 'ssh-keygen']: raise ValueError('Enable the Windows OpenSSH Client optional feature first (admin prompt); the agent can guide it')
    found = shutil.which(name)
    if not found: raise ValueError(f'Install local {name} first')
    return found


def host_valid(value):
    if not isinstance(value, str) or not value or len(value) > 253:
        return False
    try:
        ipaddress.ip_address(value); return True
    except ValueError:
        return all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', p) for p in value.split('.'))


def private_write(path, content, overwrite=False):
    path = Path(path).expanduser().absolute()
    if path.exists() and not overwrite:
        raise FileExistsError(f'{path} exists (use --replace to keep a backup and overwrite)')
    return private.private_write(path, content, backup=True)


def read_config(path):
    path = Path(path).expanduser()
    if any(p.is_symlink() or (os.name == 'nt' and p.is_junction()) for p in [path, path.parent]):
        raise ValueError('Config must be a regular private file outside linked directories')
    if os.name == 'nt': win.assert_private(path)
    with path.open(encoding='utf-8') as stream:
        st = os.fstat(stream.fileno())
        if st.st_size > 65536 or (os.name != 'nt' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
            raise ValueError('Config must be owned by you, mode 0600, and under 64 KiB')
        conf = json.load(stream)
    return validate_config(conf)


def _port(conf, key, default):
    v = conf.get(key, default)
    if type(v) is not int or not 1 <= v <= 65535:
        raise ValueError(f'Invalid {key}')
    conf[key] = v


def validate_config(conf):
    if not isinstance(conf, dict) or not {'vps', 'key', 'role'} <= set(conf) or set(conf) - FIELDS:
        raise ValueError('Provide vps, key and role (unknown fields: %s)' % ', '.join(sorted(set(conf) - FIELDS)) if isinstance(conf, dict) else 'Provide a JSON object')
    if conf['role'] not in ROLES:
        raise ValueError('role must be residential_relay, chatgpt or both')
    for key in ['key', 'pub', 'ppk']:
        if key in conf and (not isinstance(conf[key], str) or not conf[key] or any(ord(c) < 32 for c in conf[key])):
            raise ValueError('Key fields must be local file paths')
    if not host_valid(conf['vps']):
        raise ValueError('Use a VPS IP or hostname without URL or command syntax')
    conf.setdefault('ssh_user', 'root')
    if not isinstance(conf['ssh_user'], str) or not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', conf['ssh_user']):
        raise ValueError('Invalid ssh_user')
    _port(conf, 'ssh_port', 22); _port(conf, 'reality_port', 443); _port(conf, 'hy2_port', 443)
    _port(conf, 'direct_port', 8443 if conf['role'] == 'both' else conf['reality_port'])
    if conf['role'] == 'both' and conf['direct_port'] == conf['reality_port']:
        raise ValueError('reality_port and direct_port must differ for role both')
    conf['hy2'] = bool(conf.get('hy2', False))
    sni = conf.setdefault('reality_sni', 'auto')
    if sni != 'auto' and (not host_valid(sni) or sni in OVERUSED_SNI):
        raise ValueError('reality_sni must be "auto" or a hostname that is not an over-used default (%s…)' % ', '.join(sorted(OVERUSED_SNI)[:3]))
    has_res = any(k in conf for k in RES_FIELDS)
    if conf['role'] != 'chatgpt' or has_res:
        missing = [k for k in RES_FIELDS if k not in conf]
        if missing:
            raise ValueError('Residential exit details missing: ' + ', '.join(missing))
        if not host_valid(conf['home_host']):
            raise ValueError('Invalid residential proxy host')
        if type(conf['home_port']) is not int or not 1 <= conf['home_port'] <= 65535:
            raise ValueError('Invalid SOCKS5 port')
        for key in ['home_user', 'home_pass']:
            v = conf[key]
            if not isinstance(v, str) or not v or len(v) > 4096 or any(ord(c) < 32 for c in v):
                raise ValueError('Invalid proxy credentials; keep them in the local config')
        if not isinstance(conf['expected_ip'], str):
            raise ValueError('Invalid expected exit IP; provide it as a quoted IPv4/IPv6 address string')
        conf['expected_ip'] = str(ipaddress.ip_address(conf['expected_ip']))
    return conf


def key_data(pem, ppk, public):
    """CCBaga 3-file bundle check: PEM private key + PuTTY PPK + OpenSSH PUB must be one key pair."""
    values = []
    for name, suffix in [(pem, '.pem'), (ppk, '.ppk'), (public, '.pub')]:
        if not isinstance(name, str) or not name:
            raise ValueError('Provide PEM, PPK and PUB file paths')
        path = Path(name).expanduser()
        if path.is_symlink() or (os.name == 'nt' and path.is_junction()):
            raise ValueError('Refusing linked key file')
        if path.suffix != suffix or not path.is_file() or not 0 < path.stat().st_size <= 65536:
            raise ValueError('Provide one nonempty PEM/PPK/PUB file, each under 64 KiB')
        values.append(path.read_text(encoding='utf-8'))
    private_text, putty, pub = values
    return private_text, _ppk_public(putty, pub.split()[:2])


def _ppk_public(putty, expected):
    lines = putty.splitlines()
    if len(expected) != 2 or not lines or not re.fullmatch(r'PuTTY-User-Key-File-[23]: .+', lines[0]):
        raise ValueError('Invalid key bundle')
    i = next((n for n, line in enumerate(lines) if line.startswith('Public-Lines: ')), None)
    if i is None:
        raise ValueError('PPK public section missing')
    count = int(lines[i].split(': ', 1)[1])
    if not 0 < count <= 1000:
        raise ValueError('Invalid PPK public section')
    parts = [lines[0].split(': ', 1)[1], ''.join(lines[i + 1:i + 1 + count])]
    base64.b64decode(parts[1], validate=True)
    if parts != expected:
        raise ValueError('PPK and PUB do not match')
    return expected


def _read_small(name):
    path = Path(name).expanduser()
    if path.is_symlink() or (os.name == 'nt' and path.is_junction()):
        raise ValueError('Refusing linked key file')
    if not path.is_file() or not 0 < path.stat().st_size <= 65536:
        raise ValueError(f'Key file missing or too large: {path.name}')
    return path.read_text(encoding='utf-8')


class Key:
    """Temporary 0600 copy of the private key (originals untouched); verifies it is unencrypted and matches pub/ppk."""
    def __init__(self, conf):
        private_text = _read_small(conf['key'])
        self.temp = tempfile.TemporaryDirectory(prefix='ggpr-key-')
        if os.name == 'nt': win.protect(self.temp.name)
        self.path = Path(self.temp.name).resolve() / 'identity'
        private.private_write(self.path, private_text, backup=False) if os.name == 'nt' else self._posix_write(private_text)
        result = subprocess.run([program('ssh-keygen'), '-y', '-P', '', '-f', str(self.path)], capture_output=True, text=True)
        derived = result.stdout.split()[:2]
        if result.returncode or len(derived) != 2:
            self.temp.cleanup()
            raise ValueError('Private key is passphrase-protected or invalid (create a dedicated key with: network.py keygen)')
        try:
            if conf.get('pub') and _read_small(conf['pub']).split()[:2] != derived:
                raise ValueError('Private key does not match the .pub file')
            if conf.get('ppk') and _ppk_public(_read_small(conf['ppk']), derived) != derived:
                raise ValueError('Private key does not match the .ppk file')
        except BaseException:
            self.temp.cleanup(); raise
        self.public = derived

    def _posix_write(self, text):
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text if text.endswith('\n') else text + '\n')

    def __enter__(self):
        return self.path

    def __exit__(self, *args):
        self.temp.cleanup()


def known_hosts(config_path):
    hosts = Path(config_path).expanduser().absolute().parent / 'known_hosts'
    if hosts.is_symlink():
        raise ValueError('Refusing linked known_hosts')
    return hosts


def ssh_base(conf, config_path, accept_new=False):
    return [program('ssh'), '-F', os.devnull, '-T', '-p', str(conf.get('ssh_port', 22)), '-l', conf.get('ssh_user', 'root'),
            '-o', 'StrictHostKeyChecking=' + ('accept-new' if accept_new else 'yes'),
            '-o', 'UserKnownHostsFile="' + known_hosts(config_path).as_posix() + '"', '-o', 'ConnectTimeout=15',
            '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3']


def ssh_args(conf, key, config_path, accept_new=False):
    return ssh_base(conf, config_path, accept_new) + [
        '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'IdentityAgent=none',
        '-o', 'PreferredAuthentications=publickey', '-o', 'PasswordAuthentication=no', '-o', 'KbdInteractiveAuthentication=no',
        '-i', str(key), conf['vps']]


def remote_shell(conf):
    return 'bash -s' if conf.get('ssh_user', 'root') == 'root' else 'sudo -n bash -s'


def execute(command, payload='', timeout=30):
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             start_new_session=os.name != 'nt')
    job = win.Job(child) if os.name == 'nt' else None
    tail = bytearray()

    def read():
        while chunk := child.stdout.read(4096):
            tail.extend(chunk); del tail[:-65536]

    def write():
        try:
            child.stdin.write(payload.encode()); child.stdin.close()
        except (BrokenPipeError, OSError):
            pass
    reader = threading.Thread(target=read, daemon=True); writer = threading.Thread(target=write, daemon=True)
    reader.start(); writer.start()
    try:
        code = child.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        if job: job.stop()
        else: os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            if job: job.stop()
            else: os.killpg(child.pid, signal.SIGKILL)
            child.wait()
        raise RuntimeError('Task timed out; remote changes may be partial. Do not blindly rerun.')
    finally:
        if job: job.close()
        reader.join(timeout=2); writer.join(timeout=2); child.stdout.close()
    out = tail.decode(errors='replace')
    if code:
        # only our own GG_/PASS/FAIL marker lines are surfaced; raw output may contain credentials
        safe = [l for l in out.splitlines() if re.match(r'^(GG_[A-Z_]+=\S*|\s+(PASS|FAIL) [^:]*$|\[x\] .{0,200})$', l)]
        raise RuntimeError('SSH/task failed (exit %d); raw output suppressed to protect credentials.%s' % (code, ('\n' + '\n'.join(safe[-12:])) if safe else ''))
    return out


def exports(conf, force_existing=False, sni=None):
    pairs = {'ROLE': conf['role'], 'SERVER_ADDR': conf['vps'], 'SSH_PORT': str(conf.get('ssh_port', 22)),
             'SSH_USER': conf.get('ssh_user', 'root'),
             'REALITY_PORT': str(conf['reality_port']), 'DIRECT_PORT': str(conf['direct_port']),
             'REALITY_SNI': sni or conf.get('reality_sni', 'auto'), 'HY2': '1' if conf.get('hy2') else '0', 'HY2_PORT': str(conf['hy2_port']),
             'FORCE_EXISTING': '1' if force_existing else '0'}
    if 'home_host' in conf:
        pairs.update({'HOME_HOST': conf['home_host'], 'HOME_PORT': str(conf['home_port']), 'HOME_USER': conf['home_user'],
                      'HOME_PASS': conf['home_pass'], 'EXPECTED_EXIT_IP': conf['expected_ip']})
    return 'set -euo pipefail\n' + ''.join(f'export {k}={shlex.quote(v)}\n' for k, v in pairs.items())


def curl_config(conf):
    host = conf['home_host']
    if ':' in host: host = '[' + host + ']'
    return '\n'.join(f'{k} = {json.dumps(v, ensure_ascii=False)}' for k, v in [
        ('url', 'https://api.ipify.org'), ('proxy', f'socks5h://{host}:{conf["home_port"]}'),
        ('proxy-user', conf['home_user'] + ':' + conf['home_pass'])]) + '\n'


PREFLIGHT = r'''test "$(id -u)" = 0 || { echo GG_ROOT=no; exit 2; }
. /etc/os-release
echo "GG_OS=${ID}:${VERSION_ID}"
H=$(getent passwd "$SSH_USER" | cut -d: -f6); test -s "$H/.ssh/authorized_keys" && echo GG_AUTHKEYS=yes || echo GG_AUTHKEYS=no
for t in curl python3 openssl; do command -v $t >/dev/null || echo "GG_MISSING=$t"; done
EX=""
if [ ! -f /etc/goglobal-vps.env ]; then
  systemctl list-unit-files 2>/dev/null | grep -qE '^(x-ui|3x-ui)\.service' && EX="$EX,3x-ui"
  { [ -d /usr/local/x-ui ] || [ -d /etc/x-ui ]; } && EX="$EX,3x-ui-files"
  [ -f /usr/local/etc/xray/config.json ] && EX="$EX,xray-config"
  pgrep -x xray >/dev/null 2>&1 && EX="$EX,xray-running"
  pgrep -x sing-box >/dev/null 2>&1 && EX="$EX,sing-box"
  pgrep -x hysteria >/dev/null 2>&1 && EX="$EX,hysteria"
  echo GG_OURS=no
else echo GG_OURS=yes; fi
echo "GG_EXISTING=${EX#,}"
for p in $TCP_PORTS; do ss -ltnH "sport = :$p" 2>/dev/null | grep -q . && echo "GG_BUSY=$p/tcp"; done
for p in $UDP_PORTS; do ss -lunH "sport = :$p" 2>/dev/null | grep -q . && echo "GG_BUSY=$p/udp"; done
echo "GG_VPS_IPV4=$(curl -4 -fsS --max-time 10 https://api.ipify.org 2>/dev/null || echo unknown)"
if command -v curl >/dev/null; then
  for c in $SNI_CANDIDATES; do
    r=$(curl -so /dev/null --tlsv1.3 --http2 --max-time 5 -w '%{http_version} %{time_appconnect}' "https://$c/" 2>/dev/null || true)
    echo "GG_SNI=$c ${r:-0 0}"
  done
fi
if [ -n "${HOME_HOST:-}" ]; then
  R=$(python3 - <<'REMOTE' | curl --silent --show-error --fail --max-time 20 --noproxy '' --config - 2>/dev/null || echo fail
import json, os
host = os.environ['HOME_HOST']
host = '[' + host + ']' if ':' in host else host
for key, value in [('url', 'https://api.ipify.org'), ('proxy', 'socks5h://' + host + ':' + os.environ['HOME_PORT']),
                   ('proxy-user', os.environ['HOME_USER'] + ':' + os.environ['HOME_PASS'])]:
    print(key + ' = ' + json.dumps(value, ensure_ascii=False))
REMOTE
)
  echo "GG_RES_EXIT=$R"
fi
echo GG_CHECK_DONE=1
'''


def parse_markers(out):
    info = {'SNI': [], 'BUSY': [], 'MISSING': []}
    for line in out.splitlines():
        m = re.match(r'^GG_([A-Z_]+)=(.*)$', line.strip())
        if not m: continue
        k, v = m.groups()
        if k == 'SNI':
            p = v.split()
            if len(p) == 3:
                try: info['SNI'].append((p[0], p[1], float(p[2])))
                except ValueError: pass
        elif k in ('BUSY', 'MISSING'): info[k].append(v)
        else: info[k] = v
    return info


def pick_sni(cands):
    ok = [(t, h) for h, v, t in cands if v == '2' and t > 0 and h not in OVERUSED_SNI]
    return min(ok)[1] if ok else None


def check(conf, key, config_path, quiet=False):
    for name in ['ssh', 'ssh-keygen', 'curl']: program(name)
    say = (lambda *a: None) if quiet else print
    if 'home_host' in conf:
        local = subprocess.run([program('curl'), '--silent', '--show-error', '--fail', '--max-time', '15', '--noproxy', '', '--config', '-'],
                               input=curl_config(conf), text=True, encoding='utf-8', capture_output=True)
        say('LOCAL_SOCKS=' + ('verified' if local.returncode == 0 and local.stdout.strip() == conf['expected_ip'] else
                              'unverified (direct SOCKS5 from China is usually blocked; checking from the VPS)'))
    tcp = [str(conf['reality_port'])] if conf['role'] != 'chatgpt' else []
    if conf['role'] != 'residential_relay': tcp.append(str(conf['direct_port']))
    env = exports(conf) + f"export SSH_USER={shlex.quote(conf.get('ssh_user', 'root'))} TCP_PORTS={shlex.quote(' '.join(tcp))} " \
        f"UDP_PORTS={shlex.quote(str(conf['hy2_port']) if conf.get('hy2') else '')} SNI_CANDIDATES={shlex.quote(' '.join(SNI_CANDIDATES))}\n"
    out = execute(ssh_args(conf, key, config_path) + [remote_shell(conf)], env + PREFLIGHT, timeout=150)
    info = parse_markers(out)
    if info.get('CHECK_DONE') != '1': raise RuntimeError('read-only check did not complete')
    if info.get('OS') not in SUPPORTED_OS: raise RuntimeError(f"Unsupported OS {info.get('OS')}: use Debian 12/13 or Ubuntu 22.04/24.04")
    if info.get('AUTHKEYS') != 'yes': raise RuntimeError('No authorized_keys for the SSH user: key-only hardening would lock you out')
    info['SNI_PICK'] = pick_sni(info['SNI']) if conf.get('reality_sni', 'auto') == 'auto' else conf['reality_sni']
    say(f"SSH={conf.get('ssh_user','root')}@{conf['vps']} verified; OS={info['OS']}; VPS_IPV4={info.get('VPS_IPV4')}")
    say('EXISTING_PROXY_STACK=' + (info.get('EXISTING') or 'none') + ('  (deploy will refuse unless --force-existing)' if info.get('EXISTING') else ''))
    if info.get('OURS') == 'yes': say('PREVIOUS_GOGLOBAL_DEPLOY=yes (re-run keeps the same node identity)')
    if info['BUSY'] and info.get('OURS') != 'yes': say('PORTS_BUSY=' + ','.join(info['BUSY']) + '  (pick other ports or use a fresh VPS)')
    if info['MISSING']: say('MISSING_ON_VPS=' + ','.join(info['MISSING']) + '  (deploy installs them; ask before installing during check)')
    say(f"REALITY_SNI={info['SNI_PICK'] or 'none usable'}")
    if 'home_host' in conf:
        if info.get('RES_EXIT') != conf['expected_ip']:
            raise RuntimeError('Residential SOCKS5 exit seen from the VPS does not match the expected IP; stop before deployment')
        say('VPS_TO_RESIDENTIAL_EXIT=verified')
    return info


def deploy(conf, key, config_path, force_existing=False):
    info = check(conf, key, config_path)
    if info.get('EXISTING') and not force_existing:
        raise RuntimeError(f"Existing proxy stack ({info['EXISTING']}) on this VPS. Refusing to deploy. Use a fresh VPS, or pass "
                           "--force-existing only after the user explicitly approves overwriting it.")
    if info['BUSY'] and info.get('OURS') != 'yes' and not force_existing:
        raise RuntimeError('Ports busy: ' + ','.join(info['BUSY']))
    if not info.get('SNI_PICK'):
        raise RuntimeError('No usable Reality SNI from this VPS; set reality_sni in the config')
    wrapper = "umask 077; task=$(mktemp); trap 'rm -f \"$task\"' EXIT; cat > \"$task\"; bash \"$task\""
    shell = 'bash -c ' + shlex.quote(wrapper) if conf.get('ssh_user', 'root') == 'root' else 'sudo -n bash -c ' + shlex.quote(wrapper)
    out = execute(ssh_args(conf, key, config_path) + [shell],
                  exports(conf, force_existing, info['SNI_PICK']) + (HERE / 'setup-vps.sh').read_text(encoding='utf-8'), timeout=1800)
    if 'GG_DEPLOY_OK=1' not in out:
        raise RuntimeError('Deployment self-checks did not pass; nothing imported')
    print('Deployment self-checks passed (role %s, SNI %s).' % (conf['role'], info['SNI_PICK']))
    return params(conf, key, config_path)


PARAMS_TASK = r'''set -e
systemctl is-active --quiet xray
python3 - <<'REMOTE'
import json, re
from pathlib import Path
keys = %s
state = dict(l.split('=', 1) for l in Path('/etc/goglobal-vps.env').read_text().splitlines() if '=' in l)
if state.get('HY2') == '1':
    import subprocess; subprocess.run(['systemctl', 'is-active', '--quiet', 'hysteria-server'], check=True)
import subprocess
v = subprocess.run(['xray', 'version'], capture_output=True, text=True).stdout
m = re.search(r'Xray (\d+\.\d+\.\d+)', v)
out = {k: state.get(k, '') for k in keys}; out['XRAY_VERSION'] = m.group(1) if m else ''
print('GG_PARAMS=' + json.dumps(out))
REMOTE
'''


def params(conf, key, config_path):
    """Fresh SSH session: services active, then node parameters (never the Reality private key)."""
    out = execute(ssh_args(conf, key, config_path) + [remote_shell(conf)], PARAMS_TASK % json.dumps(list(STATE_KEYS)), timeout=40)
    m = re.findall(r'^GG_PARAMS=(\{.*\})$', out, re.M)
    if not m: raise RuntimeError('Could not read node parameters from the VPS')
    p = json.loads(m[-1])
    if p.get('ROLE') not in ROLES or not p.get('XRAY_UUID') or not p.get('XRAY_PUBLIC_KEY'):
        raise RuntimeError('Node parameters incomplete')
    return p


def tun_check(conf):
    if 'expected_ip' not in conf: raise ValueError('tun-check needs expected_ip (residential exit)')
    out = execute([program('curl'), '--silent', '--fail', '--max-time', '20', '--proxy', '', '--noproxy', '*', 'https://api.ipify.org'])
    if out.strip() != conf['expected_ip']:
        raise RuntimeError('System/TUN exit differs from the expected residential IP (is TUN on and System Proxy off?)')
    print('TUN_EXIT=verified (CLI path, proxy env ignored; still verify browser/DNS/WebRTC in S8)')


def keygen(name):
    private.ensure_layout()
    path = private.config_dir() / 'keys' / f'{name}_ed25519'
    if path.exists(): raise FileExistsError(f'{path} exists; reuse it or pick another --name')
    subprocess.run([program('ssh-keygen'), '-q', '-t', 'ed25519', '-N', '', '-C', f'goglobal-{name}', '-f', str(path)], check=True)
    if os.name == 'nt':
        win.protect(path)
    else:
        os.chmod(path, 0o600)
    pub = path.with_suffix('.pub') if path.suffix else Path(str(path) + '.pub')
    print(f'PRIVATE_KEY={path} (owner-only; never share)')
    print(f'PUBLIC_KEY_FILE={pub}')
    print('PUBLIC_KEY (safe to paste into the provider panel "SSH key" field):')
    print(pub.read_text().strip())
    return path


def copy_id(conf, config_path):
    """Install the public key with the VPS password typed by the USER into ssh's own hidden prompt (never seen by us)."""
    if not sys.stdin.isatty():
        raise RuntimeError('copy-id needs your own terminal (the password prompt is hidden and must be typed by you). '
                           f'Run: {shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} copy-id --config {shlex.quote(str(config_path))}')
    pubfile = conf.get('pub') or (conf['key'] + '.pub')
    pub = _read_small(pubfile).strip().splitlines()[0]
    if not re.fullmatch(r'(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp\d+) [A-Za-z0-9+/=]+( .*)?', pub): raise ValueError('Invalid public key file')
    known_hosts(config_path).parent.mkdir(parents=True, exist_ok=True)
    remote = 'umask 077; mkdir -p ~/.ssh; read -r K; touch ~/.ssh/authorized_keys; grep -qxF "$K" ~/.ssh/authorized_keys || printf "%s\\n" "$K" >> ~/.ssh/authorized_keys; echo GG_COPY_ID_OK'
    cmd = ssh_base(conf, config_path, accept_new=True) + ['-o', 'PubkeyAuthentication=no', '-o', 'PreferredAuthentications=password,keyboard-interactive',
                                                          '-o', 'NumberOfPasswordPrompts=3', conf['vps'], remote]
    print('Type the VPS password when ssh asks (input is hidden; it never reaches the agent or any file).')
    r = subprocess.run(cmd, input=pub + '\n', text=True, stdout=subprocess.PIPE)
    if r.returncode or 'GG_COPY_ID_OK' not in r.stdout: raise RuntimeError('copy-id failed (wrong password, or password login disabled by the provider)')
    print('Public key installed. Now tell the agent "done"; it continues with identity/check using the key only.')


def configure(path, stream, replace=False):
    payload = stream.read(65537)
    if len(payload) > 65536: raise ValueError('Connection details exceed 64 KiB')
    conf = validate_config(json.loads(payload))
    target = Path(path).expanduser().absolute()
    private.assert_outside_repo(target)
    private_write(target, json.dumps(conf, indent=2) + '\n', overwrite=replace)
    print('Private connection details saved (%s); no credentials printed' % target)


def identity(conf, key, config_path):
    out = execute(ssh_args(conf, key, config_path, accept_new=True) + [remote_shell(conf)],
                  'set -e; test "$(id -u)" = 0; . /etc/os-release; printf "ROOT=verified; OS=%s:%s\\n" "$ID" "$VERSION_ID"')
    print(out.strip().splitlines()[-1])
    r = subprocess.run([program('ssh-keygen'), '-l', '-f', str(known_hosts(config_path))], capture_output=True, text=True, check=True)
    print('HOST_KEY_FINGERPRINTS (compare with the provider console: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub):')
    print(r.stdout.strip())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=['keys', 'keygen', 'configure', 'copy-id', 'identity', 'check', 'deploy', 'params', 'tun-check'])
    ap.add_argument('--name', default='vps1'); ap.add_argument('--config')
    ap.add_argument('--pem'); ap.add_argument('--ppk'); ap.add_argument('--pub')
    ap.add_argument('--replace', action='store_true', help='configure: overwrite (a backup is kept)')
    ap.add_argument('--confirm', action='store_true', help='deploy: only after the user approved the listed server changes')
    ap.add_argument('--force-existing', action='store_true', help='deploy over an existing 3x-ui/xray (explicit user approval only)')
    a = ap.parse_args(argv)
    config_path = Path(a.config).expanduser() if a.config else default_config(a.name)
    if a.action == 'keys':
        _, pub = key_data(a.pem, a.ppk, a.pub)
        conf = {'key': a.pem, 'ppk': a.ppk, 'pub': a.pub}
        with Key(conf): print('PEM/PPK/PUB pairing verified; temporary private key removed on exit')
        return
    if a.action == 'keygen': keygen(a.name); return
    if a.action == 'configure': configure(config_path, sys.stdin, a.replace); return
    conf = read_config(config_path)
    if a.action == 'copy-id': copy_id(conf, config_path); return
    if a.action == 'tun-check': tun_check(conf); return
    if a.action == 'deploy' and not a.confirm:
        raise ValueError('Review the actual VPS and the listed changes with the user, then pass --confirm')
    with Key(conf) as key:
        if a.action == 'identity': identity(conf, key, config_path)
        elif a.action == 'check': check(conf, key, config_path)
        elif a.action in ('deploy', 'params'):
            p = deploy(conf, key, config_path, a.force_existing) if a.action == 'deploy' else params(conf, key, config_path)
            print('NODE_PARAMS_READ=' + ','.join(k for k, v in p.items() if v) + '  (values not printed; run vps_wizard.py apply)')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError, json.JSONDecodeError) as error:
        raise SystemExit(str(error))
