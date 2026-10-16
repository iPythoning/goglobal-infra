# Runbook: Reality node blocked from mainland China

Symptom: the node worked, and now times out or resets from China while it still works from abroad.
Every step touches only local files until you approve a deploy.

## 1. Check from the China side, bound to the physical interface

```sh
python3 scripts/reality_check.py --name vps1          # or --host <IP> --port 443 --sni www.example.com [--iface en0]
```

- The test sockets are bound to the physical interface:
  - macOS `IP_BOUND_IF`;
  - Linux `SO_BINDTODEVICE`;
  - Windows: bind to the local IP.

  So they **do not go through a running TUN client**. FlClash/Verge in TUN mode would answer from another node or with fake-ip DNS.
- DNS is a raw UDP query to 223.5.5.5 / 119.29.29.29. Fake-ip answers (198.18/15) are ignored.
- Steps: control site → TCP to the SSH port (IP reachability) → TCP to the Reality port → TLS 1.3 with the Reality SNI.

| Verdict | Meaning | Next step |
|---|---|---|
| `local` | The local network or interface guess is wrong | Fix the network; pass `--iface` / `--local-ip` |
| `dns` | No A record from mainland DNS | Put the VPS IP in values.env `*_HOST` |
| `port` | SSH port OK, Reality port blocked | Step 2 |
| `ip` | Neither port reachable | Step 4 to confirm, then step 6 |
| `sni` | TCP OK, TLS for this SNI fails | Step 3 |
| `reachable` | Not a block | Check the public key / short id / UUID, a client core too old for mlkem, or time skew |

Exit code: 0 reachable, 1 blocked, 2 local problem.

## 2. Rotate the port

```sh
python3 scripts/vps_wizard.py rotate --name vps1 --port 8443     # local connection.json only (backup kept)
python3 scripts/vps_wizard.py check --name vps1                  # read-only
# show the plan to the user; after an explicit yes:
python3 scripts/vps_wizard.py deploy --name vps1 --confirm       # idempotent: UUID / keys / short ids kept
python3 scripts/vps_wizard.py apply --name vps1                  # values.env → new profile → re-import or cfg-hub save
python3 scripts/reality_check.py --name vps1
```

The old port stays open in ufw until you remove it with approval: `ufw delete allow <old>/tcp`.

## 3. Rotate the SNI

Run `vps_wizard.py rotate --name vps1 --sni auto`. The read-only check probes candidates; the most over-used SNIs are avoided. Then do check → deploy → apply as in step 2.

## 4. Add Hysteria2 (UDP; often survives a TCP block)

Run `vps_wizard.py rotate --name vps1 --hy2 [--hy2-port 443]`, then check → deploy → apply.

The script can't verify UDP from outside the client. Test the Hy2 node in the client with TUN briefly off for that node, or from a second device.

## 5. CDN fallback (manual)

Put the node behind Cloudflare: a VLESS/VMess + WS + TLS inbound on a CDN-proxied subdomain of a **non-business** domain.
- It's slower, but the IP block no longer matters.
- Create the inbound by hand in your panel, or ask the agent to draft the server change for approval.
- Add the node with `answers.yaml` → `nodes[]` (protocol `vmess-ws`).
- Never route Claude through a CDN-fronted generic node unless its exit is the residential IP. The invariants enforce this.

## 6. Re-IP / new VPS

If `ip` persists, and Hy2 is also dead:
- request a new IP from the provider (some charge for it);
- or create a new VPS (recommendations.yaml), then run `vps_wizard.py intake` → `check` → `deploy --confirm` → `apply`.

## 7. Existing 3x-ui panel (read-only import)

If the node was made with 3x-ui, import its inbounds instead of retyping them. The import never writes to the panel.

```sh
python3 scripts/xui_import.py from-db ./x-ui.db --host <public IP>        # a COPY of /etc/x-ui/x-ui.db, opened read-only
python3 scripts/xui_import.py from-api --url https://panel:2053/<base> --host <IP>    # login + list only, password asked hidden
python3 scripts/xui_import.py from-ssh --name vps1                        # sqlite mode=ro over SSH
# add --write to merge into answers.yaml + values.env (backups kept), then rebuild
```

- Supported: VLESS+Reality+Vision, VMess+WS+TLS, Trojan TLS, Shadowsocks and Hysteria2. Others are listed as skipped.
- The Reality **private** key is never read into the output.
