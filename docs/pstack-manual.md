# 官方 `pstack`（`v0.15.50`）完全实战说明书

> **现在跑的是纯正官方原版**：[cursor/plugins/pstack](https://github.com/cursor/plugins/tree/main/pstack) `v0.15.50`（共 **59** 个官方技能 = **35** 个工作技能 + **24** 条工程原则 + **22** 套剧本），社区带 `claude` 杂质的移植版已彻底卸载。

---

## 一、这套新架构为什么顺手、不臃肿、不打架？

```text
你的日常口语 / 语音转写输入
   │
   ▼  0ms 语义前置门槛（pstack-router.md，模型自己在脑子里先判一次）
   ├─ 简单问答 / 查状态 / 1个文件小改 ──▶ 直接干完回复（0 额外加载，不碰 pstack）
   ├─ 想法还粗 / 想优化提示词 / 术语没对齐 ─▶ 先走 sharpen 或 reframe（只帮你磨需求，不抢写代码）
   ├─ 大改动 / 新地基 / 未知Bug / 性能调优 / 复杂产品设计 / PRD / 路线图 ──▶ 交给 poteto-mode 自己按 22 套剧本分流
   └─ 独立冷审 / 大白话重述 / 离开回来补课 ──▶ 直达 interrogate / bro / ketchup / recall
```

**四个关键升级：**
1. **官方冷库隔离 + 默认全局“说人话”**：上游 59 个官方技能原封不动放在 `~/.gemini/config/pstack-official`，全局插件 `~/.gemini/config/plugins/pstack` **0 个 Hook、0 处 `claude` 字样**，只注册 7 个高频快捷入口（含 `/unslop`），开局常驻前缀从原来的 `17 KB` 砍掉近 9 成；同时 `bro + unslop`（「说人话 + 去 AI 味」）已在 Antigravity 与 Codex 两端设为**全局默认常驻**，哪怕普通直通问答也会自动遵守。
2. **用“语义前置门槛”替代正则猜词**：平时你经常语音转写、用口语表达复杂意图（比如“帮我看看怎么删掉50%代码还提升200%性能”），正则关键词会误判或跟 `poteto-mode` 自带路由冲突；现在只在外门做一次语义分诊，**真正进入后完全让 `poteto-mode` 自己按官方剧本选技能**，各管一段、互不打架。
3. **Antigravity 与 Codex 同源双端对齐**：通过纯净适配表 `~/.gemini/config/pstack-adapters/antigravity.md` 和 `~/.gemini/config/pstack-adapters/codex.md`，两边共用同一套官方 `v0.15.50` 技能，不再有 Claude 工具名翻译污染。
4. **4 条防无限审计死循环硬熔断**（写死在 `~/.gemini/config/plugins/pstack/rules/pstack-router.md` 与 `~/.codex/AGENTS.md`）。
5. **子代理“防总控套娃 + 保手艺质量”双层分流**：派出去干切片活的子代理自动跳过顶层 `poteto-mode` 大剧本、二次 `swarm/arena` 裂变与额外审校轮次；同时 `pstack-router.md` 和 `AGENTS.md` 内置 `26` 个冷库手艺/领域/原则索引，确保子代理按场景精准按需激活（TS 规范、根因排查、性能压测防假提速、`tdd`、文档去 AI 味等），绝不因省套娃而降质。

---

## 二、4 条“防互相堆垒死循环”硬熔断（直接管住审计失控）

吸取昨天 `codex-audit` 从 `v1` 滚到 `v10`、耗时 3 小时的教训，现在所有端统一执行这 4 道锁：

1. **最多 2 轮封顶**：第 1 轮做全量Scoped 审查；修完后第 2 轮**只准复验第 1 轮修过的问题 + 这次新改代码有没有引入新的 P0 回归**，严禁第 2 轮新开无关边缘议题。第 2 轮仍不收敛，立刻停手把分歧交给你拍板。
2. **只有带实测证据的 P0 才准阻塞（判 `FAIL`）**：只有可复现的崩溃、数据/数学静默算错、安全越权、明确验收标准破坏，且**附带真实运行/命令证明**才算 `P0`；风格建议、老版本理论假设风险、预防性重构统统归入不阻塞的 `P1/P2` 建议列表。
3. **只读审查员禁止套娃**：当 Codex（`-s read-only`）或子代理（`independent-evaluator` / `interrogate`）以**只读审计**身份出场时，**绝对不启动 `poteto-mode`，也不再派下游第三方模型二次复审**，只给一次性干净结论。
4. **CI 门禁准入红线**：遵循官方 `correct` 原则——只有**真实复发 ≥ 2 次的 P0 故障**、且经你明确同意，才允许升级成新 CI / linter 检查；禁止每次审完顺手往 CI 堆新规矩。

---

## 三、结合你平时习惯的 7 套官方黄金组合拳

平时你不用死记技能名，**按下面这些自然大白话问，系统就会自动打出对应组合拳**：

### 组合 1：只有一个模糊大想法 / 提示词还不够深
- **适用场景**：比如刚开新项目、想接多模型 Agent 工作流、觉得“我总觉得还能更高级，但说不清具体该怎么要求它”。
- **组合路径**：`sharpen`（或术语没对齐时先 `reframe`）→ 你确认目标与验收边界 → 再进 `poteto-mode`。
- **真实口语示例**：
  - `“帮我想透一下：我想给创作者画布做个全自动拼接成片的 Agent，但不知道哪些边界没想清楚，先别写代码。”`
  - 或主动点名：`/sharpen 帮我把下面这个需求打磨得更专业、更有验收深度：……`

### 组合 2：新项目打地基 / “删掉 50% 代码还更稳”的大重构
- **适用场景**：立骨架、定数据边界与围栏、重做老旧代码结构。
- **组合路径**：`poteto-mode` → 自动拉 `architect` 先画类型/模块边界（争议大时调 `arena` 跑 2～3 个不同方案赛马择优）→ 拆独立工作树写手并行改 → `interrogate` 实证把关。
- **真实口语示例**：
  - `“先别急着写逻辑，把整个项目架构、数据边界、并发隔离和验收围栏先搭好，如果把冗余代码砍掉一半怎么设计最优？”`

### 组合 3：高审美动态 UI / 液态动效打磨（不拼凑廉价 CSS）
- **适用场景**：你抓细节、看动效流畅度、要“边写边看截图/录屏对比”。
- **组合路径**：`poteto-mode` → 自动进 `prototype` / `visual-parity` 剧本 → 做多个可交互切换原型 + 真机浏览器截图/逐帧看动态，对照 `principle-experience-first`（体验优先）把关。
- **真实口语示例**：
  - `“这个界面光影和按钮动态太廉价了，先按参考做两版能跑起来的原型挂上去对比，把动态交互调顺了再合进来。”`

### 组合 4：只要真相，暂时绝对不动代码（查日志 / 查数据完整性 / 排错）
- **适用场景**：怀疑数据采集丢包、怀疑训练卡死还在假跑、查历史为什么这么写。
- **组合路径**：`poteto-mode`（`investigation` 剧本）→ 并行调 `how`（查现在怎么跑）+ `why`（查 Git 提交历史为什么这么定）+ 原始日志/DB 实证。
- **真实口语示例**：
  - `“先别改任何代码！帮我把实盘数据采集到底有没有中断查清楚，拿出原始数据库和日志证据。”`

### 组合 5：Antigravity 写 + Codex（或异构模型）冷审的 2 轮终结组合
- **适用场景**：核心资金/数学计算、全局架构改造、大分支上线前。
- **组合路径**：Antigravity 主执行走完 `poteto-mode` + `no-comments`（清理废话注释）→ 调外部 `codex exec -s read-only` 跑第 1 轮独立盲审 → Antigravity 修完所有 P0 → 第 2 轮仅复验 P0 修复与新 diff，直接收口。
- **真实口语示例**：
  - `“按 2 轮熔断规矩做完这波改造，然后用 Codex 做一次只读冷审，修完真实 P0 复验一次就收工。”`

### 组合 6：大迁移 / 过夜无人值守 + 第二天快速对齐
- **适用场景**：多包迁移、长时批处理跑测。
- **组合路径**：`poteto-mode` → `figure-it-out`（建可审计假设循环）+ `show-me-your-work`（关键决策落 `.tsv` 账本）→ 你第二天回来喊 `/ketchup` 一眼看懂变了啥、等哪个决策。
- **真实口语示例**：
  - `“先把边界定好，晚上持续把这几个模块迁完并保留决策账本，跑通真测试再收尾。”`（第二天回来看：`/ketchup`）

### 组合 7：产品经理 / 写硬核 PRD / 产品方案与路线图
- **适用场景**：从 0 到 1 写功能 PRD、重构核心产品流程、拆解分期路线图、或做无先例交互取舍（不写代码但要求逻辑极硬）。
- **组合路径**：
  1. `reframe` + `sharpen` + `in-your-own-words`（把直觉翻成行话，逼出隐藏前提、Non-Goals 与真实验收口径）；
  2. 涉及现有产品时：`investigation` + `how` / `why`（先查现状与历史约束，不拍脑袋）；
  3. `poteto-mode` + `principle-experience-first` + `principle-redesign-from-first-principles`（交互分歧用 `arena` 多方案赛马或 `prototype` 出可点原型验证，分期规划用 `multi-phase-plan` / `figure-it-out`）；
  4. `interrogate`（受 2 轮熔断约束，专打流程断层、漏掉的空状态/异常态、假指标）+ `technical-writing` + `unslop`（删光空洞套话，只留研发和 QA 能直接落地的规格）。
- **真实口语示例**：
  - `“给我写一份这个新功能的完整产品 PRD，先别瞎编，把现状、Non-Goals、主流程、异常边界态、分期路线图和可验收指标写透，然后挑一遍刺去水成稿。”`
- **边界提示**：这套组合专攻**硬核产品规格、交互取舍、信息架构与路线图**；涉及外部市场行情、竞品定价或用户调研事实时，仍需联网检索或由你提供真实业务数据打底。

---

## 四、官方 59 个技能与 22 套剧本全清单

> 平时你只需记住上面 7 套组合和 7 个常用入口（`/poteto-mode`、`/sharpen`、`/reframe`、`/interrogate`、`/bro`、`/unslop`、`/ketchup`），下面其余 52 个官方技能都会在需要时被 `poteto-mode` 按路径从 `~/.gemini/config/pstack-official/skills` 按需读取。

<details>
<summary>点击展开：35 个官方功能技能 + 22 套剧本 + 24 条工程原则完整对照</summary>

### A. 35 个工作/专业技能（按用途分组）
- **总控与配置（3）**：`poteto-mode`（总入口与剧本路由）、`setup-pstack`（模型角色表配置）、`poteto-help`（不会用时查路由与用法，只回答不动手）
- **需求深化与重塑（3）**：`sharpen`（挖深需求与外部验收，重写提示词）、`reframe`（给口语匹配 8~12 个专家术语并重写）、`in-your-own-words`（复述确认目标避免理解偏差）
- **理解代码与历史（4）**：`how`（查现在怎么跑、归属哪一层）、`why`（查 Git 历史为什么这样设计）、`teach`（并行跑 how+why 讲透给你）、`recall`（从聊天记录重建进度上下文）
- **设计与并发（3）**：`architect`（写前定类型、签名、数据形态和边界）、`arena`（派 N 个独立候选赛马并嫁接最优解）、`swarm`（分片并发覆盖多个目录或竞态测试）
- **验证、性能与审查（7）**：`tdd`（低成本真实路径红→绿测试）、`interrogate`（多模型对抗审查，仅保留运行证明的发现）、`blast-radius`（查改小地方的下游爆炸半径并实跑验证）、`benchmark-checklist`（防缓存/假提速/跑偏的性能数字安检）、`no-comments`（调用 `comment-sicko` 清理无用叙述与兜底注释）、`statechart`（TLA+ 状态机查并发死锁/竞态并画最短反例图）、`typescript-best-practices`（TS/TSX 类型纪律）
- **造项目专属测试/形式化验证技能（4）**：`create-verification-skill` / `maintain-verification-skill`（生成并维护像真人一样驱动应用的端到端验证技能）、`create-formal-verification-skill` / `maintain-formal-verification-skill`（生成并维护高危并发/状态机的形式化验证技能）
- **长任务、沟通与沉淀（8）**：`figure-it-out`（大工程实验假设与可审计执行手册）、`show-me-your-work`（生成一步一条的 `.tsv` 决策账本）、`correct`（同错 ≥2 次升级成架构/类型/lint 门禁）、`reflect`（从本次会话提炼经验改技能）、`automate-me`（把你的个人工作习惯固化成专属 `-mode` 技能）、`bro`（把上一条专业回复翻译成短平快人话）、`ketchup` / `ketchup-video`（汇报离开这段时间干了啥、有哪些拍板项）、`unslop`（砍掉文字里的 AI 味空话）、`technical-writing`（正式文档/RFC 标准）、`make-bot-ui`（给自动化机器人生成管理看板界面）

### B. 22 套内置剧本（`poteto-mode` 自动匹配）
`investigation`、`bug-fix`、`feature`、`refactoring`、`perf-issue`、`prototype`、`visual-parity`、`hillclimb`、`runtime-forensics`、`trace-forensics`、`eval`、`authoring-a-skill`、`figure-it-out`对应长流程（`autonomous-run`、`multi-phase-plan`、`session-pickup`、`pause-safely`）、PR 流水线（`opening-a-pr`、`babysit`、`shipping`、`autopilot-full`、`autopilot-stack`、`worktree-cleanup`）。

### C. 24 条工程原则（对话中可直接点名约束 AI）
1. `principle-attack-the-premise`（同一前提连错两次必须停手质疑前提本身）
2. `principle-boundary-discipline`（只在外边界做校验解析，内部信类型和纯函数）
3. `principle-build-the-lever`（重复/非平凡改造先写可复跑脚本工具，别纯手工硬改）
4. `principle-encode-lessons-in-structure`（讲第二遍的教训就写进代码/lint/测试，不靠多写文字）
5. `principle-exhaust-the-design-space`（无先例交互/架构做 2~3 个原型横比后再定）
6. `principle-experience-first`（体验优先于实现省事）
7. `principle-explain-the-number`（报任何性能/评测数字前必须解释瓶颈与排除假信号）
8. `principle-fix-root-causes`（修第一个出错源头，不为非法状态打遮羞补丁）
9. `principle-foundational-thinking`（先定核心数据结构与并发共享边界）
10. `principle-guard-the-context-window`（大输出和广域侦察丢给子代理，主线程只留摘要）
11. `principle-laziness-protocol`（偏向删代码和最小改动，反对过度封装）
12. `principle-make-operations-idempotent`（命令和生命周期步骤必须可重入）
13. `principle-migrate-callers-then-delete-legacy-apis`（同波次迁完调用方直接删旧接口，不留兼容壳）
14. `principle-minimize-reader-load`（压扁单调用者无用包装，缩小可变状态范围）
15. `principle-model-the-domain`（用状态机/注册表消灭散落各处的 `if/else`）
16. `principle-never-block-on-the-human`（可逆工作做完汇报，别一步三请示）
17. `principle-outcome-oriented-execution`（大重构直奔终态架构，别为了中间态写一堆废代码）
18. `principle-prove-it-works`（拿真实输出证明有效，禁止“能编译=做完了”）
19. `principle-redesign-from-first-principles`（新需求进来按第一天就该这么长重构）
20. `principle-separate-before-serializing-shared-state`（并发冲突先拆物理目录/worktree，再谈加锁）
21. `principle-sequence-verifiable-units`（拆成每步都可单独验收的最小交付单元）
22. `principle-subtract-before-you-add`（先删死代码和多余校验，再往上写新东西）
23. `principle-test-behavior-not-implementation`（测外部可观测行为，别锁死内部实现细节）
24. `principle-type-system-discipline`（让非法状态在类型层直接无法表达）

</details>

---

## 五、原作者 Lauren Tan 总结的最常见踩坑（直接避雷）

1. **别一上来自己列一长串技能名**（例如自己写“先 `/architect` 再 `/arena` 再 `/interrogate`”）：这会打乱 `poteto-mode` 原定顺序。只管说清**目标、验收标准和约束**。
2. **别一开口就先给自己的猜测病因**：你猜错方向时，AI 会被你的话带偏去那个文件里瞎转。先让它自己复述/查因，再补充你的怀疑。
3. **别对着一份“还没代码”的空计划搞重度对抗审计**：争议设计先做 2 个最小可运行原型拿出来对比，别光靠脑补互相杠。
4. **不要让两个并发代理写同一个目录**：必须用隔离 worktree。
5. **“编译通过 / 单测全绿”不等于完成了**：要求看真实命令输出、真实页面效果或真实入库结果（`prove-it-works`）。
6. **不要用 `/arena` 当并发分工工具**：`/arena` 是让 N 个人做**同一道题**赛马择优；按目录/模块分工并汇总报告用 `/swarm`。

---

## 六、常用维护命令（平时几乎不用管，出事自检用）

```bash
# 1. 查看 Codex 与全局 Hook 健康状态
which codex && codex --version
antigravity-hook-check

# 2. 只读体检临时文件/worktree 膨胀情况，与立即手动清理
antigravity-hygiene --dry-run --prune-tmp --prune-worktrees
antigravity-hygiene --apply --prune-tmp --prune-worktrees --log-file ~/.gemini/antigravity/hygiene.log
```
