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
Slots in first-match order: `hard_top, chatgpt, ai, pre_a, adblock, platform_a, cn_direct, platform_b, cn_ip, tail, ip_tail, final`
(`platform_a` = platforms with no mainland business, before CN-direct; `platform_b` = platforms with mainland CDNs, after it).
Within a slot, modules are concatenated in the order base, ai, chatgpt, social, streaming, telecom, dev, adblock, then others alphabetically — unless a module sets `slot_priority: {<slot>: N}` (default 50, lower first, stable). platform_b uses it because rg-google ⊃ YouTube domains, rg-microsoft ⊃ GitHub and rg-amazon ⊃ some Twitch CDN hosts: streaming 10, ai 20, dev 30, base 40, social 50.
After editing modules or answers.example.yaml, regenerate the shared template:
`python3 scripts/build_profile.py templates/answers.example.yaml -o templates/profile.template.yaml --force` (a test checks it is current).
