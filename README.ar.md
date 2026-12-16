# GoGlobal Infra

[الموقع](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **المدخل الرسمي:** صفحة التطبيق والأمر الجاهز → https://ipythoning.github.io/goglobal-infra/#agent-prompt · الحزمة المثبتة مع SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

بنية توجيه لمن يعيش في **مناطق حجب أو تصفية قوية** ويحتاج نماذج لغوية ومنصات اجتماعية خارجية. ملفات mihomo / Clash قابلة للمراجعة، مخرج ثابت حيث يلزم، وقبول منفصل لـ DNS / WebRTC / المنطقة الزمنية. **لا وعد بصفر حظر أو إخفاء هوية أو صفر انقطاع.**

المهارة: [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)

---

## الألم (Pain)

في أجزاء من الشرق الأوسط وشمال أفريقيا، الصين، إيران، روسيا، فيتنام وما شابه:

- VPN مشترك / مركز بيانات → تحقق وكابتشا على Claude / ChatGPT؛
- تسريب DNS / WebRTC / IPv6 → IP خارجي مع أثر محلي؛
- عقدة واحدة لكل شيء → خطأ جغرافي ومخاطر حساب؛
- إعادة اتصال ChatGPT وحظر Reality بلا دليل تنفيذي؛
- تعارض اللغة / الخطوط / المنطقة الزمنية ([IPPure](https://ippure.com/claude.html)، [CheckCC](https://checkcc.org)).

المستودع يعلّم **قياس الطبقات منفصلة** دون ادعاء تجاوز شروط الخدمة.

## الميزات والمزايا

توجيه حسب الخدمة، فحوصات ثابتة، معالج إعداد، قبول S8، دليل Reality، Worker اختياري. التفاصيل: [English](README.en.md).

## حالات Case

**IPPure** — لقطة قبول (IP مموّه): مخرج أمريكي، بلا تسريب WebRTC، بلا DNS محلي، مخاطر منخفضة؛ ما تبقى غالباً من خطوط الجهاز.

![حالة IPPure Claude](docs/assets/cases/ippure-claude-acceptance.jpg)

**CheckCC** — تحقق خارجي؛ محلياً `acceptance.py envcheck`. الحالة ≠ أمان الحساب.

## الفوائد والقيمة

أقل دورات «الموقع يعمل والحساب في خطر»؛ فصل AI / الدفع / التواصل؛ هندسة قابلة للتكرار بحدود واضحة.

## التطبيق

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

اطلب من الوكيل الإعداد من الصفر، أو نفّذ `setup_wizard.py` → `validate.py` → `acceptance.py`.

```mermaid
flowchart LR
  A[المتصفح / AI CLI] --> B[Proxy / TUN]
  B --> C{قواعد}
  C --> R[US residential]
  C --> G[ChatGPT VPS]
  C --> S[Social / media / chat / dev]
```

عناصر نائبة فقط في git. ذو صلة: [shop.paibao.ai](https://shop.paibao.ai)
