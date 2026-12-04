# Antigravity + Codex 全局精调工程套件 (`antigravity-pro-kit`)

一键把一整套**可直接落地的 Antigravity + Codex 全局规范、官方 `pstack v0.15.50`、CodeGraph 代码图谱、防上下文跑爆守卫、和定时清理门控**复刻到新电脑。所有个人路径、项目名、密钥和历史会话都已经彻底剥离，脚本支持幂等重跑并自动备份原配置。

---

## 里面包含什么？

| 模块 | 位置 | 解决什么问题 |
| :--- | :--- | :--- |
| **全局总纲** | [antigravity/GEMINI.md](antigravity/GEMINI.md) | 8 行精简宪法：先 Align Why 再做 How、3 档模型梯队、连错两次质疑前提、全局默认说人话 |
| **官方 `pstack v0.15.50`** | [antigravity/pstack-official](antigravity/pstack-official) + [plugins/pstack](antigravity/plugins/pstack) + [pstack-adapters](antigravity/pstack-adapters) | 完整 59 个官方技能 / 22 套剧本 / 24 条工程原则；零 Hook、7 个高频入口（`poteto-mode`、`sharpen`、`reframe`、`interrogate`、`bro`、`unslop`、`ketchup`）、嵌套 `product-prd` 剧本（纯编码零触发，新功能按 Tier 1 轻 / Tier 2 标准 / Tier 3 全力自适应，含 Arena 赛马 / 对抗 Review / 复盘）、全局默认“说人话”、4 条防无限审计死循环熔断、以及子代理“防总控套娃 + 26 项冷库手艺保质”索引 |
| **核心防线插件** | [antigravity/plugins/core-harness](antigravity/plugins/core-harness) | 1）**80% / 88% `/compact` 提醒守卫**（不卡顿不刷屏，快满时在末尾提醒发 `/compact 继续下一步`）；2）**`independent-evaluator`** 盲审子代理；3）代码模块化条件规则；4）`bootstrap-project` / `frame-ambition` / `dream-consolidate` 等元技能 |
| **CodeGraph 图谱插件 (`v1.6.0`)** | [antigravity/plugins/code-intel](antigravity/plugins/code-intel) | 适配 CodeGraph `v1.6.7`：5ms 级调用链/影响面（含分页 `--offset`、`implementations`/`cycles`）、`30s` 编辑爆发节流、`code-scout` 并行侦察与自动增量索引 |
| **视觉/交互专项技能** | [antigravity/skills](antigravity/skills) | `optical-sdf-ui`（GPU SDF 玻璃光效）与 `protagonist-story-site`（WebGL 叙事官网） |
| **Codex 同源对齐** | [codex/AGENTS.md](codex/AGENTS.md) + [codex/pstack-models.md](codex/pstack-models.md) | 纯英文 `AGENTS.md` + 59 个官方技能软链，让 Codex 和 Antigravity 走同一套 `pstack` 语义前门、说人话规范与防死循环熔断 |
| **运维巡检与 12h 清理** | [tools/antigravity-hook-check](tools/antigravity-hook-check)、[tools/antigravity-hygiene](tools/antigravity-hygiene) | 一键检查所有 Hook 契约是否健康；macOS 上每 12 小时自动清理僵尸子代理、临时目录和已合并的空 worktree（严格保护未合并代码和活跃进程） |
| **可选 Colab MCP 模板** | [antigravity/mcp_config.template.json](antigravity/mcp_config.template.json) | 可选通过 `--with-mcp` 合并 Google Colab MCP |
| **中文实战说明书** | [docs/pstack-manual.md](docs/pstack-manual.md) | 7 套日常口语触发的官方组合拳、59 个技能索引与常见避坑 |

---

## 三步一键安装（推荐 macOS）

```bash
# 1. 下载仓库并进入目录
git clone <你的仓库地址> antigravity-pro-kit
cd antigravity-pro-kit

# 2. 一键安装（会先自动备份你原有的 GEMINI.md / config.json / AGENTS.md）
./install.sh

# 3. 跑全量体检，然后重启一次 Antigravity 即可生效
./verify.sh
```

> 如果你的电脑已经用过 Codex（存在 `~/.codex/`），`./install.sh` 会自动顺带对齐 Codex；想强制一起装可以加 `--with-codex`。

### 常用可选参数

```bash
./install.sh --dry-run      # 只预览将要改哪些目录，不实际写文件
./install.sh --with-codex   # 强制同时安装 Codex 对齐（~/.codex/AGENTS.md + 59 个技能软链）
./install.sh --no-codex     # 只装 Antigravity，不碰 Codex
./install.sh --with-mcp     # 顺便把 Google Colab MCP 合并进 ~/.gemini/config/mcp_config.json
./install.sh --no-hygiene   # 不安装 macOS 12 小时定时清理 LaunchAgent
```

---

## 安装后两件可选小收尾

1. **装上 `codegraph` CLI（让 `code-intel` 插件真正起飞）**：
   ```bash
   npm i -g @colbymchenry/codegraph
   ```
   装完后再跑一遍 `./install.sh`，它会自动把正确路径写进 `~/.gemini/config/plugins/code-intel/mcp_config.json`。
2. **确保 `~/.local/bin` 在你的 `PATH` 里**（如果命令行找不到 `antigravity-hook-check`、`antigravity-hygiene` 或 `codex`）：
   ```bash
   echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
   ```
3. **如需要 Google Drive 插件 (`gdrive`)**：因为涉及个人账号授权，包里未打包凭据，直接在 Antigravity 客户端 **Customizations > Marketplace** 里搜索安装 `gdrive` 并登录即可。

---

## 日常自检与一键卸载回滚

* **随时体检 Hook 与配置**：
  ```bash
  ./verify.sh
  # 或单独检查 Hook 契约：
  antigravity-hook-check
  ```
* **随时预览 / 手动跑一次磁盘清理**：
  ```bash
  antigravity-hygiene --dry-run --prune-tmp --prune-worktrees
  antigravity-hygiene --apply --prune-tmp --prune-worktrees --log-file ~/.gemini/antigravity/hygiene.log
  ```
* **一键卸载**（保留你原有的 `config.json` 个人设置和 `~/.codex/skills/.system/`）：
  ```bash
  ./uninstall.sh
  ```
  安装前自动备份的原始文件保存在 `~/.gemini/backups/antigravity-pro-kit-<时间>/`，需要还原时随时拷回即可。
