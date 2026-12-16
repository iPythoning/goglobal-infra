# GoGlobal Infra

[Trang nội dung](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **Cổng chính thức:** trang thực hành và câu lệnh cho agent → https://ipythoning.github.io/goglobal-infra/#agent-prompt · gói bản cố định kèm SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

Hạ tầng định tuyến cho người dùng ở **vùng chặn / lọc mạnh** cần LLM và mạng xã hội nước ngoài. Hồ sơ mihomo / Clash có thể rà soát, egress cố định khi cần, nghiệm thu tách DNS / WebRTC / múi giờ. **Không cam kết không khóa tài khoản, ẩn danh hay không gián đoạn.**

Skill: [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)

---

## Đau điểm (Pain)

Tại Việt Nam (chặn mạng xã hội theo đợt), Trung Quốc, Iran, Nga và môi trường tương tự:

- VPN datacenter / dùng chung → CAPTCHA, từ chối Claude / ChatGPT;
- rò DNS / WebRTC / IPv6 → IP nước ngoài nhưng dấu vết nội địa;
- một node cho mọi thứ → lệch vùng và rủi ro tài khoản;
- ChatGPT reconnecting, Reality bị chặn thiếu runbook;
- xung đột ngôn ngữ / font / timezone ([IPPure](https://ippure.com/claude.html), [CheckCC](https://checkcc.org)).

Repo chỉ dạy **đo từng lớp**; không tuyên bố vượt ToS nhà cung cấp.

## Tính năng · Ưu thế

Định tuyến theo dịch vụ, kiểm bất biến, wizard, nghiệm thu S8, sổ tay Reality, Worker tùy chọn. Chi tiết: [English](README.en.md) · [中文](README.md).

## Case

**IPPure** — ảnh nghiệm thu (IP làm mờ): egress Mỹ, không rò WebRTC, không DNS nội địa, rủi ro thấp; phần còn lại thường từ font máy.

![Case IPPure Claude](docs/assets/cases/ippure-claude-acceptance.jpg)

**CheckCC** — đối chiếu ngoài; nội bộ `acceptance.py envcheck`. Case ≠ an toàn tài khoản.

## Lợi ích · Giá trị

Ít vòng “web mở được nhưng tài khoản vẫn rủi ro”; tách AI / thanh toán / MXH; quy trình kỹ thuật lặp lại được, ghi rõ giới hạn chính sách và dấu vân tay thiết bị.

## Cách áp dụng

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

Bảo agent cấu hình từ đầu bằng goglobal-proxy-routing, hoặc chạy `setup_wizard.py` → `validate.py` → `acceptance.py`.

```mermaid
flowchart LR
  A[Trình duyệt / AI CLI] --> B[Proxy / TUN]
  B --> C{Luật}
  C --> R[US residential]
  C --> G[ChatGPT VPS]
  C --> S[Social / media / chat / dev]
```

Chỉ placeholder trong git. Liên quan: [shop.paibao.ai](https://shop.paibao.ai)
