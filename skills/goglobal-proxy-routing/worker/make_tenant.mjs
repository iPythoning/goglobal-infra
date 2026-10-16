// Create a tenant's access tokens offline. Writes (mode 600, never commit):
//   <out>/credentials.txt  sub URL, admin URL, admin password, API bearer token
//   <out>/seed.json        KV entries to bulk-put (token hashes + PBKDF2 admin password hash; no plaintext secrets)
// Usage: node make_tenant.mjs <tenant-id> <host> <out-dir>
// Then:  npx wrangler kv bulk put <out>/seed.json --namespace-id <KV_NAMESPACE_ID>
//        and PUT the initial answers+secrets with the API token (see README.md).
import crypto from "crypto"; import fs from "fs"; import path from "path";
const [tid, host, out] = process.argv.slice(2);
if (!tid || !host || !out || !/^[a-z0-9_-]{1,32}$/.test(tid)) { console.error("usage: node make_tenant.mjs <tenant-id a-z0-9_-> <host> <out-dir>"); process.exit(2); }
const r = (n) => crypto.randomBytes(n).toString("base64url");
const h = (s) => crypto.createHash("sha256").update(s).digest("hex");
const sub = r(32), adm = r(24), api = r(32), pw = r(18), salt = crypto.randomBytes(16);
const hash = crypto.pbkdf2Sync(pw, salt, 100000, 32, "sha256").toString("hex");
fs.mkdirSync(out, { recursive: true, mode: 0o700 });
const seed = [
  { key: `tok:sub:${h(sub)}`, value: tid }, { key: `tok:adm:${h(adm)}`, value: tid },
  { key: `t:${tid}:auth`, value: JSON.stringify({ salt: salt.toString("base64"), iter: 100000, hash, api: h(api) }) },
];
fs.writeFileSync(path.join(out, "seed.json"), JSON.stringify(seed, null, 1), { mode: 0o600 });
fs.writeFileSync(path.join(out, "credentials.txt"), [
  `# cfg-hub tenant ${tid} — keep private`, `SUB_URL=https://${host}/sub/${sub}`, `ADMIN_URL=https://${host}/admin/${adm}`,
  `ADMIN_PASSWORD=${pw}`, `API_BEARER_TOKEN=${api}`, `API_BASE=https://${host}/admin/${adm}/api`, ""].join("\n"), { mode: 0o600 });
console.log(`wrote ${out}/seed.json and ${out}/credentials.txt (mode 600). Secrets were not printed.`);
