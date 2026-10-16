#!/usr/bin/env bash
# Derived from liseami/CCBaga skills/ccbaga-network/scripts/setup-vps.sh (MIT, commit 30a171f; see THIRD_PARTY/).
# Modified for goglobal-proxy-routing: roles (residential_relay / chatgpt / both), optional Hysteria2, Reality SNI
# auto-probe avoiding over-used SNIs, no plain-HTTP subscription server, no Stripe direct exception, Ubuntu support,
# refuses to overwrite an existing 3x-ui / xray / sing-box install unless FORCE_EXISTING=1, state in /etc/goglobal-vps.env.
# =============================================================================
# Fresh Debian 12/13 or Ubuntu 22.04/24.04, run as root (scripts/vps/network.py pipes it over SSH stdin).
#
#   ROLE=residential_relay : client ─VLESS+Reality+Vision─► VPS ─SOCKS5─► static residential IP ─► Internet
#                            (all TCP via the residential proxy, fails closed; UDP/BitTorrent/private ranges blocked)
#   ROLE=chatgpt           : client ─VLESS+Reality+Vision─► VPS ─► Internet (fixed VPS IPv4)
#   ROLE=both              : both inbounds on two ports (REALITY_PORT = residential relay, DIRECT_PORT = direct)
#   HY2=1                  : extra Hysteria2 inbound (UDP) as a fallback entry when Reality is blocked from China;
#                            routed like the primary role (relay → residential SOCKS5, TCP only; chatgpt → direct)
#
# Idempotent: generated identity is persisted in $STATE_FILE (root 600) and reused on re-runs.
# Never prints UUIDs, keys or passwords. Ends with GG_DEPLOY_OK=1 only when every self-test passed.
# =============================================================================
set -euo pipefail

ROLE="${ROLE:-residential_relay}"
HOME_HOST="${HOME_HOST:-}"; HOME_PORT="${HOME_PORT:-}"; HOME_USER="${HOME_USER:-}"; HOME_PASS="${HOME_PASS:-}"
EXPECTED_EXIT_IP="${EXPECTED_EXIT_IP:-}"
SERVER_ADDR="${SERVER_ADDR:-}"
REALITY_PORT="${REALITY_PORT:-443}"
DIRECT_PORT="${DIRECT_PORT:-}"
REALITY_SNI="${REALITY_SNI:-auto}"
HY2="${HY2:-0}"; HY2_PORT="${HY2_PORT:-443}"
SSH_PORT="${SSH_PORT:-22}"                      # only opened in ufw; sshd port is NOT changed
XRAY_VERSION="${XRAY_VERSION:-}"
SKIP_UPGRADE="${SKIP_UPGRADE:-0}"
FORCE_EXISTING="${FORCE_EXISTING:-0}"
STATE_FILE="${STATE_FILE:-/etc/goglobal-vps.env}"
XRAY_CONF=/usr/local/etc/xray/config.json
TEST_SOCKS_PORT=10808
# Over-used Reality SNIs (widely copied defaults, easy to fingerprint) — never auto-picked.
OVERUSED_SNI="www.microsoft.com www.apple.com apple.com addons.mozilla.org www.lovelive-anime.jp dl.google.com www.google.com www.cloudflare.com www.yahoo.com itunes.apple.com swdist.apple.com gateway.icloud.com www.icloud.com www.bing.com www.amazon.com aws.amazon.com www.speedtest.net"
SNI_CANDIDATES="${SNI_CANDIDATES:-www.nvidia.com www.amd.com www.intel.com www.samsung.com www.dell.com www.hp.com www.lenovo.com www.asus.com www.logitech.com www.cisco.com www.oracle.com www.ibm.com www.tesla.com www.sony.com s0.awsstatic.com d1.awsstatic.com}"

log()  { printf '[+] %s\n' "$*"; }
warn() { printf '[!] %s\n' "$*" >&2; }
die()  { printf '[x] %s\n' "$*" >&2; exit 1; }
RUN_TS="$(date +%Y%m%d-%H%M%S)"
backup() { [[ -f "$1" ]] && cp -a "$1" "$1.bak-$RUN_TS" || true; }
write_file() {
  local path="$1" content="$2" mode="${3:-644}"
  if [[ -f "$path" ]] && [[ "$(cat "$path")" == "$content" ]]; then return 1; fi
  backup "$path"; mkdir -p "$(dirname "$path")"; printf '%s\n' "$content" > "$path"; chmod "$mode" "$path"; return 0
}
wait_dpkg() {
  local i=0
  while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock >/dev/null 2>&1; do
    (( i++ == 0 )) && log "Waiting for dpkg/apt lock..."; (( i > 120 )) && die "dpkg lock still held after 10 minutes"; sleep 5
  done
}
apt_get() { wait_dpkg; DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold -y -qq "$@"; }
retry() { local n=0 max=5; until "$@"; do n=$((n + 1)); (( n >= max )) && return 1; warn "retry $n/$max: $1"; sleep $((n * 5)); done; }

# ----------------------------------------------------------------------------- preflight
[[ $EUID -eq 0 ]] || die "Run as root."
[[ -r /etc/os-release ]] && . /etc/os-release
case "${ID:-}:${VERSION_ID:-}" in debian:12|debian:13|ubuntu:22.04|ubuntu:24.04) ;; *) die "Debian 12/13 or Ubuntu 22.04/24.04 required (detected: ${PRETTY_NAME:-unknown})." ;; esac
case "$ROLE" in residential_relay|chatgpt|both) ;; *) die "ROLE must be residential_relay, chatgpt or both" ;; esac
NEED_RES=0; [[ "$ROLE" != chatgpt ]] && NEED_RES=1
if [[ $NEED_RES == 1 ]]; then
  for v in HOME_HOST HOME_PORT HOME_USER HOME_PASS; do [[ -n "${!v}" ]] || die "Required variable $v is not set (role $ROLE)."; done
  [[ "$HOME_PORT" =~ ^[0-9]+$ ]] || die "HOME_PORT must be numeric"
  EXPECTED_EXIT_IP="${EXPECTED_EXIT_IP:-$HOME_HOST}"
fi
[[ "$ROLE" == both && -z "$DIRECT_PORT" ]] && DIRECT_PORT=8443
[[ "$ROLE" == chatgpt ]] && DIRECT_PORT="${DIRECT_PORT:-$REALITY_PORT}"
[[ "$ROLE" == both && "$DIRECT_PORT" == "$REALITY_PORT" ]] && die "REALITY_PORT and DIRECT_PORT must differ for role both"

# Existing proxy stacks we must not silently overwrite
EXISTING=""
if [[ ! -f "$STATE_FILE" ]]; then
  systemctl list-unit-files 2>/dev/null | grep -qE '^(x-ui|3x-ui)\.service' && EXISTING+="3x-ui "
  [[ -d /usr/local/x-ui || -d /etc/x-ui ]] && EXISTING+="3x-ui-files "
  [[ -f "$XRAY_CONF" ]] && EXISTING+="xray-config "
  pgrep -x xray >/dev/null 2>&1 && EXISTING+="xray-running "
  pgrep -x sing-box >/dev/null 2>&1 && EXISTING+="sing-box "
  pgrep -x hysteria >/dev/null 2>&1 && EXISTING+="hysteria "
fi
if [[ -n "$EXISTING" ]]; then
  [[ "$FORCE_EXISTING" == 1 ]] || die "Existing proxy stack found (${EXISTING% }). Refusing to overwrite. Use a fresh VPS, or re-run with FORCE_EXISTING=1 after explicit approval."
  warn "FORCE_EXISTING=1: continuing over existing ${EXISTING% } (backups are kept as *.bak-$RUN_TS)"
fi

if [[ -f "$STATE_FILE" ]]; then
  log "Loading saved identity from $STATE_FILE"
  while IFS='=' read -r k val; do
    [[ "$k" =~ ^(XRAY_UUID|XRAY_PRIVATE_KEY|SHORT_ID_RES|SHORT_ID_DIRECT|HY2_PASSWORD)$ ]] || continue
    [[ -z "${!k:-}" ]] && printf -v "$k" '%s' "$val"
  done < "$STATE_FILE"
fi
XRAY_UUID="${XRAY_UUID:-}"; XRAY_PRIVATE_KEY="${XRAY_PRIVATE_KEY:-}"; SHORT_ID_RES="${SHORT_ID_RES:-}"; SHORT_ID_DIRECT="${SHORT_ID_DIRECT:-}"; HY2_PASSWORD="${HY2_PASSWORD:-}"

# ----------------------------------------------------------------------------- 1. packages
log "Updating system and installing base packages"
apt_get update
[[ "$SKIP_UPGRADE" == "1" ]] || apt_get full-upgrade
apt_get install ca-certificates curl wget unzip openssl python3 psmisc ufw fail2ban python3-systemd nftables unattended-upgrades apt-listchanges vnstat
systemctl enable --now vnstat >/dev/null 2>&1 || true
if ! systemctl is-active --quiet systemd-timesyncd && ! systemctl is-active --quiet chrony; then
  apt_get install systemd-timesyncd || true; systemctl enable --now systemd-timesyncd >/dev/null 2>&1 || true
fi

# ----------------------------------------------------------------------------- 2. BBR + tuning
log "Applying kernel network tuning (BBR + fq)"
write_file /etc/sysctl.d/98-proxy-tuning.conf "$(cat <<'EOF'
# goglobal setup-vps.sh. Rollback: rm this file && sysctl --system
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
net.core.rmem_max = 67108864
net.core.wmem_max = 67108864
net.ipv4.tcp_rmem = 4096 131072 67108864
net.ipv4.tcp_wmem = 4096 65536 67108864
net.ipv4.tcp_notsent_lowat = 131072
net.ipv4.tcp_slow_start_after_idle = 0
net.ipv4.tcp_mtu_probing = 1
net.ipv4.tcp_fastopen = 3
net.core.somaxconn = 8192
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_keepalive_time = 300
net.ipv4.tcp_keepalive_intvl = 30
net.ipv4.tcp_keepalive_probes = 5
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
EOF
)" || true
modprobe tcp_bbr 2>/dev/null || true
sysctl --system >/dev/null 2>&1 || warn "sysctl --system reported errors"
[[ "$(sysctl -n net.ipv4.tcp_congestion_control)" == "bbr" ]] || warn "BBR is not active"

# ----------------------------------------------------------------------------- 3. SSH hardening (lock-out safe)
log "Hardening SSH (key-only)"
if [[ -s /root/.ssh/authorized_keys ]] || compgen -G "/home/*/.ssh/authorized_keys" >/dev/null; then
  if write_file /etc/ssh/sshd_config.d/01-hardening.conf "$(cat <<'EOF'
# goglobal setup-vps.sh. Rollback: rm this file; systemctl reload ssh
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
AuthenticationMethods publickey
X11Forwarding no
MaxAuthTries 3
LoginGraceTime 30
ClientAliveInterval 60
ClientAliveCountMax 3
EOF
)"; then
    if sshd -t; then
      systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || systemctl try-reload-or-restart ssh 2>/dev/null \
        || warn "could not reload sshd; the drop-in applies on next sshd start"
      warn "SSH reloaded: TEST A NEW SSH SESSION BEFORE CLOSING THIS ONE."
    else
      warn "sshd -t failed; reverting SSH drop-in"; rm -f /etc/ssh/sshd_config.d/01-hardening.conf
    fi
  fi
else
  warn "No authorized_keys found — SKIPPING key-only SSH hardening to avoid lock-out."
fi

# ----------------------------------------------------------------------------- 4. fail2ban + unattended-upgrades
write_file /etc/fail2ban/jail.d/zz-local.conf "$(cat <<'EOF'
# goglobal setup-vps.sh. Rollback: rm this file; systemctl restart fail2ban
[DEFAULT]
ignoreip = 127.0.0.1/8 ::1
banaction = nftables
banaction_allports = nftables[type=allports]
bantime = 1h
bantime.increment = true
findtime = 10m
maxretry = 5
[sshd]
enabled = true
backend = systemd
EOF
)" || true
systemctl enable fail2ban >/dev/null 2>&1; systemctl restart fail2ban || warn "fail2ban restart failed"
write_file /etc/apt/apt.conf.d/20auto-upgrades $'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";' || true
write_file /etc/apt/apt.conf.d/52unattended-upgrades-local 'Unattended-Upgrade::Automatic-Reboot "false";' || true

# ----------------------------------------------------------------------------- 5. Xray
install_xray() {
  local script rc=0; script="$(mktemp)"
  curl -fsSL --retry 3 -o "$script" https://github.com/XTLS/Xray-install/raw/main/install-release.sh || { rm -f "$script"; return 1; }
  if [[ -n "$XRAY_VERSION" ]]; then bash "$script" install --version "$XRAY_VERSION" || rc=$?; else bash "$script" install || rc=$?; fi
  rm -f "$script"; return "$rc"
}
if ! command -v xray >/dev/null 2>&1; then log "Installing Xray ${XRAY_VERSION:-latest stable}"; retry install_xray || die "Xray install failed"; fi
[[ -f /usr/local/share/xray/geoip.dat ]] || retry bash -c "curl -fsSL https://github.com/XTLS/Xray-install/raw/main/install-release.sh | bash -s -- install-geodata" || die "geodata download failed"

# ----------------------------------------------------------------------------- 6. identity + SNI
[[ -n "$XRAY_UUID" ]] || XRAY_UUID="$(xray uuid)"
[[ -n "$SHORT_ID_RES" ]] || SHORT_ID_RES="$(openssl rand -hex 8)"
[[ -n "$SHORT_ID_DIRECT" ]] || SHORT_ID_DIRECT="$(openssl rand -hex 8)"
[[ -n "$HY2_PASSWORD" ]] || HY2_PASSWORD="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-28)"
x25519_field() { awk -F': *' -v k="$1" 'tolower($1) ~ k {print $2; exit}'; }
[[ -n "$XRAY_PRIVATE_KEY" ]] || XRAY_PRIVATE_KEY="$(xray x25519 | x25519_field 'private')"
XRAY_PUBLIC_KEY="$(xray x25519 -i "$XRAY_PRIVATE_KEY" | x25519_field 'public|password')"
[[ -n "$XRAY_PRIVATE_KEY" && -n "$XRAY_PUBLIC_KEY" ]] || die "Could not obtain Reality keypair"

pick_sni() {  # fastest TLS1.3 + HTTP/2 candidate from this VPS, never an over-used one
  local best="" bt=99 c v t
  for c in $SNI_CANDIDATES; do
    [[ " $OVERUSED_SNI " == *" $c "* ]] && continue
    read -r v t < <(curl -so /dev/null --tlsv1.3 --http2 --max-time 5 -w '%{http_version} %{time_appconnect}' "https://$c/" 2>/dev/null || echo "0 99")
    [[ "$v" == 2 ]] || continue
    if awk -v a="$t" -v b="$bt" 'BEGIN{exit !(a>0 && a<b)}'; then best="$c"; bt="$t"; fi
  done
  printf '%s' "$best"
}
if [[ "$REALITY_SNI" == auto || -z "$REALITY_SNI" ]]; then
  REALITY_SNI="$(pick_sni)"; [[ -n "$REALITY_SNI" ]] || die "No usable Reality SNI candidate (TLS1.3+h2) reachable from this VPS; set REALITY_SNI"
  log "Reality SNI auto-picked: $REALITY_SNI"
elif [[ " $OVERUSED_SNI " == *" $REALITY_SNI "* ]]; then
  warn "REALITY_SNI $REALITY_SNI is an over-used default and easier to fingerprint"
fi

if [[ -z "$SERVER_ADDR" ]]; then
  SERVER_ADDR="$(retry curl -4 -fsS --max-time 10 https://api.ipify.org || true)"
  [[ -n "$SERVER_ADDR" ]] || SERVER_ADDR="$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')"
fi
VPS_IPV4="$(curl -4 -fsS --max-time 10 https://api.ipify.org || echo "$SERVER_ADDR")"

# ----------------------------------------------------------------------------- 7. Xray config
log "Writing Xray config (role $ROLE)"
NEW_CONF="$(mktemp --suffix=.json)"
export ROLE XRAY_UUID XRAY_PRIVATE_KEY SHORT_ID_RES SHORT_ID_DIRECT REALITY_PORT DIRECT_PORT REALITY_SNI HOME_HOST HOME_PORT HOME_USER HOME_PASS
python3 - "$NEW_CONF" <<'PY'
# >>> xray-config (tests extract and run this block offline)
import json, os, sys
e = os.environ
role = e["ROLE"]
ka = {"tcpKeepAliveIdle": 300, "tcpKeepAliveInterval": 30, "tcpcongestion": "bbr"}
def inbound(tag, port, sid):
    return {"tag": tag, "port": int(port), "protocol": "vless",
            "settings": {"clients": [{"id": e["XRAY_UUID"], "flow": "xtls-rprx-vision"}], "decryption": "none"},
            "streamSettings": {"network": "tcp", "security": "reality",
                               "realitySettings": {"dest": e["REALITY_SNI"] + ":443", "serverNames": [e["REALITY_SNI"]],
                                                   "privateKey": e["XRAY_PRIVATE_KEY"], "shortIds": [sid]},
                               "sockopt": dict(tcpFastOpen=True, **ka)},
            "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"], "routeOnly": True}}
inbounds, rules = [], [{"type": "field", "ip": ["geoip:private"], "outboundTag": "block"},
                       {"type": "field", "protocol": ["bittorrent"], "outboundTag": "block"}]
outbounds = [{"tag": "block", "protocol": "blackhole"}]
if role in ("residential_relay", "both"):
    inbounds.append(inbound("in-res", e["REALITY_PORT"], e["SHORT_ID_RES"]))
    outbounds.append({"tag": "home", "protocol": "socks",
                      "settings": {"servers": [{"address": e["HOME_HOST"], "port": int(e["HOME_PORT"]),
                                                "users": [{"user": e["HOME_USER"], "pass": e["HOME_PASS"]}]}]},
                      "streamSettings": {"sockopt": dict(tcpFastOpen=False, **ka)}})
    # residential SOCKS has no UDP: block UDP so it fails fast and closed; all TCP -> home, no direct fallback
    rules += [{"type": "field", "inboundTag": ["in-res"], "network": "udp", "outboundTag": "block"},
              {"type": "field", "inboundTag": ["in-res"], "network": "tcp", "outboundTag": "home"}]
if role in ("chatgpt", "both"):
    inbounds.append(inbound("in-direct", e["DIRECT_PORT"], e["SHORT_ID_DIRECT"]))
    outbounds.append({"tag": "direct", "protocol": "freedom", "settings": {"domainStrategy": "UseIPv4"}})
    rules.append({"type": "field", "inboundTag": ["in-direct"], "outboundTag": "direct"})
conf = {"log": {"loglevel": "warning"},
        "dns": {"servers": ["https+local://1.1.1.1/dns-query"], "queryStrategy": "UseIPv4"},
        "inbounds": inbounds, "outbounds": outbounds,
        "routing": {"domainStrategy": "AsIs", "rules": rules},
        "policy": {"levels": {"0": {"handshake": 4, "connIdle": 300, "uplinkOnly": 1, "downlinkOnly": 1}}}}
with open(sys.argv[1], "w") as f:
    json.dump(conf, f, indent=1)
# <<< xray-config
PY
xray run -test -config "$NEW_CONF" >/dev/null || { rm -f "$NEW_CONF"; die "Generated Xray config failed validation"; }
if [[ -f "$XRAY_CONF" ]] && cmp -s "$NEW_CONF" "$XRAY_CONF"; then rm -f "$NEW_CONF"; else backup "$XRAY_CONF"; install -m 640 "$NEW_CONF" "$XRAY_CONF"; rm -f "$NEW_CONF"; fi
XG="$(systemctl show xray.service -p Group --value)"; [[ -n "$XG" ]] || XG="$(id -gn "$(systemctl show xray.service -p User --value || echo root)" 2>/dev/null || echo root)"
chown "root:${XG}" "$XRAY_CONF"; chmod 640 "$XRAY_CONF"
systemctl enable xray >/dev/null 2>&1; systemctl restart xray

# ----------------------------------------------------------------------------- 8. optional Hysteria2
HY2_SNI=""; HY2_FINGERPRINT=""
if [[ "$HY2" == 1 ]]; then
  log "Installing Hysteria2 (official installer) as a fallback inbound on udp/${HY2_PORT}"
  command -v hysteria >/dev/null 2>&1 || retry bash -c 'curl -fsSL https://get.hy2.sh/ | bash' || die "Hysteria2 install failed"
  HY2_SNI="$REALITY_SNI"
  mkdir -p /etc/hysteria
  if [[ ! -s /etc/hysteria/cert.pem ]]; then
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 3650 -subj "/CN=${HY2_SNI}" \
      -addext "subjectAltName=DNS:${HY2_SNI}" -keyout /etc/hysteria/key.pem -out /etc/hysteria/cert.pem >/dev/null 2>&1
  fi
  HY2_FINGERPRINT="$(openssl x509 -in /etc/hysteria/cert.pem -noout -fingerprint -sha256 | cut -d= -f2 | tr -d ':' | tr 'A-F' 'a-f')"
  export HY2_PORT HY2_PASSWORD HY2_SNI
  python3 - /etc/hysteria/config.yaml.new <<'PY'
# >>> hy2-config (tests extract and run this block offline)
import json, os, sys
e = os.environ
relay = e["ROLE"] in ("residential_relay", "both")
q = json.dumps  # JSON strings are valid YAML scalars
L = [f"listen: ':{int(e['HY2_PORT'])}'",
     "tls:", "  cert: /etc/hysteria/cert.pem", "  key: /etc/hysteria/key.pem",
     "auth:", "  type: password", f"  password: {q(e['HY2_PASSWORD'])}",
     "masquerade:", "  type: proxy", "  proxy:", f"    url: {q('https://' + e['HY2_SNI'] + '/')}", "    rewriteHost: true"]
if relay:
    L += ["outbounds:", "  - name: home", "    type: socks5", "    socks5:",
          f"      addr: {q(e['HOME_HOST'] + ':' + e['HOME_PORT'])}", f"      username: {q(e['HOME_USER'])}", f"      password: {q(e['HOME_PASS'])}"]
else:
    L += ["outbounds:", "  - name: v4", "    type: direct", "    direct:", "      mode: 4"]
acl = ["reject(10.0.0.0/8)", "reject(172.16.0.0/12)", "reject(192.168.0.0/16)", "reject(127.0.0.0/8)", "reject(100.64.0.0/10)"]
acl += ["reject(all, udp/*)", "home(all)"] if relay else ["v4(all)"]
L += ["acl:", "  inline:"] + [f"    - {q(x)}" for x in acl]
with open(sys.argv[1], "w") as f:
    f.write("\n".join(L) + "\n")
# <<< hy2-config
PY
  backup /etc/hysteria/config.yaml; mv /etc/hysteria/config.yaml.new /etc/hysteria/config.yaml
  HU="$(systemctl show hysteria-server.service -p User --value 2>/dev/null || true)"
  if [[ -n "$HU" && "$HU" != root ]] && id "$HU" >/dev/null 2>&1; then chown -R "root:$(id -gn "$HU")" /etc/hysteria; chmod 750 /etc/hysteria; chmod 640 /etc/hysteria/*; else chmod 600 /etc/hysteria/*; fi
  systemctl enable hysteria-server >/dev/null 2>&1; systemctl restart hysteria-server
fi

# ----------------------------------------------------------------------------- 9. firewall (SSH first)
log "Configuring ufw"
ufw default deny incoming >/dev/null; ufw default allow outgoing >/dev/null
ufw allow "${SSH_PORT}/tcp" >/dev/null
[[ "$ROLE" != chatgpt ]] && ufw allow "${REALITY_PORT}/tcp" >/dev/null
[[ "$ROLE" != residential_relay ]] && ufw allow "${DIRECT_PORT}/tcp" >/dev/null
[[ "$HY2" == 1 ]] && ufw allow "${HY2_PORT}/udp" >/dev/null
# Legacy CCBaga plain-HTTP subscription server: removed in this fork; disable it if a previous run left it behind
systemctl disable --now sub >/dev/null 2>&1 || true
ufw --force enable >/dev/null

# ----------------------------------------------------------------------------- 10. persist state (root 600)
umask 077
install -m 600 /dev/null "$STATE_FILE"
{
  printf 'ROLE=%s\nSERVER_ADDR=%s\nVPS_IPV4=%s\nREALITY_PORT=%s\nDIRECT_PORT=%s\nREALITY_SNI=%s\n' "$ROLE" "$SERVER_ADDR" "$VPS_IPV4" "$REALITY_PORT" "$DIRECT_PORT" "$REALITY_SNI"
  printf 'XRAY_UUID=%s\nXRAY_PRIVATE_KEY=%s\nXRAY_PUBLIC_KEY=%s\nSHORT_ID_RES=%s\nSHORT_ID_DIRECT=%s\n' "$XRAY_UUID" "$XRAY_PRIVATE_KEY" "$XRAY_PUBLIC_KEY" "$SHORT_ID_RES" "$SHORT_ID_DIRECT"
  printf 'HY2=%s\nHY2_PORT=%s\nHY2_PASSWORD=%s\nHY2_SNI=%s\nHY2_FINGERPRINT=%s\nEXPECTED_EXIT_IP=%s\n' "$HY2" "$HY2_PORT" "$HY2_PASSWORD" "$HY2_SNI" "$HY2_FINGERPRINT" "$EXPECTED_EXIT_IP"
} > "$STATE_FILE"
umask 022

# ----------------------------------------------------------------------------- 11. self-test (local client → this server)
log "Running self-test"
FAIL=0
check() { if "$@" >/dev/null 2>&1; then printf '  PASS %s\n' "$DESC"; else printf '  FAIL %s\n' "$DESC"; FAIL=1; fi; }
DESC="xray -test";          check xray run -test -config "$XRAY_CONF"
sleep 1
DESC="xray service active"; check systemctl is-active --quiet xray
DESC="fail2ban active";     check systemctl is-active --quiet fail2ban
DESC="BBR active";          check test "$(sysctl -n net.ipv4.tcp_congestion_control)" = bbr
[[ "$HY2" == 1 ]] && { DESC="hysteria-server active"; check systemctl is-active --quiet hysteria-server; }
probe() {  # $1 port, $2 shortId → prints exit IP through a throw-away local VLESS client
  local conf log pid ip
  conf="$(mktemp --suffix=.json)"; log="$(mktemp)"
  cat > "$conf" <<EOF
{"log":{"loglevel":"warning"},"inbounds":[{"port":${TEST_SOCKS_PORT},"listen":"127.0.0.1","protocol":"socks"}],
 "outbounds":[{"protocol":"vless","settings":{"vnext":[{"address":"127.0.0.1","port":$1,"users":[{"id":"${XRAY_UUID}","flow":"xtls-rprx-vision","encryption":"none"}]}]},
  "streamSettings":{"network":"tcp","security":"reality","realitySettings":{"serverName":"${REALITY_SNI}","fingerprint":"chrome","publicKey":"${XRAY_PUBLIC_KEY}","shortId":"$2"}}}]}
EOF
  xray run -config "$conf" >"$log" 2>&1 & pid=$!
  sleep 2
  ip="$(curl -fsS --max-time 15 -x "socks5h://127.0.0.1:${TEST_SOCKS_PORT}" https://api.ipify.org || echo none)"
  kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; rm -f "$conf" "$log"
  printf '%s' "$ip"
}
if [[ "$ROLE" != chatgpt ]]; then
  GOT="$(probe "$REALITY_PORT" "$SHORT_ID_RES")"; DESC="relay inbound exits at residential ${EXPECTED_EXIT_IP} (got ${GOT})"; check test "$GOT" = "$EXPECTED_EXIT_IP"
fi
if [[ "$ROLE" != residential_relay ]]; then
  GOT="$(probe "$DIRECT_PORT" "$SHORT_ID_DIRECT")"; DESC="direct inbound exits at VPS ${VPS_IPV4} (got ${GOT})"; check test "$GOT" = "$VPS_IPV4"
fi

cat <<EOF

================================================================================
 Setup $( [[ $FAIL -eq 0 ]] && echo "complete - all self-tests passed" || echo "INCOMPLETE - SOME SELF-TESTS FAILED")
 Role              : ${ROLE}
 Reality           : SNI ${REALITY_SNI}; relay port ${REALITY_PORT}$( [[ "$ROLE" != residential_relay ]] && echo "; direct port ${DIRECT_PORT}")
 Hysteria2         : $( [[ "$HY2" == 1 ]] && echo "udp/${HY2_PORT}" || echo off)
 Firewall (ufw)    : ${SSH_PORT}/tcp + the ports above
 Secrets           : ${STATE_FILE} (root only; read back over SSH by network.py params, never printed)
================================================================================
EOF
[[ "$FAIL" -eq 0 ]] && echo "GG_DEPLOY_OK=1"
exit "$FAIL"
