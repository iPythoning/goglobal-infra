globalThis.document = { createElement: () => ({ getContext: () => { let font = ""; return {
  set font(v) { font = v; }, get font() { return font; },
  measureText: (t) => { const m = font.match(/"([^"]+)"/); return { width: m && globalThis.__fonts.has(m[1]) ? 999 : 500 }; } }; } }) };
const RealDate = Date;
globalThis.Date = class extends RealDate { getTimezoneOffset() { return -(globalThis.__offset ?? 0) * 60; } };
