# Agent Pro Kit — Antigravity / Codex / Claude Code 全局工程套件

一条命令把整套**全局工程宪法、官方 `pstack v0.15.50`（59 个技能 / 22 套剧本 / 24 条原则）、嵌套式按需缩放 `product-prd`、CodeGraph 代码图谱、`80% / 88%` `/compact` 上下文守卫、4 条防审计死循环熔断，以及 macOS 12h 垃圾清理**安装到 **Antigravity、Codex 和 Claude Code**。

所有个人路径、项目名、密钥和历史会话已彻底剥离；脚本支持幂等重跑、安装前自动备份原配置，并随时支持一键卸载回滚。

---

## 一条命令直接安装

### 1. 自动识别本机已装工具（最省心）

```bash
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash
```

### 2. 指定要装的工具（任意组合）

```bash
# 一次性装齐 Antigravity + Codex + Claude Code 三端
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash -s -- --all

# 只装某一个端（也支持 --antigravity --codex 等组合）
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash -s -- --claude
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash -s -- --codex
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash -s -- --antigravity
```

### 3. 直接发给 AI 执行的一句话提示词（Antigravity / Codex / Claude Code 通用）

> 把下面这段话发给你同事常用的 AI 编程助手即可自动安装并验收：

```text
请帮我运行下面命令安装 agent-pro-kit（全程只改全局配置，不动任何业务仓库）：
curl -fsSL https://raw.githubusercontent.com/qiuzhiaho1149-prog/agent-pro-kit/main/bootstrap.sh | bash -s -- --all
如果本机还没装 codegraph CLI，请再安装 npm i -g @colbymchenry/codegraph（或从 GitHub Release colbymchenry/codegraph 安装到 ~/.local/bin/codegraph）并重跑一次 ~/.local/share/agent-pro-kit/install.sh --all && ~/.local/share/agent-pro-kit/verify.sh。
完成后汇报：三端各自装好了什么、原配置备份路径，并提醒我重启一次客户端生效。
```

---

## 三端分别装了什么？

| 端 | 安装位置与产物 | 说明 |
| :--- | :--- | :--- |
| **共享底座** | `~/.gemini/config/pstack-official/`、`pstack-adapters/`、`plugins/pstack/playbooks/product-prd/`、`skills/{ui-director,optical-sdf-ui,protagonist-story-site}/` | 官方 `pstack v0.15.50`（MIT）+ 嵌套 `product-prd` 剧本（Tier 1–3 自适应）+ `ui-director`（通用 UI/UX 视觉导演与反 AI 塑料感，内置 `scripts/ui-probe.js` 机器质检）+ WebGL/官网专项技能 |
| **Antigravity** | `~/.gemini/config/GEMINI.md`、`plugins/{core-harness,code-intel,pstack}`、`~/.local/bin/antigravity-{hook-check,hygiene}`、macOS LaunchAgent | 8 行精简宪法、`80%/88%` `/compact` 提醒守卫、`independent-evaluator` 盲审代理、CodeGraph `v1.6.7` 图谱适配器与 12h 定时清理 |
| **Codex** | `~/.codex/AGENTS.md`、`~/.codex/pstack-models.md`、`~/.codex/skills/*`（59 条官方软链） | 纯英文 `AGENTS.md`、同源 `pstack` 语义前门、说人话规范与 4 条防死循环熔断 |
| **Claude Code** | `~/.claude/CLAUDE.md`、`~/.claude/rules/{pstack-router.md,pstack-models.md}`、`~/.claude/agents/{independent-evaluator.md,comment-sicko.md}`、`~/.claude/skills/*`（59+2 条软链） | 映射 Claude Code 原生 `Read`/`Grep`/`Glob`/`Bash`/`Agent` 与 `opus`/`sonnet`/`haiku` 档位，只读审计强制单向隔离 |

> 更完整的使用说明与 7 套日常口语触发词见 [docs/pstack-manual.md](docs/pstack-manual.md)。

---

## 常用维护命令

```bash
# 日常更新（拉最新配置并覆盖受管文件，自动备份旧文件）
~/.local/share/agent-pro-kit/bootstrap.sh --all

# 只预览将会修改哪些文件
~/.local/share/agent-pro-kit/install.sh --all --dry-run

# 体检全部已安装端点与 Hook 契约
~/.local/share/agent-pro-kit/verify.sh

# 一键卸载（保留你的 config.json 个人设置与自定义 Claude/Codex 技能）
~/.local/share/agent-pro-kit/uninstall.sh
```

> 安装前自动备份的原文件保存在 `~/.gemini/backups/agent-pro-kit-<时间>/`。如在 Antigravity 里需要 Google Drive（`gdrive`）插件，在客户端 **Customizations > Marketplace** 搜索安装并登录自己账号即可。

## License

MIT License — see [LICENSE](LICENSE). Bundled `antigravity/pstack-official/` retains its upstream MIT License (`Copyright (c) 2026 Lauren Tan`).
