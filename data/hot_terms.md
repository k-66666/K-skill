# 时效词库 + 模型档案

> 给写作 Skill 用的背景库，不进正文，也不对外发布。
> 更新方式：每天收帖后按 `ai-material-ingest` 第 8–10 步追加，只收能核实的词，查不到的标“传闻”或不写。
> 用法：黑话、代号、模型档案可以长期复用；**仅时效性模式**的具体事件受“提问前 6 小时内首发/重大进展”约束；半时效性可使用近期旧闻作为角色背景，但不能声称刚刚发生。

## 一、时效词（按日期）

### 2026-11-22 · 热点雷达快照（JST，用户提交，未逐条独立核实）

- **[完整归档：21 条近期热点、时间、浏览量快照、原帖URL与传闻隔离](hotspots/2026-11-22.md)**。**先读完整归档再写半时效性，不能只拿词名硬造梗**。
- **Tesla / FSD v15**：Reality View、reality revisualizer、GTA 式可视化、天空箭头、AI4 TRIP、25倍关键安全场景（厂商声称）；Elon 的 XV / Tesla SI、实时AI视频、轨道太阳能与算力现金流讨论。
- **Claude / 数学**：Alpöge、黎曼猜想、Lean FRO / Mathlib Initiative、约 1700 万行证明库；须区分研究者声称/公开代码/编译与数学界认可，不可直接喊“绝对证明”。
- **Google / 编程**：Antigravity 全员重置 Gemini 额度、缓存优化约22%（Varun 原帖口径）；Neon + AGY CLI、AA Coding Agent Index、SWE-sweep；Logan 建议用 Carbon/Neon 而非 Argon。
- **OpenAI / 模型口碑**：GPT-6.2 Astra(Max) Agent Arena 编程分 1338 对上代1288、写作/翻译用户确认率 91.2%→85.9%（Arena 评测口径）；Greg 讨论 AI 生成游戏及 alignment 榜单。
- **本地模型**：Inkling 2 Mini、26.4B 总/3.4B 激活/约20GB权重与 32GB M5 Pro SVG 样例；Qwen 3.8 27B 作为单次社区对照，不能据此断言整体胜负。
- **传闻隔离**：Lean 编译器“桩程序”、Gestalt 认领 Inkling 2 / GLM 5.5、Claude Saga 6 2294 PS 图、Alpöge 的 Navier-Stokes 结果；以及 Grok 4.8、Krypton、GLM 5.5 发布时间等未核验内容，**不得写成官宣**。
- **半时效创作原则**：先读本词库 + `data/hotspots/` 最近 7 天归档；选仍在圈里热议的具体角色 → 找该版本独有的能力、额度、榜单/用户差异 → 写一个自然反应或冲突 → 删掉解释笑点的尾巴。不是把型号塞进万年通用笑话里。

### 2026-11-21

- **ANT**（股票代码）：Anthropic 的纳斯达克代码。11/19 上市，发行价 83 美元，首日收 97.17。来源：新浪财经。
- **开盘即巅峰**：新股开盘冲高、全天回落的走势。Anthropic 盘中市值破 2 万亿美元，只维持约 7 分钟。来源：智源社区、新浪财经。
- **费半**：费城半导体指数。11/21 单日跌 10.73%，一周跌 17.13%，30 只成分股全跌。来源：TechWeb。
- **回调区间**：指数较前高回撤 10% 的通行说法，标普这周已进入。来源：TechWeb。
- **AMA**：Ask Me Anything，Reddit 公开问答。混元团队 11/21 凌晨做了 120 分钟首次 AMA。来源：腾讯新闻。
- **Linger**：DeepSeek 前 V1 作者张博（Tony Zhang）的新公司，做个人 Agent，优先电脑端。来源：智源社区/新智元。
- **个人 Agent**：直接操作用户本地网页、邮箱、日历的桌面型智能体，和手机 App 路线相对。
- **engram 参数**：混元 hy4 flash 的 224B 总参数里，64B 是 engram 参数。来源：南都。

### 语料内常见代号（待逐条补官方核实）

- **GPT-6.2 Astra / Sol**：OpenAI 11/17 发布，官方称迄今对外最强。语料口径：Sol 单任务成本降到原来 15%、定价 2/10 美元；Astra 偏科，写代码没进步、幻觉率高。
- **Gemini 4 Neon / Carbon**：谷歌模型线。语料口径：Neon 官方说比 Carbon 便宜 32%，按 Carbon 原价 4/20 算；Carbon 现价 2/10 且折扣到 11/30，Neon 3/15。
- **Claude Fable 5.2、Opus 5.5**：Anthropic 模型线，语料反复出现，参数待补。
- **Gestalt**：语料里的神秘模型，帖子称已确认是 Contra Labs 的美国团队，待一手核实。

## 二、模型档案

### hy4 系列（腾讯混元）

- **hy4**：11/4 发布，AA 智能指数中国模型第二、Agent Arena 开源第一，首次带视觉理解。
- **hy4 flash**：11/16 发布、11/20 开源。224B 总参数（含 64B engram）；输入 0.5 元/百万 token、输出 2 元、缓存命中 0.02 元；单任务成本约 hy4 的 1/20，盲测 0.26 元/任务。
- **hy4-mini、Flash-Lite**：11/21 AMA 确认在路线图；考虑 24B–31B 稠密小模型。

### GPT-6.2（OpenAI）

- 11/17 发布 Astra 与 Sol，官方称迄今对外最强。语料：Sol 成本 15%、2/10 美元；Astra 幻觉 59%、问答跌 14 分（语料口径，待复核）。

### Gemini Carbon / Neon（谷歌）

- 语料：Neon 便宜 32% 是按 Carbon 原价 4/20 算的；现价 Carbon 2/10（至 11/30），Neon 3/15；AA 口径单任务成本低 17%、速度快 40%。
