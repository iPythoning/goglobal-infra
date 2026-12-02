// cfg-hub — remote mihomo/FlClash subscription built from answers + own nodes (goglobal-proxy-routing layout).
// KV (binding CFG): everything keyed by tenant id → multi-tenant ready.
//   tok:sub:<sha256(token)>  -> tenant      tok:adm:<sha256(token)> -> tenant
//   t:<tid>:auth  {salt, iter, hash, api}   (PBKDF2-SHA256 admin password, sha256 of API bearer token)
//   t:<tid>:cur   {version, at, note, answers, secrets_enc}   t:<tid>:v:<id> same, id = Date.now() (last 20, listed via KV metadata)
//   t:<tid>:uinfo cached subscription-userinfo (1h)          lock:<tid>:<ip> login lockout after repeated failures (15 min)
// Rate limits: 10 failed logins/bearer attempts per tenant+IP per 15 min, counted in the Guard Durable Object (binding GUARD).
// KV is eventually consistent (edge reads may lag up to ~60 s), so a save shows up on /sub within about a minute;
// version ids are timestamps so concurrent or quick successive saves never overwrite each other.
// Secrets (subscription URLs, node credentials) are AES-GCM encrypted with the ENC_KEY Worker secret.
// Worker secrets: ENC_KEY (base64 32 bytes), SESSION_KEY (random string).
// /rp/<name>.<ext>: pinned last-known-good mirror of the public rule-providers (see the RP section below).
import { renderProfile, build, BuildError, REGIONS, RP_EXT } from "./builder.js";
import { BUNDLE } from "./bundle.js";

const enc = new TextEncoder(), dec = new TextDecoder();
const NF = () => new Response("Not Found", { status: 404, headers: { "content-type": "text/plain", "cache-control": "no-store" } });
const J = (o, s = 200, h = {}) => new Response(JSON.stringify(o, null, 2), { status: s, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...h } });
const b64 = (u8) => btoa(String.fromCharCode(...new Uint8Array(u8)));
const ub64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const hex = (buf) => [...new Uint8Array(buf)].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha256 = async (s) => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
function teq(a, b) { // constant-time compare of equal-length strings
  const A = enc.encode(String(a)), B = enc.encode(String(b));
  if (A.length !== B.length) { crypto.subtle.timingSafeEqual?.(A, A); return false; }
  return crypto.subtle.timingSafeEqual ? crypto.subtle.timingSafeEqual(A, B) : A.every((x, i) => x === B[i]);
}
async function aesKey(env) { return crypto.subtle.importKey("raw", ub64(env.ENC_KEY), "AES-GCM", false, ["encrypt", "decrypt"]); }
async function encrypt(env, obj) { const iv = crypto.getRandomValues(new Uint8Array(12)); const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, await aesKey(env), enc.encode(JSON.stringify(obj))); return { iv: b64(iv), ct: b64(ct) }; }
async function decrypt(env, box) { if (!box) return {}; const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: ub64(box.iv) }, await aesKey(env), ub64(box.ct)); return JSON.parse(dec.decode(pt)); }
async function pbkdf2(pw, salt, iter) { const k = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveBits"]); return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: ub64(salt), iterations: iter }, k, 256)); }
async function hmac(env, msg) { const k = await crypto.subtle.importKey("raw", enc.encode(env.SESSION_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return hex(await crypto.subtle.sign("HMAC", k, enc.encode(msg))); }

const kv = (env) => env.CFG;
const getJ = async (env, k) => { const v = await kv(env).get(k); return v ? JSON.parse(v) : null; };
const putJ = (env, k, v, opt) => kv(env).put(k, JSON.stringify(v), opt);

// Failed-auth limiter: a Durable Object per tenant+IP (strongly consistent) counts failures; 10 failures in 15 min → 429
// until the window ends. Fallback when the GUARD binding is missing: KV lock (eventually consistent).
const FAIL_MAX = 10, FAIL_WINDOW = 900;
export class Guard {
  constructor(ctx) { this.ctx = ctx; }
  async fetch(req) {
    const op = new URL(req.url).pathname, now = Date.now();
    let st = (await this.ctx.storage.get("s")) || { n: 0, reset: now + FAIL_WINDOW * 1000 };
    if (now > st.reset) st = { n: 0, reset: now + FAIL_WINDOW * 1000 };
    if (op === "/hit") { st.n++; await this.ctx.storage.put("s", st); }
    return new Response(JSON.stringify({ n: st.n, locked: st.n >= FAIL_MAX }));
  }
}
async function guard(env, tid, ip, op) {
  if (!env.GUARD) return null;
  for (let i = 0; i < 2; i++) {
    try { const stub = env.GUARD.get(env.GUARD.idFromName(`${tid}:${ip}`)); return await (await stub.fetch(`https://guard/${op}`)).json(); }
    catch (e) { console.log("guard error", String(e)); }
  }
  return null; // fall back to the KV lock
}
async function locked(env, tid, ip) {
  const g = await guard(env, tid, ip, "check");
  if (g) return g.locked;
  return (await kv(env).get(`lock:${tid}:${ip}`)) !== null;
}
async function failHit(env, tid, ip) {
  const g = await guard(env, tid, ip, "hit");
  if (!g) await kv(env).put(`lock:${tid}:${ip}`, "1", { expirationTtl: FAIL_WINDOW });
}

async function loadState(env, tid) {
  const cur = await getJ(env, `t:${tid}:cur`);
  if (!cur) return null;
  return { ...cur, secrets: await decrypt(env, cur.secrets_enc) };
}
async function listVersions(env, tid) {
  const out = []; let cursor;
  do { const r = await kv(env).list({ prefix: `t:${tid}:v:`, cursor }); for (const k of r.keys) out.push({ n: Number(k.name.split(":").pop()), ...(k.metadata || {}) }); cursor = r.list_complete ? null : r.cursor; } while (cursor);
  return out.sort((a, b) => b.n - a.n);
}
async function saveState(env, tid, answers, secrets, note) {
  const n = Date.now();
  const rec = { version: n, at: new Date(n).toISOString(), note: String(note || "").slice(0, 200), answers, secrets_enc: await encrypt(env, secrets) };
  await kv(env).put(`t:${tid}:v:${n}`, JSON.stringify(rec), { metadata: { at: rec.at, note: rec.note } });
  await putJ(env, `t:${tid}:cur`, rec);
  const vers = await listVersions(env, tid);
  for (const old of vers.filter((v) => v.n !== n).slice(19)) await kv(env).delete(`t:${tid}:v:${old.n}`);
  await kv(env).delete(`t:${tid}:uinfo`);
  return n;
}
function tryRender(answers, secrets) {
  try { return renderProfile(answers, secrets); }
  catch (e) { if (e instanceof BuildError) return { yaml: "", report: { ok: false, fails: ["build: " + e.message], warns: [] } }; throw e; }
}
function validateShape(answers, secrets) {
  const errs = [];
  if (!answers || typeof answers !== "object") errs.push("answers must be an object");
  else for (const k of ["group_names", "categories", "pools"]) if (!answers[k]) errs.push(`answers.${k} missing`);
  if (!secrets || typeof secrets !== "object" || Array.isArray(secrets)) errs.push("secrets must be an object of KEY: value");
  else for (const [k, v] of Object.entries(secrets)) { if (!/^[A-Z0-9_]+$/.test(k)) errs.push(`bad secret key ${k}`); if (/[\r\n]/.test(String(v))) errs.push(`secret ${k} contains a newline`); }
  return errs;
}

async function userinfo(env, ctx, tid, st) {
  const sub = (st.answers.subscription || {});
  if (!sub.userinfo_from) return null;
  const cached = await kv(env).get(`t:${tid}:uinfo`);
  if (cached !== null) return cached || null;
  const ap = (st.answers.airports || []).find((x) => x.env === sub.userinfo_from);
  const url = st.secrets[sub.userinfo_from];
  if (!url) return null;
  const job = (async () => {
    let v = "";
    try {
      const ac = new AbortController(); const t = setTimeout(() => ac.abort(), 4000);
      const r = await fetch(url, { headers: { "user-agent": (ap && ap.user_agent) || "clash.meta" }, signal: ac.signal });
      clearTimeout(t); v = r.headers.get("subscription-userinfo") || ""; r.body?.cancel();
    } catch (e) { v = ""; }
    await kv(env).put(`t:${tid}:uinfo`, v, { expirationTtl: v ? 3600 : 1800 });
    return v || null;
  })();
  return job; // first request waits (≤4 s); later ones hit the cache
}

async function serveSub(req, env, ctx, tid) {
  const st = await loadState(env, tid);
  if (!st) return NF();
  const out = tryRender(st.answers, st.secrets);
  if (!out.report.ok) { console.log("render blocked by invariants", tid, out.report.fails.slice(0, 3)); return new Response("", { status: 503 }); }
  const sub = st.answers.subscription || {};
  const h = { "content-type": "text/yaml; charset=utf-8", "cache-control": "no-store", "profile-update-interval": String(sub.update_interval_hours || 6),
    "content-disposition": `attachment; filename*=UTF-8''${encodeURIComponent(sub.filename || "cfg-hub.yaml")}` };
  const ui = await userinfo(env, ctx, tid, st);
  if (ui) h["subscription-userinfo"] = ui;
  return new Response(req.method === "HEAD" ? null : out.yaml, { headers: h });
}

async function authAdmin(req, env, tid, tok) {
  const ip = req.headers.get("cf-connecting-ip") || "0";
  const auth = await getJ(env, `t:${tid}:auth`);
  if (!auth) return { ok: false, status: 404 };
  const bearer = (req.headers.get("authorization") || "").match(/^Bearer\s+(\S+)$/);
  if (bearer) {
    if (await locked(env, tid, ip)) return { ok: false, status: 429 };
    if (teq(await sha256(bearer[1]), auth.api)) return { ok: true, via: "bearer" };
    await failHit(env, tid, ip); return { ok: false, status: 401 };
  }
  const c = (req.headers.get("cookie") || "").match(/(?:^|;\s*)s=([^;]+)/);
  if (c) {
    const [t2, exp, sig] = decodeURIComponent(c[1]).split(".");
    if (t2 === tid && Number(exp) > Date.now() / 1000 && teq(sig, await hmac(env, `${tid}.${exp}.${tok}`))) return { ok: true, via: "cookie" };
  }
  return { ok: false, status: 401 };
}

async function admin(req, env, ctx, tid, tok, rest) {
  const base = `/admin/${tok}`;
  if (rest === "" || rest === "/") return new Response(ADMIN_HTML.replaceAll("__BASE__", base).replace("__REGION_OPTS__", ["auto", ...Object.keys(REGIONS)].map((r) => `<option>${r}</option>`).join("")), { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "content-security-policy": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'" } });
  if (rest === "/login" && req.method === "POST") {
    const ip = req.headers.get("cf-connecting-ip") || "0";
    if (await locked(env, tid, ip)) return J({ error: "too many attempts, wait 15 minutes" }, 429);
    const auth = await getJ(env, `t:${tid}:auth`);
    let body = {}; try { body = await req.json(); } catch {}
    const ok = auth && teq(await pbkdf2(String(body.password || ""), auth.salt, auth.iter), auth.hash);
    if (!ok) { await failHit(env, tid, ip); return J({ error: "wrong password" }, 401); }
    const exp = Math.floor(Date.now() / 1000) + 12 * 3600;
    const v = encodeURIComponent(`${tid}.${exp}.${await hmac(env, `${tid}.${exp}.${tok}`)}`);
    return J({ ok: true }, 200, { "set-cookie": `s=${v}; Path=${base}; HttpOnly; Secure; SameSite=Strict; Max-Age=43200` });
  }
  if (rest === "/logout") return J({ ok: true }, 200, { "set-cookie": `s=; Path=${base}; HttpOnly; Secure; SameSite=Strict; Max-Age=0` });
  if (!rest.startsWith("/api/")) return NF();
  const a = await authAdmin(req, env, tid, tok);
  if (!a.ok) return a.status === 404 ? NF() : J({ error: a.status === 429 ? "rate limited" : "unauthorized" }, a.status);
  if (a.via === "cookie" && req.method !== "GET" && req.headers.get("x-requested-with") !== "cfg-hub") return J({ error: "csrf" }, 403);
  const p = rest.slice(4);
  const st = await loadState(env, tid);
  const body = req.method === "GET" ? {} : await req.json().catch(() => ({}));
  if (p === "/state" && req.method === "GET") return J({ version: st?.version || 0, at: st?.at, note: st?.note, answers: st?.answers || BUNDLE.exampleAnswers, secrets: st?.secrets || {} });
  if (p === "/example" && req.method === "GET") return J({ answers: BUNDLE.exampleAnswers, modules: BUNDLE.modules.map((m) => ({ id: m.id, title: m.title, default_enabled: m.default_enabled })) });
  if ((p === "/preview" || p === "/validate") && req.method === "POST") {
    const answers = body.answers || st?.answers, secrets = body.secrets || st?.secrets || {};
    const errs = validateShape(answers, secrets);
    if (errs.length) return J({ ok: false, report: { ok: false, fails: errs, warns: [] } }, 400);
    const out = tryRender(answers, secrets);
    return J({ ok: out.report.ok, report: out.report, yaml: p === "/preview" ? out.yaml : undefined });
  }
  if (p === "/render" && req.method === "GET") { const out = tryRender(st.answers, st.secrets); return new Response(out.yaml, { headers: { "content-type": "text/yaml; charset=utf-8", "cache-control": "no-store" } }); }
  if (p === "/state" && (req.method === "PUT" || req.method === "POST")) {
    const answers = body.answers || st?.answers;
    const secrets = body.secrets_merge ? { ...(st?.secrets || {}), ...body.secrets_merge } : (body.secrets || st?.secrets || {});
    const errs = validateShape(answers, secrets);
    if (errs.length) return J({ ok: false, report: { ok: false, fails: errs, warns: [] } }, 400);
    const out = tryRender(answers, secrets);
    if (!out.report.ok) return J({ ok: false, saved: false, report: out.report }, 422);
    const n = await saveState(env, tid, answers, secrets, body.note || "save");
    return J({ ok: true, saved: true, version: n, report: out.report });
  }
  const regionOk = (r) => r === undefined || r === "" || r === "auto" || Object.prototype.hasOwnProperty.call(REGIONS, r);
  if (p === "/subscriptions" && req.method === "GET") return J({ regions: ["auto", ...Object.keys(REGIONS)], airports: (st?.answers?.airports || []).map((x) => ({ name: x.name, region: x.region || "auto", shared: !!x.shared, prefix: x.prefix || "", user_agent: x.user_agent || "", interval: x.interval ?? 86400 })) });
  if (p === "/subscriptions" && req.method === "PATCH") { // edit region / shared / prefix / UA of an existing airport (URL stays in secrets)
    const name = String(body.name || "").trim();
    const answers = structuredClone(st.answers), secrets = { ...st.secrets };
    const ap = (answers.airports || []).find((x) => x.name === name);
    if (!ap) return J({ error: "no such airport" }, 404);
    if ("region" in body) { if (!regionOk(body.region)) return J({ error: "bad region" }, 400); if (!body.region || body.region === "auto") delete ap.region; else ap.region = body.region; }
    if ("shared" in body) { if (body.shared) ap.shared = true; else delete ap.shared; }
    if ("prefix" in body) { const v = String(body.prefix || ""); if (v) ap.prefix = v; else delete ap.prefix; }
    if ("user_agent" in body) { const v = String(body.user_agent || "").trim(); if (v) ap.user_agent = v; else delete ap.user_agent; }
    const out = tryRender(answers, secrets);
    if (!out.report.ok) return J({ ok: false, report: out.report }, 422);
    const n = await saveState(env, tid, answers, secrets, String(body.note || `edit subscription ${name}`));
    return J({ ok: true, version: n });
  }
  if (p === "/subscriptions" && req.method === "POST") { // convenience: add an airport subscription
    const name = String(body.name || "").trim(), url = String(body.url || "").trim();
    if (!name || !/^https?:\/\//.test(url)) return J({ error: "name and http(s) url required" }, 400);
    const answers = structuredClone(st.answers), secrets = { ...st.secrets };
    if ((answers.airports || []).some((x) => x.name === name)) return J({ error: "name exists" }, 409);
    let i = 0, env_; do { env_ = "AIRPORT_" + String.fromCharCode(65 + i) + "_SUB_URL"; i++; } while (env_ in secrets);
    const apObj = { name, env: env_, path: `./providers/${env_.toLowerCase()}.yaml`, interval: body.interval || 86400 };
    if (body.prefix) apObj.prefix = body.prefix; if (body.user_agent) apObj.user_agent = body.user_agent; if (body.download_via) apObj.download_via = body.download_via;
    if (!regionOk(body.region)) return J({ error: "bad region" }, 400);
    if (body.region && body.region !== "auto") apObj.region = body.region; if (body.shared) apObj.shared = true;
    answers.airports = [...(answers.airports || []), apObj]; secrets[env_] = url;
    const out = tryRender(answers, secrets);
    if (!out.report.ok) return J({ ok: false, report: out.report }, 422);
    const n = await saveState(env, tid, answers, secrets, `add subscription ${name}`);
    return J({ ok: true, version: n, env: env_ });
  }
  if (p === "/versions" && req.method === "GET") return J({ current: st?.version || 0, versions: await listVersions(env, tid) });
  // rule-provider mirror operations (shared by all tenants; the mirror holds public lists only)
  if (p === "/rp/refresh" && req.method === "POST") return J(await rpRefresh(env, { promoteHeld: false }));
  if (p === "/rp/promote" && req.method === "POST") return J({ ok: true, promoted: await rpPromote(env, body.names === "all" ? "all" : [].concat(body.names || [])) });
  if (p === "/rp/rollback" && req.method === "POST") return J({ ok: true, rolled_back: await rpRollback(env, [].concat(body.names || [])) });
  if (p === "/rollback" && req.method === "POST") {
    const rec = await getJ(env, `t:${tid}:v:${Number(body.version)}`);
    if (!rec) return J({ error: "no such version" }, 404);
    const secrets = await decrypt(env, rec.secrets_enc);
    const out = tryRender(rec.answers, secrets);
    if (!out.report.ok) return J({ ok: false, report: out.report }, 422);
    const n = await saveState(env, tid, rec.answers, secrets, `rollback to v${rec.version}`);
    return J({ ok: true, version: n, restored_from: rec.version });
  }
  return NF();
}


// ---- /rp/ rule-provider mirror -------------------------------------------------------------------------------------
// Public rule lists only (MetaCubeX meta-rules-dat, GPL-3.0 data; ACL4SSR AI.list) — no tenant data, no secrets.
// KV: rp:pin {name: {sha, ext, bytes, at, prev}}   rp:cand {name: {sha, bytes, at, reason}}   rp:blob:<sha> raw bytes
//     rp:status {last_run, last_ok, ok, errors[], changed[], held[]}
// The cron (scheduled) fetches every upstream. A new version replaces the pin only when it validates (size, zstd magic for
// .mrs, payload for yaml, no HTML) and its size did not collapse. Lists in RP_HOLD (AI / payment / Google: a change there
// moves AI traffic) never auto-update: the new copy waits in rp:cand until an operator runs the snapshot simulation and
// POSTs /admin/<tok>/api/rp/promote. No pinned copy → 302 to the upstream URL (fallback). Clients keep their cached file
// when /rp/ is unreachable (mihomo keeps the last good provider file), so a Worker outage freezes lists, it does not empty them.
const RP_HOLD = new Set(["openai", "claude", "ai", "routing-ai-global", "routing-ai-cn", "rg-google", "rg-stripe", "rg-paypal"]);
const RP_TIGHT = new Set(["routing-cn-domain", "routing-private-domain", "routing-cn-ip", "routing-private-ip"]); // DNS split / CN: ±10 %
const RP_UPSTREAM = /^https:\/\/(raw\.githubusercontent\.com|testingcf\.jsdelivr\.net|fastly\.jsdelivr\.net|cdn\.jsdelivr\.net)\//;
const RP_LICENSE = "Rule lists mirrored unmodified from their upstream projects: MetaCubeX/meta-rules-dat (GPL-3.0, data from v2fly/domain-list-community and others) and ACL4SSR/ACL4SSR (Apache-2.0 / project license). Upstream URL is in the x-rp-upstream header of each file.\n";
function rpSources() {
  const m = {};
  for (const mod of BUNDLE.modules) Object.assign(m, mod.rule_providers || {});
  Object.assign(m, (BUNDLE.catalog || {}).rule_providers || {});
  const out = {};
  for (const [n, s] of Object.entries(m)) {
    if (!s.url || !RP_UPSTREAM.test(s.url)) continue;
    const fmt = String(s.format || "yaml");
    out[n] = { url: s.url, format: fmt, ext: RP_EXT[fmt] || "yaml" };
  }
  return out;
}
function rpInvalid(src, u8) {
  if (u8.length < 8) return "too small";
  if (u8.length > 20e6) return "too large";
  if (src.format === "mrs") return u8[0] === 0x28 && u8[1] === 0xb5 && u8[2] === 0x2f && u8[3] === 0xfd ? null : "not an mrs (zstd) file";
  const t = dec.decode(u8);
  if (/<html|<!doctype/i.test(t.slice(0, 2048))) return "html page";
  if (src.format === "yaml" && !/^payload\s*:/m.test(t)) return "yaml without payload";
  if (!t.split("\n").some((l) => l.trim() && !l.trim().startsWith("#"))) return "no entries";
  return null;
}
async function rpRefresh(env, opts = {}) {
  const srcs = rpSources(), now = Date.now();
  const pin = (await getJ(env, "rp:pin")) || {}, cand = (await getJ(env, "rp:cand")) || {};
  const first = Object.keys(pin).length === 0;
  const errors = [], changed = [], held = [];
  for (const [name, src] of Object.entries(srcs)) {
    try {
      const r = await fetch(src.url, { headers: { "user-agent": "cfg-hub-rp/1" }, cf: { cacheTtl: 0 } });
      if (r.status !== 200) throw new Error(`HTTP ${r.status}`);
      const u8 = new Uint8Array(await r.arrayBuffer());
      const bad = rpInvalid(src, u8);
      if (bad) throw new Error(bad);
      const sha = hex(await crypto.subtle.digest("SHA-256", u8));
      const cur = pin[name];
      if (cur && cur.sha === sha) { if (cand[name]) delete cand[name]; continue; }
      if (!(await kv(env).get(`rp:blob:${sha}`, "arrayBuffer"))) await kv(env).put(`rp:blob:${sha}`, u8);
      let reason = null;
      if (cur && !first) {
        const ratio = u8.length / Math.max(1, cur.bytes);
        if (RP_HOLD.has(name) && !opts.promoteHeld) reason = "held (AI/payment list: promote after simulation)";
        else if (RP_TIGHT.has(name) && (ratio < 0.9 || ratio > 1.1)) reason = `size change ${Math.round(ratio * 100)}% (tight list, ±10%)`;
        else if (ratio < 0.5) reason = `size dropped to ${Math.round(ratio * 100)}%`;
      }
      if (reason) { cand[name] = { sha, bytes: u8.length, at: now, reason }; held.push(name); continue; }
      const prev = cur ? cur.sha : null;
      if (cur && cur.prev && cur.prev !== sha) await kv(env).delete(`rp:blob:${cur.prev}`); // keep current + previous only
      pin[name] = { sha, ext: src.ext, bytes: u8.length, at: now, prev, upstream: src.url };
      if (cand[name]) delete cand[name];
      changed.push(name);
    } catch (e) { errors.push(`${name}: ${String(e && e.message || e).slice(0, 120)}`); }
  }
  for (const n of Object.keys(pin)) if (!srcs[n]) delete pin[n]; // provider removed from the bundle
  await putJ(env, "rp:pin", pin); await putJ(env, "rp:cand", cand);
  const old = (await getJ(env, "rp:status")) || {};
  const status = { last_run: now, last_ok: errors.length ? (old.last_ok || 0) : now, ok: errors.length === 0, errors, changed, held: Object.keys(cand),
                   pinned: Object.keys(pin).length, sources: Object.keys(srcs).length };
  await putJ(env, "rp:status", status);
  return status;
}
async function rpPromote(env, names) {
  const pin = (await getJ(env, "rp:pin")) || {}, cand = (await getJ(env, "rp:cand")) || {}, srcs = rpSources(), done = [];
  for (const n of names === "all" ? Object.keys(cand) : names) {
    const c = cand[n]; if (!c || !srcs[n]) continue;
    const cur = pin[n];
    if (cur && cur.prev && cur.prev !== c.sha) await kv(env).delete(`rp:blob:${cur.prev}`);
    pin[n] = { sha: c.sha, ext: srcs[n].ext, bytes: c.bytes, at: Date.now(), prev: cur ? cur.sha : null, upstream: srcs[n].url };
    delete cand[n]; done.push(n);
  }
  await putJ(env, "rp:pin", pin); await putJ(env, "rp:cand", cand);
  return done;
}
async function rpRollback(env, names) { // pin := previous copy
  const pin = (await getJ(env, "rp:pin")) || {}, done = [];
  for (const n of names) { const c = pin[n]; if (c && c.prev) { pin[n] = { ...c, sha: c.prev, prev: c.sha, at: Date.now() }; done.push(n); } }
  await putJ(env, "rp:pin", pin);
  return done;
}
async function serveRp(req, env, path) {
  if (path === "LICENSE.txt") return new Response(RP_LICENSE, { headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "public, max-age=86400" } });
  if (path === "status.json") {
    const st = (await getJ(env, "rp:status")) || {}, pin = (await getJ(env, "rp:pin")) || {}, cand = (await getJ(env, "rp:cand")) || {};
    return J({ ...st, files: Object.fromEntries(Object.entries(pin).map(([n, v]) => [n, { sha256: v.sha, bytes: v.bytes, at: v.at }])),
               candidates: Object.fromEntries(Object.entries(cand).map(([n, v]) => [n, { sha256: v.sha, bytes: v.bytes, at: v.at, reason: v.reason }])) });
  }
  const m = path.match(/^([a-z0-9-]{1,64})\.(mrs|yaml|list)$/);
  const srcs = rpSources();
  if (!m || !srcs[m[1]] || srcs[m[1]].ext !== m[2]) return NF();
  const name = m[1], src = srcs[name], url = new URL(req.url);
  const want = url.searchParams.get("v") === "candidate" ? ((await getJ(env, "rp:cand")) || {})[name] : ((await getJ(env, "rp:pin")) || {})[name];
  const body = want ? await kv(env).get(`rp:blob:${want.sha}`, "arrayBuffer") : null;
  if (!body) return new Response(null, { status: 302, headers: { location: src.url, "cache-control": "no-store", "x-rp-source": "upstream-fallback" } });
  return new Response(req.method === "HEAD" ? null : body, { headers: {
    "content-type": src.format === "mrs" ? "application/octet-stream" : "text/plain; charset=utf-8",
    "cache-control": "public, max-age=1800", etag: `"${want.sha}"`, "x-rp-sha256": want.sha, "x-rp-source": url.searchParams.get("v") === "candidate" ? "candidate" : "pinned",
    "x-rp-upstream": src.url, "x-rp-license": "see /rp/LICENSE.txt" } });
}

export default {
  async scheduled(event, env, ctx) { ctx.waitUntil(rpRefresh(env).then((s) => console.log("rp refresh", JSON.stringify({ ok: s.ok, changed: s.changed, held: s.held, errors: s.errors })))); },
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const rpm = url.pathname.match(/^\/rp\/([A-Za-z0-9._-]{1,80})$/);
    if (rpm && (req.method === "GET" || req.method === "HEAD")) return serveRp(req, env, rpm[1]);
    let m = url.pathname.match(/^\/sub\/([A-Za-z0-9_-]{32,128})$/);
    if (m && (req.method === "GET" || req.method === "HEAD")) {
      const tid = await kv(env).get(`tok:sub:${await sha256(m[1])}`);
      return tid ? serveSub(req, env, ctx, tid) : NF();
    }
    m = url.pathname.match(/^\/admin\/([A-Za-z0-9_-]{32,128})(\/.*)?$/);
    if (m) {
      const tid = await kv(env).get(`tok:adm:${await sha256(m[1])}`);
      if (!tid) return NF();
      return admin(req, env, ctx, tid, m[1], m[2] || "");
    }
    return NF();
  },
};

const ADMIN_HTML = `<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>cfg-hub</title>
<style>body{font:14px/1.5 -apple-system,system-ui,sans-serif;margin:0;background:#f6f7f9;color:#222}header{background:#1f2937;color:#fff;padding:10px 16px}main{max-width:1100px;margin:auto;padding:16px}
section{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:12px 14px;margin:12px 0}textarea{width:100%;box-sizing:border-box;font:12px/1.4 ui-monospace,Menlo,monospace}
button{padding:6px 12px;margin:4px 4px 4px 0;border:1px solid #9ca3af;border-radius:6px;background:#fff;cursor:pointer}button.p{background:#2563eb;color:#fff;border-color:#2563eb}
.ok{color:#15803d}.bad{color:#b91c1c}.warn{color:#a16207}pre{white-space:pre-wrap;max-height:420px;overflow:auto;background:#0b1020;color:#d1e7ff;padding:10px;border-radius:6px;font-size:12px}
input{padding:5px;margin:2px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #eee;padding:4px;text-align:left}.hide{display:none}</style></head><body>
<header><b>cfg-hub</b> · 订阅配置管理（answers = 分组/模块/出口，secrets = 订阅链接与节点密钥，加密存储）</header><main>
<section id="login"><h3>登录</h3><input id="pw" type="password" placeholder="管理密码" autocomplete="current-password"><button class="p" onclick="login()">登录</button> <span id="lmsg"></span></section>
<div id="app" class="hide">
<section><b>当前版本</b> <span id="ver"></span> <button onclick="load()">刷新</button> <button onclick="logout()">退出</button></section>
<section><h3>添加机场订阅</h3><input id="sname" placeholder="名称（如 机场C）"><input id="surl" placeholder="订阅 URL" size="60"><input id="sprefix" placeholder="节点前缀（可选，如 C|）"><input id="sua" placeholder="User-Agent（可选）"> 地区 <select id="sregion">__REGION_OPTS__</select> <label><input type="checkbox" id="sshared"> 免费/公共订阅（不用于 ChatGPT 备用）</label> <button class="p" onclick="addSub()">添加并保存</button> <span id="smsg"></span>
<div style="color:#6b7280;font-size:12px">地区 auto = 按节点名识别（中文 / 🇸🇬 旗帜 / Singapore / SG01 都认）；节点名里没写地区时选具体地区，整份订阅的节点都归入该地区。</div>
<h4>已有订阅</h4><table id="aps"></table></section>
<section><h3>answers（JSON：modules 开关、group_names、categories 出口、pools、nodes、airports、custom_rules…）</h3><textarea id="answers" rows="22" spellcheck="false"></textarea></section>
<section><h3>secrets（KEY=VALUE，每行一个；订阅 URL、节点 UUID/密码/公钥…）</h3><button onclick="tog()">显示/隐藏</button><textarea id="secrets" rows="10" spellcheck="false" class="hide"></textarea></section>
<section><input id="note" placeholder="保存说明（可选）" size="40"><button onclick="act('validate')">校验</button><button onclick="act('preview')">预览 YAML</button><button class="p" onclick="save()">校验并保存（自动备份版本）</button><div id="report"></div><pre id="yaml" class="hide"></pre></section>
<section><h3>历史版本（最近 20 个）</h3><table id="vers"></table></section></div></main>
<script>
const B="__BASE__",H={"content-type":"application/json","x-requested-with":"cfg-hub"};
async function api(p,m="GET",b){const r=await fetch(B+"/api"+p,{method:m,headers:H,body:b?JSON.stringify(b):undefined,credentials:"same-origin"});let j={};try{j=await r.json()}catch(e){}return [r.status,j]}
async function login(){const r=await fetch(B+"/login",{method:"POST",headers:H,body:JSON.stringify({password:pw.value})});const j=await r.json();if(r.ok){pw.value="";start()}else lmsg.textContent=j.error||r.status}
async function logout(){await fetch(B+"/logout");location.reload()}
function tog(){secrets.classList.toggle("hide")}
function parseSecrets(){const o={};for(const l of secrets.value.split("\\n")){const s=l.trim();if(!s||s.startsWith("#"))continue;const i=s.indexOf("=");if(i<1)throw Error("bad line: "+s.slice(0,20));o[s.slice(0,i).trim()]=s.slice(i+1).trim()}return o}
function body(){return {answers:JSON.parse(answers.value),secrets:parseSecrets(),note:note.value}}
function rep(j){const r=j.report||{fails:[j.error||"error"],warns:[]};report.innerHTML=(r.ok?'<p class="ok">✔ 通过不变量校验</p>':'<p class="bad">✘ 未通过：</p>')+(r.fails||[]).map(x=>'<div class="bad">FAIL '+esc(x)+'</div>').join("")+(r.warns||[]).map(x=>'<div class="warn">WARN '+esc(x)+'</div>').join("")}
function esc(s){return String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
async function act(k){let b;try{b=body()}catch(e){return report.textContent=e.message}const [s,j]=await api("/"+k,"POST",b);rep(j);if(k==="preview"&&j.yaml){yaml.textContent=j.yaml;yaml.classList.remove("hide")}}
async function save(){let b;try{b=body()}catch(e){return report.textContent=e.message}const [s,j]=await api("/state","PUT",b);rep(j);if(j.saved){report.innerHTML+='<p class="ok">已保存（'+new Date(j.version).toLocaleString()+'），订阅约 1 分钟内生效</p>';loadVers()}}
async function addSub(){const [s,j]=await api("/subscriptions","POST",{name:sname.value,url:surl.value,prefix:sprefix.value||undefined,user_agent:sua.value||undefined,region:sregion.value,shared:sshared.checked||undefined});smsg.textContent=j.ok?("已添加 "+j.env+"（约 1 分钟内生效；刷新前请勿再保存旧内容）"):(j.error||JSON.stringify(j.report&&j.report.fails));if(j.ok){surl.value="";setTimeout(load,65000)}}
let REG=[];
async function loadAps(){const [s,j]=await api("/subscriptions");if(s!==200)return;REG=j.regions;aps.innerHTML="<tr><th>名称</th><th>地区</th><th>免费/公共</th><th>前缀</th><th></th></tr>"+j.airports.map((x,i)=>"<tr><td>"+esc(x.name)+"</td><td><select id='ar"+i+"'>"+REG.map(r=>"<option"+(r===x.region?" selected":"")+">"+r+"</option>").join("")+"</select></td><td><input type='checkbox' id='as"+i+"'"+(x.shared?" checked":"")+"></td><td><input id='ap"+i+"' size='8' value='"+esc(x.prefix).replace(/'/g,"&#39;")+"'></td><td><button onclick='saveAp("+i+")'>保存</button></td></tr>").join("");aps.dataset.names=JSON.stringify(j.airports.map(x=>x.name))}
async function saveAp(i){const name=JSON.parse(aps.dataset.names)[i];const [s,j]=await api("/subscriptions","PATCH",{name,region:document.getElementById("ar"+i).value,shared:document.getElementById("as"+i).checked,prefix:document.getElementById("ap"+i).value});alert(j.ok?"已保存（约 1 分钟内生效）":(j.error||JSON.stringify(j.report&&j.report.fails)));if(j.ok)load()}
async function rb(n){if(!confirm("回滚到 "+new Date(n).toLocaleString()+" 的版本？（会生成一个新版本）"))return;const [s,j]=await api("/rollback","POST",{version:n});alert(j.ok?"已回滚（约 1 分钟内生效）。1 分钟后点「刷新」再编辑。":(j.error||"失败"));loadVers()}
async function load(){const [s,j]=await api("/state");if(s===401){document.getElementById("login").classList.remove("hide");app.classList.add("hide");return}ver.textContent=(j.at?new Date(j.at).toLocaleString():"未初始化")+" · "+(j.note||"");answers.value=JSON.stringify(j.answers,null,2);secrets.value=Object.entries(j.secrets).map(([k,v])=>k+"="+v).join("\\n");
loadVers();loadAps()}
async function loadVers(){const [s2,v]=await api("/versions");vers.innerHTML="<tr><th>时间</th><th>说明</th><th></th></tr>"+v.versions.map(x=>"<tr><td>"+esc(new Date(x.n).toLocaleString())+"</td><td>"+esc(x.note||"")+"</td><td>"+(x.n===v.current?"当前":'<button onclick="rb('+x.n+')">回滚</button>')+"</td></tr>").join("")}
async function start(){const [s]=await api("/versions");if(s===200){document.getElementById("login").classList.add("hide");app.classList.remove("hide");load()}}
start();
</script></body></html>`;
