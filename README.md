# AI X Writing Skills · GitHub + Codex 私有工作区

当前提供：**4 套作者写法 Skill + 1 套每日素材管理 Skill + 1 套主控 Skill + 1 套 humanizer + 3 套辅助 Skill（共 10 套）**，从用户已有 3497 条帖子作为初始素材。后续不同博主的投稿可以直接混在一张 Excel 中，不要求提前分类。

## 一次安装

1. 打开 https://github.com/new ，新建仓库 `AI-X-Writing-Skills`，务必设为 **Private**。新仓库不要勾选 README、.gitignore 或 License（空仓库更容易第一次推送）。
2. 将整个本压缩包解压到 Windows 的固定文件夹，例如 `D:\AI-X-Writing-Skills`。要保留隐藏目录 `.agents` 和 `.github`。
3. 电脑上安装 Git（推荐 Git for Windows），已能在终端运行 `git --version`。Codex CLI 或 Codex Desktop 需要单独安装并登录。
4. 双击 `初次上传到GitHub.cmd`，按提示填写仓库地址（默认 `https://github.com/k-66666/AI-X-Writing-Skills.git`，使用不同账号请修改），登录 GitHub 完成一次上传。
5. 在 GitHub 仓库 `Settings → Actions → General → Workflow permissions` 中确认 Actions 允许**读写仓库内容**（Read and write permissions）。如果是组织仓库，需遵守组织权限策略。仓库 Actions 必须启用。
6. 在 Codex 中打开刚才解压并初始化的仓库文件夹。仓库的 `.agents/skills/` 中已放好四个写作 Skill，另有管理 Skill。必要时重新打开 Codex 项目，让技能被发现。Codex Cloud 的技能发现可能与本地不同，可明确要求读取目标 `SKILL.md`。

**为什么私有？** 原始帖子数据库、内部笔记以及你未来积累的原创文案属于你的工作资料，不建议放到公开仓库。

## 每日更新（两种方式）

**A：继续每天发给 ChatGPT（适合你）**

把混合 Excel 发到 ChatGPT，说“将这些素材增量更新到我的 GitHub `AI-X-Writing-Skills` 仓库”。在 GitHub 已连接且对该仓库有写权限时，可以将新素材转成 JSONL 文件提交到 `data/incoming/`。仓库的 GitHub Actions 随后自动去重、分类、更新本地查重索引；然后在 Windows 上执行 `git pull` 获取新版本。对 GitHub 的实际提交必须经当前对话发起；**不是后台一直监听聊天附件**。

**B：直接上传到 GitHub（最稳）**

打开仓库 `data/incoming/` → Add file → Upload files → 选今天的 Excel → Commit。GitHub Actions 自动更新数据库和索引。你也可以在本地复制文件至 `data/incoming/`，执行 `git add data/incoming && git commit -m "新增混合素材" && git push`。

**每天新增会自动做什么？** 按 URL / 正文去重、从可核对的原帖链接提取作者、对未知作者保留“未确认作者”、按规则标注写法/消息类型、更新全部四套 Skill 的检索库、生成日报。它**不会自动以模型智能深度理解每一条，也不会自动训练模型权重**；抽选高质量 Few-shot、修改风格规则仍需经常人工或 Codex 辅助复核。

## Codex 更新

打开本项目文件夹，然后 `git pull --ff-only`。如果习惯 Codex CLI，双击 `同步并启动Codex.cmd` 可以同步后尝试启动。Codex Desktop 用户可以先从 GitHub Desktop Pull，再打开此项目文件夹。

## 实用命令

```powershell
python scripts/import_posts.py --input data/incoming               # 只预览
python scripts/import_posts.py --input data/incoming --apply       # 写入、更新全部查重库
python scripts/verify.py                                          # 校验索引
python .agents/skills/ai-xingyu/scripts/search_sources.py --query "GPT 额度" --limit 5
python .agents/skills/ai-xingyu/scripts/check_overlap.py --text "这是一段用于检查的原创候选文案，包含足够长度的中文文字。" --top 5
```

需要 Python 3.10+；解析 Excel 时安装 `python -m pip install openpyxl==3.1.5`。GitHub Actions 会自动安装此依赖。

## 已知限制

- 旧 Excel 中大量截断、前缀和互动数字杂质，保留原始内容供回溯；自动标签是启发式结果，不能代表人工逐条精读。
- 目前相似检测以字面匹配与局部结构为主；无法证明“全网原创”，尤其无法自动识别所有换皮梗。
- 从帖子或截图识别作者有不确定性：有原帖固定链接的可提取账号名，但引用别人的链接不是作者证据；无可靠身份时不胡猜。
- GitHub Actions 自动更新的是数据与索引，**不会**让 Codex 在云端即时同步到你本地 Windows；本地仍需 Pull。
- 不要把任何 API 密钥、Cookie、密码或其他私有凭证放进 Excel 或仓库。

## Gemini Skills 安装（网页/手机应用）

本仓库的 10 套技能都位于 `.agents/skills/<name>/SKILL.md`。

**Gemini Apps（Skills 页面）：** 先在仓库根目录执行 `python scripts/package_gemini_skills.py`，会输出 `dist/gemini-skills/` 下**每个 Skill 一个独立 zip**。打开 Gemini → Customize → Skills → Create → Upload，分别上传对应 ZIP 并启用（ZIP 根目录必须有 SKILL.md）。推荐 `x-ai-banger` 为唯一成稿主控；其余按需辅助。更新 GitHub 不会自动更新 Gemini 已上传的技能，修改后需要 Replace skill。

**Gemini CLI / Codex 本地项目：** 拉取仓库后在仓库目录工作；Gemini CLI 支持识别 `.agents/skills/`，可用 `/skills list` 检查，必要时 `/skills reload`。CLI 也可用 `gemini skills install <repo-url> --path .agents/skills/<skill-name>` 分别安装（私有仓库需要本地已具备相应 Git 访问凭据）。本地执行查重和导入脚本仍需 Python 3.10+。

注意：Gemini Apps 的 Skill 上传支持指令与参考文件，但**不支持脚本对外部网站发起网络请求**，也不能依靠上传 Skill 让它自动监控 X、调用 GitHub 写权限或静默运行本地 Python。事实/时效核验需要当前对话可用的搜索工具；素材入库/查重脚本可通过本地 Codex、Gemini CLI 或手动工作流执行。
