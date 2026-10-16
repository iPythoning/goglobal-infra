# iOS / iPadOS: FlClash does not exist on iOS

## Apple ID
- Proxy clients are not available in the mainland-China App Store. You need a **non-China-region Apple ID**: US, HK, Japan, etc.
- **Safest:** create a separate Apple ID only for downloads, and sign in under App Store → account → (sign out / sign in) *media & purchases only*. Keep your main iCloud ID unchanged.
- Never use a "shared Apple ID" from the internet. Those are used to lock phones.
- Paid apps need a payment method of that region, e.g. a gift card bought through a reputable channel.

## Client options (pick one)
| App | Core | Fit for this profile |
|---|---|---|
| **Clash Mi** | mihomo | Closest: same core, so the profile loads as-is (groups, rules, `dialer-proxy` chains). Free. Check that it's in your region's store. |
| **Stash** | own engine, Clash-compatible | Good Clash YAML support, paid. Some mihomo-only fields may be ignored or need adjustment: `hidden`, some rule types, `dialer-proxy` chains. |
| **Shadowrocket** | own engine | Imports Clash YAML partially, paid. Chains and policy groups behave differently. Expect to rebuild the residential chain by hand. |
| **Loon** | own engine | Similar caveats to Shadowrocket, paid. |

iOS isn't covered by the automated parity tests. On any non-mihomo app, **verify the exits** (S7) before trusting it:
- Claude/ipinfo exit = your residential IP;
- ChatGPT exit = the VPS IP;
- the trace page doesn't show `loc=CN`.

## Install + import checklist (human)
1. Sign into the App Store with the non-China Apple ID (media & purchases only), then install the app.
2. Import the cfg-hub subscription URL (S9) or the profile file via the Files app (private channel only).
3. On the first connect, iOS asks to **Add VPN Configurations** → **Allow**, then Face ID / passcode. This is the TUN equivalent: everything goes through the app.
4. Use Rule mode, select the nodes like in [flclash-selection.md](flclash-selection.md) (same group names), and tell me when done.
