---
name: ai-material-ingest
description: "把用户每天收集的混合博主AI科技X帖子（Excel/CSV/JSONL）去重、归属作者、标签分类、导入素材库并更新四套写作Skill索引。"
---

# 每日 AI 帖子混合素材整理（管理 Skill）

如果用户说“更新我的 AI 素材/新增这100条”，按以下流程：

1. 将用户提供的文件保存至仓库 `data/incoming/`，使用不同日期时间的文件名。不改原始文件。
2. 先执行 `python scripts/import_posts.py --input data/incoming` 预览，不要马上覆盖旧库。
3. 检查报告中新增/重复/无作者/可疑截断数。没有作者的内容放“未确认作者”，不得按类似兴雨的语气归到兴雨名下。
4. 合理时执行 `python scripts/import_posts.py --input data/incoming --apply`，触发索引更新；执行 `python scripts/verify.py`。
5. 复核异常样本、代表性新写法和过去数据的相似点。只有证据足够时再编辑 `.agents/skills/ai-*/references/style-deep-dive.md` 与 Few-shot；不能一批100条就机械改写四套风格规范。
6. 报告：新增加入数、重复数、作者未确认数、话题/写法标签分布、值得人工看的新机制和最新本地查重样例。
7. GitHub 仓库仅是素材版本管理与索引同步，不等于调整基础模型参数。用户写原创 X 文案时依然要独立构思、查新闻事实、公开参考来源，并避免复制具体原帖桥段。

## 文件格式

优先：`正文`（必需）、`原帖链接`、`作者`、`发布时间`、`浏览量`、`点赞`。

Excel 允许多个 sheet 混合。作者缺失可以用 X 原帖永久链接里的账号名推断；若只有文字，不要瞎猜作者。对于 TXT/MD，多个帖子用单独一行 `---` 作为分隔，不要靠空行切帖。
