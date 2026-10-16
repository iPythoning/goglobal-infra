// Parity test: JS builder output must equal the Python skill builder output byte-for-byte.
import { build, render, renderProfile } from "./src/builder.js";
import fs from "node:fs";
const [answersJson, pyTemplate, valuesJson, pyRendered] = process.argv.slice(2);
const a = JSON.parse(fs.readFileSync(answersJson, "utf8"));
const { text } = build(a);
const py = fs.readFileSync(pyTemplate, "utf8");
let ok = text === py;
if (!ok) { const A = text.split("\n"), B = py.split("\n"); for (let i = 0; i < Math.max(A.length, B.length); i++) if (A[i] !== B[i]) { console.log("template diff line", i + 1, JSON.stringify(A[i]), "|", JSON.stringify(B[i])); break; } }
console.log("template parity:", ok);
if (valuesJson) {
  const v = JSON.parse(fs.readFileSync(valuesJson, "utf8"));
  const out = renderProfile(a, v);
  const pr = fs.readFileSync(pyRendered, "utf8");
  const ok2 = out.yaml === pr; console.log("rendered parity:", ok2, "invariants:", out.report.ok, "fails:", out.report.fails.length, "warns:", out.report.warns.length);
  if (!out.report.ok) console.log(out.report.fails.slice(0, 5));
  ok = ok && ok2 && out.report.ok;
}
process.exit(ok ? 0 : 1);
