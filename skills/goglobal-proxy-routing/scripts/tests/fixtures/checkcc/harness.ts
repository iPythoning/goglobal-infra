import { collectBrowserSignals, signalsScore } from "@/detection/client-engine";
import { detectorLocaleText } from "@/detection/locale";
declare const process: any;
const cases = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
const out = [];
for (const c of cases) {
  (globalThis as any).__fonts = new Set(c.fonts);
  (globalThis as any).__offset = c.offsetHours;
  const text = (detectorLocaleText as any).zh;
  const r = collectBrowserSignals(c.region || "auto", text, undefined, { languages: c.languages, timezone: c.timezone, locale: c.locale, userAgent: c.userAgent, platform: c.platform, brands: c.brands || "" });
  const server = c.country ? [{ id: "country", label: "country", value: c.country, score: c.country === "CN" ? 1 : 0, weight: 20, contribution: c.country === "CN" ? 20 : 0, source: "server" }] : [];
  const raw = Math.min(100, signalsScore(r.signals, server as any));
  out.push({ name: c.name, matchedRegion: r.matchedRegion, regionScore: r.score, rawScore: raw, signals: r.signals.map((s: any) => ({ id: s.id, score: s.score, weight: s.weight, contribution: s.contribution })) });
}
console.log(JSON.stringify(out, null, 1));
