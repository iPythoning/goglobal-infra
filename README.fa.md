# GoGlobal Infra

[سایت](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **ورودی رسمی:** صفحهٔ عملی و دستور آمادهٔ عامل → https://ipythoning.github.io/goglobal-infra/#agent-prompt · بستهٔ نسخهٔ ثابت با SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

زیرساخت مسیریابی برای کاربران در **مناطق فیلترینگ شدید** که به مدل‌های زبانی و شبکه‌های اجتماعی خارجی نیاز دارند. پروفایل قابل‌بازبینی mihomo / Clash، خروجی ثابت در نقاط حساس، و پذیرش جداگانهٔ DNS / WebRTC / منطقهٔ زمانی. **هیچ تضمینی برای عدم بن، ناشناس‌ماندن یا قطع‌نشدن نیست.**

Skill: [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)

---

## درد (Pain)

در ایران (تزریق DNS / DPI)، چین، روسیه، ویتنام و محیط‌های مشابه معمولاً:

- VPN دیتاسنتر / اشتراکی → کپچا و رد شدن Claude / ChatGPT؛
- نشت DNS / WebRTC / IPv6 → IP خارجی با ردپای محلی؛
- یک نود برای همهٔ ترافیک → خطای منطقه و ریسک حساب؛
- قطع‌ووصل ChatGPT و بلاک Reality بدون راهنمای اجرا؛
- تعارض زبان / فونت / timezone ([IPPure](https://ippure.com/claude.html)، [CheckCC](https://checkcc.org)).

این مخزن فقط **اندازه‌گیری لایه‌به‌لایه** را آموزش می‌دهد؛ دور زدن قوانین سرویس ادعا نمی‌شود.

## قابلیت‌ها و مزیت

مسیریابی جدا (residential / ChatGPT VPS / شبکه‌های اجتماعی / استریم / پیام‌رسان / توسعه)، بررسی ناوردایی، ویزارد، پذیرش S8، راهنمای Reality، Worker اختیاری. جزئیات: [English](README.en.md).

## نمونه Case

**IPPure** — تصویر پذیرش (IP تار شده): خروجی آمریکا، بدون نشت WebRTC، بدون DNS داخلی، ریسک پایین؛ باقی‌مانده اغلب از فونت دستگاه.

![نمونه IPPure Claude](docs/assets/cases/ippure-claude-acceptance.jpg)

**CheckCC** — راستی‌آزمایی بیرونی؛ محلی: `acceptance.py envcheck`. نمونه ≠ ایمنی حساب.

## فایده و ارزش

کمتر شدن چرخهٔ «سایت باز می‌شود، حساب در خطر است»؛ جداسازی AI / پرداخت / سوشال؛ فرایند مهندسی قابل تکرار با محدودیت‌های شفاف.

## نحوهٔ استفاده

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

به Agent بگویید از صفر با goglobal-proxy-routing پیکربندی کند؛ یا `setup_wizard.py` → `validate.py` → `acceptance.py`.

```mermaid
flowchart LR
  A[مرورگر / AI CLI] --> B[Proxy / TUN]
  B --> C{قوانین}
  C --> R[US residential]
  C --> G[ChatGPT VPS]
  C --> S[Social / media / chat / dev]
```

فقط جای‌نگهدار در git. مرتبط: [shop.paibao.ai](https://shop.paibao.ai)
