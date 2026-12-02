# 固定版本安装包（GitHub Pages 托管）

这里放 `goglobal-proxy-routing` Skill 的固定版本安装包，避免依赖第三方站点。

- 最新固定版本：`v2026.12.02`
- 文件：`goglobal-proxy-skill-v2026.12.02.tar.gz`（约 312 KB）
- 校验：`shasum -a 256 goglobal-proxy-skill-v2026.12.02.tar.gz`
- 期望值：`ff31e98b4e3d16ca0e42982322f19791335d7d9ef55e36ad75e98bf952f70cfc`

下载地址（GitHub Pages）：

```
https://ipythoning.github.io/goglobal-infra/downloads/goglobal-proxy-skill-v2026.12.02.tar.gz
https://ipythoning.github.io/goglobal-infra/downloads/goglobal-proxy-skill-v2026.12.02.tar.gz.sha256
```

`goglobal-proxy-skill-latest.tar.gz` 是同一文件的固定别名，方便脚本始终取最新版；生产使用请优先锁定版本号。

包内结构：`goglobal-proxy-skill/skills/goglobal-proxy-routing/`。只把这个目录复制到 Skill 目录（Claude Code：`~/.claude/skills/`；Codex / Cursor 等：`~/.agents/skills/`），不要运行包里的其他脚本。

校验不通过就不要安装。源码与基线文档见仓库根目录与 `skills/goglobal-proxy-routing/references/live-baseline-2026-12.md`。
