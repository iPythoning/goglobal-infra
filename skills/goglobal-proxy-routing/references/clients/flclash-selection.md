# S6 node selection

After importing, the selectable groups must point at the right lines. `setup_wizard.py` / `vps_wizard.py apply` print exactly which ones ("导入后重新选中：…").

## Clash Verge Rev / mihomo with an external controller: scripted
- Verge serves its own controller, default `127.0.0.1:9097`, with the secret set in **Settings → Clash Settings → External Controller** (it overrides the profile's `external-controller`/`secret`). The mixed port is usually `7897`.
- The user types that secret into a hidden prompt, or exports it locally. The agent never needs to see it:

```sh
python3 scripts/select_nodes.py plan  --controller http://127.0.0.1:9097      # read-only: now → want per group
CONTROLLER_SECRET=… python3 scripts/select_nodes.py apply --controller http://127.0.0.1:9097   # after the user agrees
```

- With plain mihomo using this profile, the controller is `127.0.0.1:${CONTROLLER_PORT}`, and the secret is read from `values.env` automatically.
- `apply` uses `PUT /proxies/<group>` and verifies with `GET`. Selections persist (`profile.store-selected: true`).

## FlClash: click-through (no usable external controller)
**Human checklist**, also used for computer-use. Labels may differ slightly between versions.
1. Open FlClash → **Proxies** (代理) page. Check that the mode at the top is **Rule** (规则).
2. Find the residential group (default **🏠 美国住宅**). Tap or click it and choose the line named in the wizard output:
   - `🏠 住宅·经…` for a client chain;
   - `🏠 <name>·住宅中转` for a VPS relay.
3. Find **🤖 ChatGPT** and choose the VPS line `🇺🇸 <name>·ChatGPT`, if you have one.
4. Leave the other groups on their defaults. The hidden region pools don't show, and that's intended.
5. Tell me when done.

**Computer-use hints:**
- The group list is the main area of the Proxies page. Each group expands into a card or list of options, and the current one is highlighted.
- Confirm by reading the group's displayed current value after clicking.
- Don't touch the TUN, System Proxy or profile switches on this step.

## Verify (agent)
- `python3 scripts/doctor.py --include-residential` (asks consent: sends one request through the residential line):
  - J: the residential exit equals `RESIDENTIAL_EXIT_IP`;
  - D: the ChatGPT exit equals `CHATGPT_EXPECTED_IP`.
- FlClash also writes its running `config.yaml` (macOS: `~/Library/Application Support/com.follow.clash/config.yaml`). `doctor.py --client-config <that file>` confirms the new profile is the one running.
