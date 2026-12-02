# modules/ — plug-in routing modules

Each file is one module. `build_profile.py` loads `base` + every module enabled in `answers.yaml → modules`.

```yaml
id: social                      # file name without .yaml
title: 社媒电商…                 # used as the group comment
description: …
default_enabled: true           # used when answers.modules does not mention it
required: true                  # base only
groups: [social]                # select groups this module owns (keys of group_names / categories)
hidden_groups: [chatgpt_backup] # optional
catalog: references/ai-services.yaml   # ai only: catalog block generated after the `ai` slot
rules:                          # slot -> rule lines; targets are {{key}} placeholders
  platform_a: ["RULE-SET,rg-tiktok,{{social}}"]
rule_providers: {rg-tiktok: {type: http, behavior: domain, format: mrs, url: …, path: …, interval: 86400}}
```

Placeholders: any `group_names` key (`{{residential}}`, `{{proxy}}`…), any `aliases` key (`{{spotify}}` → a pool), `{{dns_group}}`.
Slots in first-match order (direct-apps sits at the start of `platform_a`, after ai): `hard_top, chatgpt, ai, pre_a, adblock, platform_a, cn_direct, platform_b, cn_ip, tail, ip_tail, final`
(`platform_a` = platforms with no mainland business, before CN-direct; `platform_b` = platforms with mainland CDNs, after it).
Within a slot, modules are concatenated in the order base, ai, chatgpt, social, streaming, telecom, dev, crypto, adblock, then others alphabetically — unless a module sets `slot_priority: {<slot>: N}` (default 50, lower first, stable). platform_b uses it because rg-google ⊃ YouTube domains, rg-microsoft ⊃ GitHub and rg-amazon ⊃ some Twitch CDN hosts: streaming 10, ai 20, dev 30, base 40, social 50.
`direct-apps` (default on) puts remote-desktop / mesh-VPN / meeting / game-accelerator apps on DIRECT by `PROCESS-NAME`
plus their CN service domains, in `platform_a` with priority 15 — right after ai's payment block (`platform_a: 10`), so every
AI / residential / LinkedIn / payment rule still matches first (`scripts/tests/test_direct_apps.py`). Process rules need
`find-process-mode` (base-settings: `always`; FlClash: 覆写 → 基础 → 查找进程) and never match on iOS; Android matches package names only.
Add an app: append `PROCESS-NAME,<exe>,DIRECT` (Windows with `.exe`, macOS = file in `App.app/Contents/MacOS/`, case-insensitive)
and only CN service domains that no foreign group uses (the test checks overlap). Or per tenant: `custom_rules.platform_a`.
Rule-set hygiene (v2026.10.17.2): OpenAI = MetaCubeX `geosite/openai.mrs` (ChatGPT slot, Arkose pinned with explicit DOMAIN
lines), Claude = `geosite/anthropic.mrs`; shared SaaS (sentry, intercom, statsig, auth0, segment, launchdarkly, algolia,
identrust, cloudflareinsights, featuregates, datadog browser intake, observeit) → residential in `ai.yaml` hard_top; IP / classical
rule sets carry `no-resolve`; UDP/443 rejected per rule set for claude / routing-ai-global / rg-google; both builders add
`empty-fallback: REJECT` to every group. Before adding a domain line, check it is not dead:
`python3 scripts/ruleset_snapshot.py <profile> -o /tmp/rs --shadow` (DEAD = shadowed by an earlier rule with another target).
After editing modules or answers.example.yaml, regenerate the shared template:
`python3 scripts/build_profile.py templates/answers.example.yaml -o templates/profile.template.yaml --force` (a test checks it is current).
