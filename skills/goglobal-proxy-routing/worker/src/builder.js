// Port of skills/goglobal-proxy-routing/scripts/build_profile.py + render_profile.py + check_invariants.py (essentials).
// Output must be byte-identical to the Python builder for the same answers (tested by test_parity.mjs).
import { BUNDLE } from "./bundle.js";

const SLOTS = ["hard_top", "chatgpt", "ai", "pre_a", "adblock", "platform_a", "cn_direct", "platform_b", "cn_ip", "tail", "ip_tail", "final"];
export const RP_EXT = { mrs: "mrs", yaml: "yaml", text: "list" }; // rule_provider_mirror file extension by provider format
const SPECIAL = new Set(["DIRECT", "REJECT", "REJECT-DROP", "PASS"]);
const CHATGPT_CHECK_URL = "https://chatgpt.com/cdn-cgi/trace"; // 🤖 ChatGPT fallback health check: tests the real service path
// [module id, group_names key] of the plain select groups, in UI order (mirror of build_profile.py GROUP_MODULES).
const GROUP_MODULES = [["social", "social"], ["streaming", "media"], ["telecom", "telecom"], ["dev", "dev"], ["crypto", "crypto"], ["adblock", "adblock"]];
const BEGIN_R = "# >>> ai-routes (managed by assign_ai_routes.py; edit references/ai-services.yaml instead) >>>";
const END_R = "# <<< ai-routes <<<";
const BEGIN_G = "# >>> ai-group (managed by assign_ai_routes.py) >>>";
const END_G = "# <<< ai-group <<<";
// airports[].region: treat every node of that subscription as this region (prefix is matched by the pool filters).
export const REGIONS = { HK: "🇭🇰 香港|", JP: "🇯🇵 日本|", SG: "🇸🇬 新加坡|", TW: "🇹🇼 台湾|", US: "🇺🇸 美国|", UK: "🇬🇧 英国|", KR: "🇰🇷 韩国|" };
export const JUNK = "(?i)官网|流量|到期|剩余|过期|套餐|重置|expire|traffic";

export class BuildError extends Error {}
const die = (m) => { throw new BuildError(m); };

export function q(s) {
  s = String(s);
  return /^[^\s'"#:{}\[\],&*!|>%@`][^#:]*$/.test(s) && !s.endsWith(" ") ? s : "'" + s.replaceAll("'", "''") + "'";
}

function nodeLines(n) {
  const P = n.env, proto = n.protocol;
  const L = [`- name: ${q(n.name)}`];
  if (proto === "vless-reality") {
    L.push("  type: vless", `  server: \${${P}_HOST}`, `  port: \${${P}_PORT:-443}`, `  uuid: \${${P}_UUID}`, "  network: tcp", "  udp: true",
      "  tls: true", "  flow: xtls-rprx-vision", `  servername: \${${P}_SNI:-www.apple.com}`, "  client-fingerprint: chrome", "  reality-opts:",
      `    public-key: \${${P}_REALITY_PUBKEY}`, `    short-id: \${${P}_REALITY_SHORTID}`);
    if (n.mlkem) L.push("    support-x25519mlkem768: true   # needs a go1.26+ mihomo build");
  } else if (proto === "vmess-ws") {
    L.push("  type: vmess", `  server: \${${P}_HOST}`, `  port: \${${P}_PORT:-443}`, `  uuid: \${${P}_UUID}`, "  alterId: 0", "  cipher: auto",
      "  udp: true", "  tls: true", `  servername: \${${P}_SNI}`, "  network: ws", "  ws-opts:", `    path: \${${P}_WS_PATH:-/}`,
      "    headers:", `      Host: \${${P}_SNI}`);
  } else if (proto === "trojan") {
    L.push("  type: trojan", `  server: \${${P}_HOST}`, `  port: \${${P}_PORT:-443}`, `  password: \${${P}_PASSWORD}`, `  sni: \${${P}_SNI}`, "  udp: true");
  } else if (proto === "hysteria2") {
    L.push("  type: hysteria2", `  server: \${${P}_HOST}`, `  port: \${${P}_PORT:-443}`, `  password: \${${P}_PASSWORD}`, `  sni: \${${P}_SNI}`);
    if (n.pin_cert) L.push(`  fingerprint: \${${P}_FINGERPRINT}   # self-signed server cert pinned by SHA-256 (vps_wizard)`);
  } else if (proto === "shadowsocks") {
    L.push("  type: ss", `  server: \${${P}_HOST}`, `  port: \${${P}_PORT}`, `  cipher: \${${P}_CIPHER:-2022-blake3-aes-128-gcm}`,
      `  password: \${${P}_PASSWORD}`, "  udp: true");
  } else if (proto === "socks5" || proto === "http") {
    L.push(`  type: ${proto}`, `  server: \${${P}_HOST}`, `  port: \${${P}_PORT}`, `  username: \${${P}_USER}`, `  password: \${${P}_PASS}`);
  } else die(`node ${n.name}: unknown protocol ${proto}`);
  return L;
}

function buildRules(cat, aiGroup, dedicated, existing) {
  const lines = [BEGIN_R], seen = new Set(existing);
  const add = (r) => { if (!seen.has(r)) { lines.push(r); seen.add(r); } };
  for (const s of cat.services) if (s.quic_block) for (const d of [...(s.domain_suffix || []), ...(s.domain || [])]) add(`- AND,((NETWORK,UDP),(DST-PORT,443),(DOMAIN-SUFFIX,${d})),REJECT`);
  for (const s of cat.services) {
    const ex = s.exit; let tgt;
    if (ex === "residential") tgt = aiGroup;
    else if (ex.startsWith("dedicated:")) { const k = ex.split(":")[1]; if (!(k in dedicated)) die(`service ${s.id} needs dedicated ${k}`); tgt = dedicated[k]; }
    else die(`unknown exit ${ex} for ${s.id}`);
    lines.push(`# ${s.id}: ${s.name || ""}`);
    for (const d of s.domain || []) add(`- DOMAIN,${d},${tgt}`);
    for (const d of s.domain_suffix || []) add(`- DOMAIN-SUFFIX,${d},${tgt}`);
    for (const k of s.domain_keyword || []) add(`- DOMAIN-KEYWORD,${k},${tgt}`);
    for (const rs of s.rule_set || []) add(`- RULE-SET,${rs},${tgt}`);
  }
  lines.push(END_R);
  return lines;
}

const TUN_STACKS = ["mixed", "system", "gvisor"];
const TUN_NOTE = "# TUN first, System Proxy OFF: every app (also ones that ignore proxy settings) goes through the rules and DNS is hijacked. " +
  "FlClash / Clash Verge Rev drive TUN from their own toggle and may override this block.";
// answers.tun {enable, stack, strict_route}; absent = TUN on. Mirror of build_profile.py tun_lines().
function tunLines(a) {
  let t = a.tun;
  if (t === undefined || t === null) t = {};
  if (t === false) t = { enable: false };
  if (typeof t !== "object" || Array.isArray(t)) die("tun: must be a mapping {enable, stack, strict_route} or false");
  const en = t.enable ?? true, stack = t.stack ?? "mixed", strict = t.strict_route ?? true;
  if (typeof en !== "boolean" || typeof strict !== "boolean") die("tun.enable / tun.strict_route must be true or false");
  if (!TUN_STACKS.includes(stack)) die(`tun.stack must be one of ${TUN_STACKS.join("/")}`);
  const out = [TUN_NOTE, "tun:", "  enable: " + (en ? "true" : "false")];
  if (en) out.push(`  stack: ${stack}`, "  auto-route: true", "  auto-detect-interface: true", "  strict-route: " + (strict ? "true" : "false"),
    "  dns-hijack:", "  - any:53", "  - tcp://any:53");
  return { lines: out, enable: en, hijack: en };
}

// Returns {text, model}. text keeps ${PLACEHOLDERS}; model is a structured view for invariant checks.
export function build(a, bundle = BUNDLE) {
  a = structuredClone(a); a.modules = a.modules || {}; a.modules.base = true;
  const known = new Set(bundle.modules.map((m) => m.id));
  for (const k of Object.keys(a.modules)) if (!known.has(k)) die(`answers.modules.${k}: no module ${k}`);
  const mods = bundle.modules.filter((m) => (a.modules[m.id] ?? m.default_enabled ?? false) || m.required);
  const on = new Set(mods.map((m) => m.id));
  const G = { ...a.group_names };
  const pools = {}; for (const p of a.pools || []) pools[p.key] = p;
  const res = a.residential || {};
  const useRes = on.has("ai") && (res.enabled ?? true);
  if (on.has("ai") && !useRes) die("module ai needs residential.enabled: true (AI must never use airports)");
  const names = { ...G };
  for (const [k, p] of Object.entries(pools)) names["pool:" + k] = p.name;
  for (const [k, pk] of Object.entries(a.aliases || {})) { if (!(pk in pools)) die(`aliases.${k}: unknown pool ${pk}`); names[k] = pools[pk].name; }
  names.dns_group = useRes ? G.residential : G.proxy;
  if (!on.has("chatgpt")) names.chatgpt = names.dns_group;
  const opt = (x) => {
    if (SPECIAL.has(x)) return x;
    if (x === "residential") return useRes ? G.residential : null;
    if (x === "manual") return G.manual;
    if (x in pools) return pools[x].name;
    die(`category option '${x}' is not a pool key / residential / manual / DIRECT / REJECT`);
  };
  const sub = (line) => line.replace(/\{\{([a-z_:]+)\}\}/g, (_, k) => { if (!(k in names)) die(`placeholder {{${k}}} has no group_names/aliases entry`); return names[k]; });
  const model = { groups: [], proxies: [], rules: [], nameservers: [], relays: [], useRes, on: [...on] };

  const baseLines = bundle.base.replace(/\n$/, "").split("\n");
  const out = ["# goglobal-proxy-routing · generated by scripts/build_profile.py from answers.yaml + modules/ (" + mods.map((m) => m.id).join(", ") + ")",
    "# Hard rules: AI/LinkedIn/payments only via the residential group; ChatGPT via its dedicated VPS; DNS no fallback.", ...baseLines.map(sub)];
  for (const l of baseLines.map(sub)) { const m = l.match(/^\s+-\s+((https|tls|quic):\/\/.+)$/); if (m && /#/.test(m[1])) model.nameservers.push(m[1]); }
  const tun = tunLines(a); out.push(...tun.lines); model.tun = { enable: tun.enable, hijack: tun.hijack };
  out.push("proxies:");
  for (const n of a.nodes || []) { out.push(...nodeLines(n)); model.proxies.push({ name: n.name, type: n.protocol === "vless-reality" ? "vless" : n.protocol, env: n.env, role: n.role }); }
  const relays = (a.nodes || []).filter((n) => n.role === "residential_relay").map((n) => n.name);
  model.relays = relays;
  const chains = [];
  if (useRes) {
    const P = res.env || "RESIDENTIAL_SOCKS5";
    for (const c of res.chains || []) {
      out.push(`- name: ${q(c.name)}`, `  type: ${res.type || "socks5"}`, `  server: \${${P}_HOST}`, `  port: \${${P}_PORT}`,
        `  username: \${${P}_USER}`, `  password: \${${P}_PASS}`, "  udp: false", `  dialer-proxy: ${q(c.via)}`);
      chains.push(c.name); model.proxies.push({ name: c.name, type: res.type || "socks5", env: P, residential: true, via: c.via });
    }
    if (!chains.length && !relays.length) die("residential: need at least one chain or a residential_relay node");
  }
  const providers = (a.airports || []).map((x) => x.name);
  for (const ap of a.airports || []) if (ap.region && ap.region !== "auto" && !(ap.region in REGIONS)) die(`airport ${ap.name}: region must be auto or one of ${Object.keys(REGIONS).join("/")}`);
  const shared = new Set((a.airports || []).filter((x) => x.shared).map((x) => x.name));
  model.shared = [...shared];
  const chatgptNode = (a.nodes || []).find((n) => n.role === "chatgpt")?.name;
  out.push("proxy-groups:");
  const grp = (g) => model.groups.push(g);
  const sel = (key, opts, comment) => {
    const o = opts.map(opt).filter(Boolean);
    if (!o.length) die(`category ${key}: no usable options`);
    grp({ name: G[key], type: "select", proxies: o });
    return [`# ${comment}`, `- name: ${q(G[key])}`, "  type: select", "  proxies:", ...o.map((x) => `  - ${q(x)}`)];
  };
  const title = Object.fromEntries(mods.map((m) => [m.id, m.title || m.id]));
  const cat = a.categories;
  out.push(...sel("proxy", cat.proxy, "总开关 / 漏网之鱼：一般国外网站"));
  if (useRes) {
    out.push(BEGIN_G, "# Every AI/LLM service and its dependent domains -> this group. Explicit lines only; never url-test/fallback/airport auto.",
      "# " + title.ai + "（只放落地同一个静态住宅 IP 的线路）", `- name: ${q(G.residential)}`, "  type: select", "  proxies:",
      ...[...chains, ...relays].map((x) => `  - ${q(x)}`), END_G);
    grp({ name: G.residential, type: "select", proxies: [...chains, ...relays] });
  }
  if (on.has("chatgpt")) {
    if (!chatgptNode) die("module chatgpt needs a node with role: chatgpt");
    // v2026.10.17.4: fallback, not select — dedicated node first, reviewed airport backup only while the node fails its check
    out.push("# " + title.chatgpt, `- name: ${q(G.chatgpt)}`, "  type: fallback", "  proxies:", `  - ${q(chatgptNode)}`, `  - ${q(G.chatgpt_backup)}`,
      `  url: ${CHATGPT_CHECK_URL}`, "  interval: 120", "  lazy: false");
    grp({ name: G.chatgpt, type: "fallback", proxies: [chatgptNode, G.chatgpt_backup] });
  }
  if (on.has("ai")) out.push(...sel("google", cat.google, "Google 全家桶（不含 YouTube）：默认与 Gemini 同一住宅身份"));
  for (const [mid, key] of GROUP_MODULES) {
    if (!on.has(mid)) continue;
    if (!(key in G) || !(key in cat)) die(`module ${mid} needs group_names.${key} and categories.${key} in answers.yaml`);
    out.push(...sel(key, cat[key], title[mid]));
  }
  out.push("# 手动：全部机场节点 + 自建节点", `- name: ${q(G.manual)}`, "  type: select");
  const gen = (a.nodes || []).filter((n) => n.role === "chatgpt" || n.role === "general").map((n) => n.name);
  const manual = { name: G.manual, type: "select", proxies: [...gen], use: providers.length ? providers : null };
  if (gen.length) out.push("  proxies:", ...gen.map((x) => `  - ${q(x)}`));
  if (providers.length) out.push("  use:", ...providers.map((p) => `  - ${q(p)}`), `  exclude-filter: ${q(JUNK)}`);
  else if (!gen.length) { out.push("  proxies:", "  - DIRECT"); manual.proxies = ["DIRECT"]; }
  grp(manual);
  out.push("# ---- 底层池（hidden，放最后；规则和上面各组引用它们）----");
  const hidden = a.hide_pools ?? true;
  const hid = hidden ? ["  hidden: true"] : [];
  for (const p of Object.values(pools)) {
    const type = p.type || "url-test", interval = p.interval ?? 300;
    out.push(`- name: ${q(p.name)}`, `  type: ${type}`, ...hid, providers.length ? "  use: [" + providers.join(", ") + "]" : "  proxies: [DIRECT]");
    if (p.filter) out.push(`  filter: ${q(p.filter)}`);
    if (p.exclude) out.push(`  exclude-filter: ${q(p.exclude)}`);
    out.push("  url: https://www.gstatic.com/generate_204", `  interval: ${interval}`);
    if (type === "url-test") out.push(`  tolerance: ${p.tolerance ?? 50}`);
    out.push(interval >= 600 ? "  lazy: true" : "  lazy: false");
    grp({ name: p.name, type, use: providers.length ? providers : null, proxies: providers.length ? [] : ["DIRECT"], filter: p.filter || "", exclude: p.exclude || "", hidden });
  }
  if (on.has("chatgpt")) {
    const cb = a.chatgpt_backup || {};
    const bu = (cb.use && cb.use.length ? cb.use : providers).filter((p) => !shared.has(p)); // shared/free airports never back up ChatGPT
    const filter = cb.filter ?? "新加坡|日本|美国|台湾", exclude = cb.exclude ?? JUNK + "|家宽|住宅|香港";
    out.push(`- name: ${q(G.chatgpt_backup)}`, "  type: fallback", ...hid, bu.length ? "  use: [" + bu.join(", ") + "]" : "  proxies: [REJECT]");
    out.push(`  filter: ${q(filter)}`, `  exclude-filter: ${q(exclude)}`, "  url: https://www.gstatic.com/generate_204", "  interval: 600", "  lazy: true");
    grp({ name: G.chatgpt_backup, type: "fallback", use: bu.length ? bu : null, proxies: bu.length ? [] : ["REJECT"], filter, exclude, hidden });
  }
  // every group: an empty group rejects instead of mihomo's default COMPATIBLE (= DIRECT). mihomo >= v1.19.27.
  {
    const gi = out.indexOf("proxy-groups:");
    const tail = out.splice(gi).flatMap((l) => (l.startsWith("  type: ") ? [l, "  empty-fallback: REJECT"] : [l]));
    out.push(...tail);
  }
  out.push("rules:");
  const rp = {};
  for (const m of mods) Object.assign(rp, m.rule_providers || {});
  const ruleLines = () => out.filter((l) => l.startsWith("- "));
  for (const slot of SLOTS) {
    const lines = [];
    const smods = [...mods].sort((x, y) => ((x.slot_priority || {})[slot] ?? 50) - ((y.slot_priority || {})[slot] ?? 50)); // stable
    for (const m of smods) for (const r of (m.rules || {})[slot] || []) lines.push(sub(r));
    for (const r of ((a.custom_rules || {})[slot]) || []) lines.push(sub(r));
    for (const r of lines) { out.push(`- ${r}`); model.rules.push(r); }
    if (slot === "ai" && useRes && bundle.catalog) {
      const blk = buildRules(bundle.catalog, G.residential, { openai: names.chatgpt }, ruleLines());
      out.push(...blk);
      for (const l of blk) if (l.startsWith("- ")) model.rules.push(l.slice(2));
      Object.assign(rp, bundle.catalog.rule_providers || {});
    }
  }
  out.push("rule-providers:");
  const mirror = a.rule_provider_mirror; // e.g. https://<cfg-hub host>/rp/ — pinned last-known-good copies served by worker.js
  if (mirror && !/^https:\/\/[^/\s]+\/(?:[^\s]*\/)?$/.test(String(mirror))) throw new BuildError("rule_provider_mirror must be an https URL ending with /");
  for (const [name, spec0] of Object.entries(rp)) {
    const spec = mirror && spec0.url ? { ...spec0, url: `${mirror}${name}.${RP_EXT[String(spec0.format || "yaml")] || "yaml"}` } : spec0;
    out.push(`  ${q(name)}:`);
    for (const [k, v] of Object.entries(spec)) out.push(`    ${k}: ${Number.isInteger(v) ? v : q(v)}`);
  }
  out.push("proxy-providers:");
  for (const ap of a.airports || []) {
    out.push(`  ${q(ap.name)}:`, "    type: http", `    url: \${${ap.env}}`, `    interval: ${ap.interval ?? 86400}`,
      `    path: ${ap.path || "./providers/" + ap.env.toLowerCase() + ".yaml"}`);
    if (ap.download_via === "residential" && useRes) out.push(`    proxy: ${q(G.residential)}`);
    out.push("    header:", "      User-Agent:", `      - ${q(ap.user_agent ?? "clash.meta")}`);
    const pfx = (REGIONS[ap.region] || "") + (ap.prefix || "");
    if (pfx) out.push("    override:", `      additional-prefix: ${q(pfx)}`);
    out.push("    health-check:", "      enable: true", "      url: https://www.gstatic.com/generate_204", "      interval: 600", "      lazy: true");
  }
  if (!(a.airports || []).length) out[out.length - 1] = "proxy-providers: {}";
  return { text: out.join("\n") + "\n", model };
}

// render_profile.render(): ${NAME} / ${NAME:-default}; JSON-quote values that need it unless inside quotes/comment.
const PH = /\$\{([A-Z0-9_]+)(?::-([^}]*))?\}/g;
const SAFE = /^[A-Za-z0-9._~/:@+=\-]*$/;
export function render(text, vals) {
  const missing = new Set();
  const lines = text.split(/(?<=\n)/);
  const out = lines.map((line) => line.replace(PH, (m0, name, def, off) => {
    let v = vals[name];
    if (v === undefined || v === null || v === "") { if (def === undefined) { missing.add(name); return m0; } v = def; }
    v = String(v);
    const before = line.slice(0, off);
    const inQuotes = (before.split("'").length - 1) % 2 === 1 || (before.split('"').length - 1) % 2 === 1;
    const inComment = before.includes("#") && !inQuotes && before.trimStart().startsWith("#");
    if (inQuotes || inComment || SAFE.test(v)) return v;
    return JSON.stringify(v);
  }));
  return { text: out.join(""), missing: [...missing].sort() };
}

// ---- invariants (port of check_invariants.py essentials; FAIL blocks save/serve) ----
const AUTO = new Set(["url-test", "fallback", "load-balance"]);
function matchHost(kind, val, host) {
  host = host.toLowerCase(); val = val.toLowerCase();
  if (kind === "DOMAIN") return host === val;
  if (kind === "DOMAIN-SUFFIX") return host === val || host.endsWith("." + val);
  if (kind === "DOMAIN-KEYWORD") return host.includes(val);
  return false;
}
function firstMatch(rules, host) {
  for (let i = 0; i < rules.length; i++) {
    const p = rules[i].split(",").map((x) => x.trim()); const t = p[0].toUpperCase();
    if (t === "MATCH") return { index: i, target: p[1] };
    if (["DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"].includes(t) && p.length >= 3 && matchHost(t, p[1], host)) return { index: i, target: p[2] };
  }
  return { index: null, target: null };
}
function reachAll(groups, name, path = [], acc = new Set()) {
  if (path.includes(name) || !groups[name]) return acc;
  acc.add(name); for (const m of groups[name].proxies || []) reachAll(groups, m, [...path, name], acc); return acc;
}
// Platform / exit-region check (mirror of scripts/platform_regions.py; table = references/platform-regions.yaml).
const PR_EXIT = /([^\s·|/\\→>]*?)\s*(?:出口|落地)/;
const PR_ENTRY = /[^\s·|/\\→>]*?(?:中转|入口|转发)|\b(?:relay|via|entry)\b[^\s·|]*/gi;
const prEsc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
export function prCountries(text, R, node = false) {
  if (!text) return new Set();
  let s = String(text);
  if (node) { const m = PR_EXIT.exec(s); s = m && m[1] ? m[1] : s.replace(PR_ENTRY, " "); }
  s = s.toLowerCase(); const found = new Set();
  for (const [cc, t] of Object.entries(R.country_tokens || {})) {
    const names = (t.names || []).map((n) => String(n).toLowerCase()); const codes = (t.codes || []).map((c) => String(c).toLowerCase());
    const rx = codes.length ? new RegExp("(?<![a-z])(" + codes.map(prEsc).join("|") + ")(?![a-z])") : null;
    if (names.some((n) => s.includes(n)) || (rx && rx.test(s))) found.add(cc);
  }
  return found;
}
export function prDisallow(key, R) {
  const g = (R.groups || {})[key] || {};
  return [new Set([...(R.baseline_disallow || []), ...(g.disallow || [])]), g.severity || "warn"];
}
export function prHard(key, R) { return new Set((((R.groups || {})[key]) || {}).fail_disallow || []); }
export function platformRegionsCheck(groups, G, R, known = new Set()) {
  const fails = [], warns = [], seen = new Set();
  const SPEC = new Set(["DIRECT", "REJECT", "REJECT-DROP", "PASS"]);
  const reachP = (name, path = [], acc = new Set()) => { if (path.includes(name) || !groups[name]) return acc; acc.add(name); for (const m of groups[name].proxies || []) reachP(m, [...path, name], acc); return acc; };
  const leaves = (name, path = [], acc = new Set()) => {
    if (path.includes(name)) return acc;
    if (groups[name]) { for (const m of groups[name].proxies || []) leaves(m, [...path, name], acc); } else if (!SPEC.has(name)) acc.add(name);
    return acc;
  };
  for (const key of Object.keys(R.groups || {})) {
    const top = G[key]; if (!top || !groups[top]) continue;
    const [bad, sev] = prDisallow(key, R); const hard = prHard(key, R);
    const sinkFor = (hit) => (sev === "fail" || hit.some((c) => hard.has(c)) ? fails : warns);
    for (const gname of [...reachP(top)].sort()) {
      const g = groups[gname]; if (!(g.use && g.use.length)) continue;
      if (!g.filter) { if (sev === "fail" || hard.size) fails.push(`platform-regions: '${top}' can reach unfiltered airport pool '${gname}' (may exit in ${[...bad].sort().join("/")})`); continue; }
      const ex = prCountries(g.exclude || "", R);
      const hit = [...prCountries(g.filter, R)].filter((c) => !ex.has(c) && bad.has(c)).sort();
      if (!hit.length || seen.has(gname + "|" + hit.join())) continue;
      seen.add(gname + "|" + hit.join());
      sinkFor(hit).push(`platform-regions: '${top}' can reach pool '${gname}' that exits in ${hit.join("/")} — refused/blocked there (references/platform-regions.md)`);
    }
    for (const n of [...leaves(top)].sort()) {
      if (known.has(n)) continue;
      const hit = [...prCountries(n, R, true)].filter((c) => bad.has(c)).sort();
      if (hit.length) sinkFor(hit).push(`platform-regions: '${top}' option '${n}' looks like a ${hit.join("/")} exit — refused/blocked there (references/platform-regions.md)`);
    }
  }
  return [fails, warns];
}
export function checkInvariants(model, a, vals, bundle = BUNDLE) {
  const fails = [], warns = [];
  const G = a.group_names || {}; const RES = G.residential; let CHAT = G.chatgpt; const BACKUP = G.chatgpt_backup;
  const groups = Object.fromEntries(model.groups.map((g) => [g.name, g]));
  const proxies = Object.fromEntries(model.proxies.map((p) => [p.name, p]));
  const rules = model.rules;
  const forbidden = (a.constraints || {}).tiktok_forbidden_filters || ["香港"];
  const hasRes = RES in groups;
  if (!(CHAT in groups)) CHAT = RES;
  const resHost = vals[((a.residential || {}).env || "RESIDENTIAL_SOCKS5") + "_HOST"];
  const relays = new Set(model.relays);
  const kinds = (name, path = []) => {
    if (SPECIAL.has(name)) return [[name, name]];
    if (path.includes(name)) return [];
    const g = groups[name];
    if (!g) return proxies[name] ? [["NODE", name]] : [["MISSING", name]];
    const out = [];
    if (AUTO.has(g.type)) out.push(["AUTO", name]);
    if (g.use && g.use.length) out.push(["PROVIDER", name]);
    for (const m of g.proxies || []) out.push(...kinds(m, [...path, name]));
    return out;
  };
  if (!model.tun || !model.tun.enable) warns.push("tun.enable is not true — turn TUN on in the client (System Proxy alone lets apps that ignore proxy settings bypass the rules)");
  else if (!model.tun.hijack) fails.push("tun enabled without dns-hijack any:53");
  if (!hasRes) warns.push(`residential group '${RES}' not in profile — AI/LinkedIn/payment hard rules not enforced`);
  else {
    for (const [k, n] of kinds(RES)) {
      if (k === "NODE") {
        const p = proxies[n];
        const ok = relays.has(n) || (p && (p.type === "socks5" || p.type === "http") && String(vals[p.env + "_HOST"]) === String(resHost));
        if (!ok) fails.push(`${RES}: option '${n}' does not exit at the residential IP`);
      } else fails.push(`${RES}: reaches ${k} '${n}' (only explicit residential lines allowed)`);
    }
  }
  const target = (r) => { const p = r.split(","); return p[0] === "MATCH" ? p[1] : (p.length > 2 ? p[2] : null); };
  const firstBroad = (() => { const i = rules.findIndex((r) => /^(RULE-SET,routing-cn-domain|GEOIP,CN|RULE-SET,routing-cn-ip,DIRECT$|MATCH)/.test(r)); return i < 0 ? rules.length : i; })();
  if (hasRes) {
    rules.forEach((r, i) => {
      if (r.startsWith("AND,")) return;
      const low = r.toLowerCase(); const dom = low.includes(",") ? low.split(",")[1] : "";
      const isLi = dom.includes("linkedin") || dom === "licdn.com" || dom === "lnkd.in";
      const isCl = r.startsWith("RULE-SET,claude,") || ["anthropic.com", "claude.ai", "claude.com", "clau.de"].includes(dom);
      const isPay = ["rg-paypal", "rg-stripe", "wise.com", "payoneer.com", "airwallex.com", "mercury.com"].includes(dom);
      if (isLi || isCl || isPay) {
        if (target(r) !== RES) fails.push(`rule ${i} '${r}' targets '${target(r)}', expected '${RES}'`);
        if ((isLi || isCl) && i > firstBroad) fails.push(`rule ${i} '${r}' is after broad rule #${firstBroad}`);
      }
    });
    if (!rules.some((r) => r.includes("linkedin.com"))) fails.push("no LinkedIn rule");
    const oa = rules.findIndex((r) => r.startsWith("RULE-SET,openai,")), st = rules.findIndex((r) => r.startsWith("RULE-SET,rg-stripe,"));
    if (oa >= 0 && (st < 0 || st > oa)) fails.push("RULE-SET,rg-stripe must come before RULE-SET,openai");
    if (!model.nameservers.length) fails.push("no DoH nameserver routed via a group");
    for (const ns of model.nameservers) { const g = ns.split("#")[1]; if (g !== RES) fails.push(`dns.nameserver '${ns}' must go via '${RES}'`); }
  }
  const sharedSet = new Set(model.shared || []);
  for (const top of [RES, CHAT]) if (top && groups[top]) for (const gname of reachAll(groups, top)) {
    const bad = (groups[gname].use || []).filter((p) => sharedSet.has(p));
    if (bad.length) fails.push(`'${gname}' (reachable from '${top}') uses shared/free airport ${bad.join(", ")}`);
  }
  const ob = groups[BACKUP];
  if (ob && !String(ob.exclude || "").includes("香港")) fails.push(`${BACKUP} does not exclude 香港`);
  if (CHAT !== RES && groups[CHAT]) { // the ChatGPT group never reaches DIRECT or the residential group
    const cr = reachAll(groups, CHAT);
    if (cr.has(RES)) fails.push(`'${CHAT}' can reach the residential group '${RES}'`);
    for (const gname of cr) if ((groups[gname].proxies || []).includes("DIRECT")) fails.push(`'${gname}' (reachable from '${CHAT}') lists DIRECT`);
  }
  const tt = new Set(rules.filter((r) => r.startsWith("RULE-SET,rg-tiktok,") || /^DOMAIN-SUFFIX,(tiktok\.com|tiktokv\.com|capcut\.com),/.test(r)).map(target));
  const reach = (name, path = [], acc = new Set()) => { if (path.includes(name) || !groups[name]) return acc; acc.add(name); for (const m of groups[name].proxies || []) reach(m, [...path, name], acc); return acc; };
  for (const t of tt) for (const gname of reach(t)) {
    const g = groups[gname]; if (!(g.use && g.use.length)) continue;
    const f = String(g.filter || "");
    if (!f) fails.push(`TikTok can reach '${gname}' (unfiltered airport pool)`);
    for (const tok of forbidden) if (f.includes(tok) || gname.includes(tok)) fails.push(`TikTok can reach '${gname}' (filter '${f}' contains forbidden '${tok}')`);
  }
  if (bundle.regions) {
    const known = new Set([...relays, ...(((a.residential || {}).chains) || []).map((c) => c.name),
      ...model.proxies.filter((p) => (p.type === "socks5" || p.type === "http") && String(vals[p.env + "_HOST"]) === String(resHost)).map((p) => p.name)]);
    const [pf, pw] = platformRegionsCheck(groups, G, bundle.regions, known); fails.push(...pf); warns.push(...pw);
    const forbid = new Set([G.crypto, hasRes ? RES : null, hasRes ? CHAT : null].filter(Boolean));
    for (const h of ((bundle.regions.not_routed || {}).hosts || [])) {
      const m = firstMatch(rules, h);
      if (forbid.has(m.target)) fails.push(`not-routed host ${h} first-matches rule #${m.index} -> '${m.target}' (exchanges / prediction markets / CN-excluding frontends stay on the default proxy)`);
    }
  }
  if (hasRes && bundle.catalog) {
    const ded = { openai: CHAT };
    for (const svc of bundle.catalog.services) {
      const allowed = svc.exit === "residential" ? RES : ded[svc.exit.split(":")[1]];
      const probes = svc.probe ? svc.probe : [...(svc.domain || []), ...(svc.domain_suffix || [])];
      for (const h of probes) {
        const m = firstMatch(rules, h);
        if (m.target !== allowed) { fails.push(`AI ${svc.id}: ${h} -> '${m.target}' (rule #${m.index}), expected '${allowed}'`); continue; }
        const ks = new Set(kinds(allowed).map((x) => x[0]));
        const bad = ["AUTO", "PROVIDER", "DIRECT", "MISSING"].filter((k) => ks.has(k));
        if (bad.length) (svc.allow_backup && !ks.has("DIRECT") ? warns : fails).push(`AI ${svc.id}: ${h} -> '${allowed}' can reach ${bad.join("/")}`);
      }
    }
  }
  return { ok: fails.length === 0, fails, warns };
}

// Convenience: build + render + check.
export function renderProfile(answers, vals, bundle = BUNDLE) {
  const { text, model } = build(answers, bundle);
  const r = render(text, vals || {});
  const report = checkInvariants(model, answers, vals || {}, bundle);
  if (r.missing.length) { report.ok = false; report.fails.unshift("unresolved placeholders: " + r.missing.join(", ")); }
  // light structure check
  for (const k of ["proxies:", "proxy-groups:", "rules:", "dns:"]) if (!r.text.includes("\n" + k)) { report.ok = false; report.fails.push(`missing top-level ${k}`); }
  return { yaml: r.text, template: text, report };
}
