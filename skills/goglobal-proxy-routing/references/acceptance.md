# S8 acceptance: IPPure + CheckCC

The standard is https://ippure.com/claude.html, the user's final acceptance page. The CheckCC v1.1.1 signals are integrated
(see [checkcc-signals.md](checkcc-signals.md)). Everything is report-only unless you pass `--fix`, and `--fix` asks before **each** change.

## 1. Scripted checks

`python3 scripts/acceptance.py` (alias `run`) is read-only and asks nothing.

| Category | Items |
|---|---|
| network | claude.ai / claude.com / api.anthropic.com `/cdn-cgi/trace` exit on the system path = expected residential IP (`RESIDENTIAL_EXIT_IP` from values.env or `--expected-ip`); one shared exit (IPv6 compared by /48); IPv6 bypass; *_PROXY path vs system path; TUN up; DNS leak (browserleaks / fastly / surfshark resolver echo, CN resolver = fail); OS DNS servers |
| config | *_PROXY in env, shell rc files and `~/.claude/settings*.json`; OS system proxy; `ANTHROPIC_BASE_URL` (loopback = warn "local gateway opt-in", remote relay = fail; only scheme://host:port is printed); the profile routes Claude + all check hosts via the residential group; TUN + DNS hijack in the profile |
| environment | OS timezone + `TZ` (Asia/Shanghai, Urumqi … = fail; HK/Macau/Taipei = warn; suggest Asia/Singapore); OS/terminal locale; CheckCC-equivalent score (scripted estimate); exit/timezone/locale/language consistency |
| browser | Browser language lists (Chrome/Edge/Brave/Chromium Preferences, Firefox prefs.js, Safari = AppleLanguages); Chinese-only fonts (info); WebRTC IP handling policy |

- **Pass bar:** every network + config item is green. The exit code is 1 when a network/config item fails.
- **Report:** `~/.config/goglobal-proxy/reports/acceptance-<time>.json` + `.md` (0600).
- **IPs:** the console masks them unless `--show-ips`; the private report keeps them.
- **Daily check:** `--quick` runs only the network/proxy/relay items (used by `healthcheck.py`).

## 2. Browser stage (three pages)

Run `python3 scripts/acceptance.py browser-guide` for the exact steps.

1. **Local envcheck page:** `python3 scripts/acceptance.py envcheck`.
   - It serves `assets/envcheck/` on `127.0.0.1:<random port>` with a one-time token. The CSP allows only ipinfo.io and claude.ai.
   - Open the printed URL in the browser you use for Claude:
     - a computer-use agent opens it itself;
     - a chat-only agent gives the URL to the human.
   - The page runs every CheckCC signal plus our extensions and posts the result back. The latest report gets one item per hit signal, each with its remediation.
2. **https://ippure.com/claude.html:** read the score, exits, WebRTC, DNS, timezone, language, fonts and emoji. Then run `acceptance.py record --page ippure --score N --item …`.
3. **https://checkcc.org:** read the score and the red cards. Then run `acceptance.py record --page checkcc --score N --item …`.

## 3. Fixes (consent each time)

`acceptance.py --fix` shows each change and applies it only after `y`:
- comment out proxy / TZ lines in rc files (a backup is kept);
- set the OS timezone to Asia/Singapore;
- set the Chromium `WebRtcIPHandlingPolicy=default_public_interface_only` policy.

Everything else (browser language order, fonts, browser choice) is a manual step, printed with the exact menu path.

## 4. Local gateway (a Claude-compatible gateway on 127.0.0.1)

`ANTHROPIC_BASE_URL=http://127.0.0.1:<port>` is reported as a **warn**. It is not changed or removed. It's an explicit opt-in: the
gateway's own upstream must also leave via the residential group, and IPPure-style detection may still classify relay traffic.

## 5. Residual

Built-in CJK fonts, emoji style, UTC+8 and account history can't be removed by settings. Nothing here guarantees an
account will not be restricted; follow Anthropic's supported-regions policy.
