# GoGlobal Infra

[Сайт](https://ipythoning.github.io/goglobal-infra/) ·
[简体中文](README.md) ·
[繁體中文](README.zh-TW.md) ·
[English](README.en.md) ·
[Русский](README.ru.md) ·
[فارسی](README.fa.md) ·
[العربية](README.ar.md) ·
[Tiếng Việt](README.vi.md)

> **Официальный вход:** практическая страница и готовая команда для агента → https://ipythoning.github.io/goglobal-infra/#agent-prompt · фиксированный пакет с SHA-256 → https://ipythoning.github.io/goglobal-infra/downloads/v2026.12.02/goglobal-proxy-skill.tar.gz

Инфраструктура маршрутизации для пользователей в **зонах блокировок и жёсткой фильтрации**, которым нужны зарубежные LLM и соцсети. Проверяемые профили mihomo / Clash, фиксированный egress там, где это важно, отдельная приёмка DNS / WebRTC / локали. **Нет обещаний нулевых банов, анонимности или нулевых сбоев.**

Skill: [goglobal-proxy-routing](skills/goglobal-proxy-routing/SKILL.md)

---

## Боль (Pain)

В РФ (TSPU), Иране, КНР, Вьетнаме и схожих средах типичны:

- датацентровые / общие VPN → CAPTCHA и отказы Claude / ChatGPT;
- утечки DNS / WebRTC / IPv6 → IP «за рубежом», следы — локальные;
- один узел на AI, оплату и соцсети → географические ошибки и риск;
- ChatGPT reconnecting, блокировка Reality без runbook;
- конфликт timezone / языка / шрифтов ([IPPure](https://ippure.com/claude.html), [CheckCC](https://checkcc.org)).

Репозиторий учит **измерять слои по отдельности**, не обходить ToS провайдеров.

## Возможности и преимущества

Раздельный routing (residential / ChatGPT VPS / social / streaming / messenger / devops), инварианты, мастер настройки, приёмка S8 (IPPure + локальный CheckCC), runbook Reality, опциональный Worker. Подробнее: [English](README.en.md).

## Кейсы

**IPPure** — снимок приёмки (IP замазаны): US egress, нет утечки WebRTC, нет локальных DNS, низкий риск; остаток часто от шрифтов устройства.

![Кейс IPPure Claude](docs/assets/cases/ippure-claude-acceptance.jpg)

**CheckCC** — внешняя перекрёстная проверка; локально — `acceptance.py envcheck`. Кейс ≠ безопасность аккаунта.

## Польза и ценность

Меньше циклов «сайт открывается — аккаунт в риске»; AI / платежи / соцсети на разных путях; инженерный, воспроизводимый процесс при честных ограничениях.

## Как применить

```sh
DO_NOT_TRACK=1 npx --yes skills add iPythoning/goglobal-infra \
  --skill goglobal-proxy-routing --global --agent claude-code --copy --yes
```

Скажите агенту: «Настрой с нуля через goglobal-proxy-routing». Либо `setup_wizard.py` → `validate.py` → `acceptance.py` + браузерные проверки.

```mermaid
flowchart LR
  A[Браузер / AI CLI] --> B[Proxy / TUN]
  B --> C{Правила}
  C --> R[US residential]
  C --> G[ChatGPT VPS]
  C --> S[Social / media / chat / dev]
```

Только плейсхолдеры в git. Связанное: [shop.paibao.ai](https://shop.paibao.ai)
