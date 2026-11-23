#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""x-ai-banger 草稿自检（增强版）：
1. 排版、字数、emoji、禁用词、机器对仗（智能识别列表体/对比体/选项体，避免误判连排）
2. AI 微评论起手式 & 公众号结论腔尾句检测（基于 3714 条真实语料反推）
3. 批内两两自查重（剥离公共模型名后防同一角度/句式来回注水）
4. 果汁仙人自身历史原帖查重（剥离公共模型名后，防把博主自己发过的 162 条老梗换壳重写）

用法:
    python lint_draft.py --file 草稿.txt
    python lint_draft.py --text "一条帖子"
    多条帖子用单独一行的 --- 或 === 分隔，或用 ```text 代码块包裹
"""
import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
SELF_CORPUS = HERE / "references" / "all_original_tweets.txt"
DELIVERED_CORPUS = HERE / "references" / "delivered_history.txt"

BANNED = [
    "首先", "其次", "总之", "综上", "赋能", "闭环", "抓手", "矩阵",
    "值得关注", "值得一提", "毋庸置疑", "翻译一下", "说到底", "本质上", "归根结底",
]

AI_OPENERS = [
    re.compile(r"^(?:刷到一个很有意思|看了一圈.{0,12}(?:发现|定位|节奏|动作)|最近发现一个(?:特别|挺)?(?:现实|有意思)|突然发现一个.{0,8}趋势|今天看到个挺真实|对比了(?:一下|几家))"),
]

AI_CLOSERS = [
    re.compile(r"(?:才是真正.{0,15}的关键|踩得比以前稳多了|省事多了|省心太多|越来越明显了|最硬的税|关键时刻越值钱|保质期.{0,10}算的|全坐在同一张牌桌上|比谁都积极)[！!？?。…\s]*$"),
    re.compile(r"一边.{2,18}一边.{2,18}[！!？?。…\s]*$"),
]

# 允许连续换行不空行的合法列表体/对话体行特征（如：上午：/中午：、A. / B.、虚假的/真正的、→、老板：/工程师：）
LIST_LINE_PAT = re.compile(
    r"^(?:[A-Da-d][\.\、\s：:]|(?:上午|中午|下午|晚上|早上|凌晨|前天|昨天|今天|明天)[：:]|(?:虚假的|真正的).+[：:]|.+[→＞>].+|[\u4e00-\u9fa5A-Za-z0-9]{1,8}[：:])"
)

# 剥离公共模型名/厂商名，避免仅因为提到同一个模型名而误报查重
MODEL_NOISE_RE = re.compile(
    r"(?i)(?:gpt[-\s]?\d+(?:\.\d+)?(?:\s*(?:astra|sol|max|pro|mini|flash))?|"
    r"gemini(?:\s*\d+(?:\.\d+)?)?(?:\s*(?:neon|carbon|argon|hydrogen|krypton|ultra|pro|flash))?|"
    r"claude(?:\s*(?:code|desktop|cli|fable|opus|sonnet|saga))?(?:\s*\d+(?:\.\d+)?)?|"
    r"fable\s*\d+(?:\.\d+)?|opus\s*\d+(?:\.\d+)?|antigravity|agy\s*cli|ai\s*studio|"
    r"openai|anthropic|google|deepmind|deepseek(?:\s*v?\d+(?:\.\d+)?)?|qwen(?:\s*\d+(?:\.\d+)?)?|"
    r"glm(?:\s*\d+(?:\.\d+)?)?|inkling(?:\s*\d+)?(?:\s*mini)?|gestalt|grok(?:\s*\d+(?:\.\d+)?)?|"
    r"cursor|codex|tesla|fsd(?:\s*v?\d+)?|lean|mathlib)"
)

NOT_X = re.compile(r"不是[^。！？\n]{0,25}而是")
EMOJI = re.compile("[\U0001F300-\U0010FFFF\u2600-\u27BF\u2B00-\u2BFF]")

# 正向爆款基因抓手检测（4大抓手至少命中1项，拦截温吞空泛的“假半时效”）
VIRAL_NUM_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:%|刀|美元|美金|块|元|倍|分|小时|分钟|秒|天|年|月|号|万|亿|GB|TB|B|x|X|个|次|行|轮|家|款|条|张|台|步|字)|"
    r"\$\s*\d+|[一二三四五六七八九十百千万两]+\s*(?:万|亿|千|百|十)?\s*(?:块|元|刀|美金|倍|天|年|个小时|分钟|秒|个|次|行|轮|家|款|条|张|台|步|字))"
)
VIRAL_CLASH_RE = re.compile(
    r"(?i)(?:vs|平替|吊打|秒了|秒杀|拉爆|按着打|尾灯|堵在泉水|反超|碾压|切断|剔除|取代|抢|达里奥|dario|tibo|老马|马斯克|奥特曼|梁文锋|梁圣|老黄|黄仁勋|varun|logan|theo|@grok)"
)
VIRAL_PAIN_RE = re.compile(
    r"(?:封号|封禁|额度|重置|\+86|梯子|白嫖|会员|订阅|降智|反代|土区|美区|申诉|风控|缓存|套牢|破发|算力|显存|HBM|卡脖子|投毒|木马|报错|回滚|删库|drop|验证码|计费|扣费|涨价)"
)
VIRAL_SKELETON_RE = re.compile(
    r"(?:[A-B][\.\、：:]|二选一|四选一|好消息|坏消息|虚假的|真正的|第一档|第二档|我[：:]|冷知识[：:]|突发.{0,4}消息|不懂就问|问个问题|问个现实的问题|说个暴论|众所周知|不是哥们|WTF|卧槽|亲爱的)"
)


def split_posts(raw):
    fences = re.findall(r"```(?:text|md|markdown)?\s*\n(.*?)\n```", raw, re.S | re.I)
    if fences:
        return [p.strip() for p in fences if p.strip()]
    parts = re.split(r"^\s*(?:---|===)\s*$", raw, flags=re.M)
    return [p.strip() for p in parts if p.strip()]


def clean_for_ngram(text, strip_models=True):
    s = MODEL_NOISE_RE.sub("", text) if strip_models else text
    return "".join(ch for ch in s.lower() if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")


def ngrams(s, n=3):
    if len(s) < n:
        return {s} if s else set()
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def load_self_tweets():
    if not SELF_CORPUS.exists():
        return []
    raw = SELF_CORPUS.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"^=== #\d+.*?===$", raw, flags=re.M)
    tweets = []
    for b in blocks[1:]:
        t = b.strip()
        if t:
            c = clean_for_ngram(t, strip_models=True)
            if len(c) >= 15:
                tweets.append((t, ngrams(c, 3), ngrams(c, 4)))
    return tweets


def load_delivered_tweets():
    if not DELIVERED_CORPUS.exists():
        return []
    raw = DELIVERED_CORPUS.read_text(encoding="utf-8", errors="ignore")
    blocks = split_posts(raw)
    tweets = []
    for t in blocks:
        c = clean_for_ngram(t, strip_models=True)
        if len(c) >= 15:
            tweets.append((t, ngrams(c, 3), ngrams(c, 4)))
    return tweets


def append_delivered(posts):
    DELIVERED_CORPUS.parent.mkdir(parents=True, exist_ok=True)
    existing = DELIVERED_CORPUS.read_text(encoding="utf-8", errors="ignore") if DELIVERED_CORPUS.exists() else ""
    existing_keys = {clean_for_ngram(p, strip_models=False) for p in split_posts(existing)}
    added = 0
    with DELIVERED_CORPUS.open("a", encoding="utf-8") as fp:
        for p in posts:
            k = clean_for_ngram(p, strip_models=False)
            if k and k not in existing_keys:
                existing_keys.add(k)
                fp.write(f"\n---\n{p.strip()}\n")
                added += 1
    return added


def is_valid_list_run(consec_lines):
    """判断连续无空行的多行是否属于合法列表体/对比体/对话体"""
    if len(consec_lines) < 2:
        return True
    matched = sum(1 for l in consec_lines if LIST_LINE_PAT.match(l.strip()))
    return matched >= len(consec_lines) - 1


def check(post, max_chars, max_line, self_tweets, delivered_tweets=None):
    probs = []
    chars = len(re.sub(r"\s+", "", post))
    if chars > max_chars:
        probs.append(f"字数 {chars} > {max_chars}")
    lines = [l.strip() for l in post.split("\n") if l.strip()]
    if not lines:
        return ["空帖"], chars
    long_lines = [(i + 1, len(l)) for i, l in enumerate(lines) if len(l) > max_line]
    if long_lines:
        probs.append("单行过长(建议拆成两句空行): " + "，".join(f"第{n}行{ln}字" for n, ln in long_lines))

    # 检查连续无空行（豁免合法列表体/对比体/对话体）
    cur_run = []
    bad_runs = []
    for l in post.split("\n"):
        if l.strip():
            cur_run.append(l.strip())
        else:
            if len(cur_run) > 1 and not is_valid_list_run(cur_run):
                bad_runs.append(len(cur_run))
            cur_run = []
    if len(cur_run) > 1 and not is_valid_list_run(cur_run):
        bad_runs.append(len(cur_run))
    if bad_runs:
        probs.append(f"连续 {max(bad_runs)} 行没空行（非列表体）")

    emo = len(EMOJI.findall(post))
    if emo > 3:
        probs.append(f"emoji {emo} 个 > 3")
    hits = [w for w in BANNED if w in post]
    if hits:
        probs.append("禁用词: " + "、".join(hits))
    if "——" in post:
        probs.append("书面破折号 ——")
    if NOT_X.search(post):
        probs.append("not-X-but-Y 对仗")
    if "**" in post:
        probs.append("Markdown 粗体")

    # AI opener / closer checks
    first_line = lines[0]
    for pat in AI_OPENERS:
        if pat.search(first_line):
            probs.append(f"AI微评论起手式: {first_line[:18]}")
            break
    last_line = lines[-1]
    for pat in AI_CLOSERS:
        if pat.search(last_line):
            probs.append(f"AI总结/对称尾句: {last_line[:22]}")
            break

    # 正向爆款抓手检查（数字/账单、人物/竞品对撞、国内生存痛点、强反差骨架 至少具备其一）
    has_hook_gene = (
        bool(VIRAL_NUM_RE.search(post))
        or bool(VIRAL_CLASH_RE.search(post))
        or bool(VIRAL_PAIN_RE.search(post))
        or bool(VIRAL_SKELETON_RE.search(post))
    )
    if not has_hook_gene:
        probs.append("缺少爆点抓手(无具体数字/人物竞品冲突/用户痛点/强反差骨架，疑似温吞空泛稿)")

    # Check against Guozhi Xianren's own 162 past tweets (excluding model names)
    if self_tweets:
        c = clean_for_ngram(post, strip_models=True)
        if len(c) >= 15:
            g3 = ngrams(c, 3)
            g4 = ngrams(c, 4)
            best_sim = 0.0
            best_snip = ""
            for orig_t, og3, og4 in self_tweets:
                if not g3 or not og3:
                    continue
                denom3 = max(20, min(len(g3), len(og3)))
                denom4 = max(18, min(len(g4), len(og4)))
                ov3 = len(g3 & og3) / denom3
                ov4 = len(g4 & og4) / denom4 if g4 and og4 else 0
                score = max(ov3, ov4 * 1.15)
                if score > best_sim:
                    best_sim = score
                    best_snip = orig_t.replace("\n", " ")[:32]
            if best_sim >= 0.28:
                probs.append(f"疑似撞自己历史原帖(重合度{best_sim:.2f}): 「{best_snip}...」")

    # Check against previously delivered drafts to prevent repeating old copy
    if delivered_tweets:
        c = clean_for_ngram(post, strip_models=True)
        if len(c) >= 15:
            g3 = ngrams(c, 3)
            g4 = ngrams(c, 4)
            best_sim = 0.0
            best_snip = ""
            for orig_t, og3, og4 in delivered_tweets:
                if not g3 or not og3:
                    continue
                denom3 = max(20, min(len(g3), len(og3)))
                denom4 = max(18, min(len(g4), len(og4)))
                ov3 = len(g3 & og3) / denom3
                ov4 = len(g4 & og4) / denom4 if g4 and og4 else 0
                score = max(ov3, ov4 * 1.15)
                if score > best_sim:
                    best_sim = score
                    best_snip = orig_t.replace("\n", " ")[:32]
            if best_sim >= 0.28:
                probs.append(f"撞车之前已交付的旧文案(重合度{best_sim:.2f}): 「{best_snip}...」")

    return probs, chars


def check_batch_self_overlap(posts):
    """Detect duplicate topics/angles/phrasings within the same batch."""
    cleaned = [clean_for_ngram(p, strip_models=True) for p in posts]
    g3_list = [ngrams(c, 3) for c in cleaned]
    dups = []
    for i in range(len(posts)):
        for j in range(i + 1, len(posts)):
            if not g3_list[i] or not g3_list[j]:
                continue
            inter = g3_list[i] & g3_list[j]
            sim = len(inter) / max(15, min(len(g3_list[i]), len(g3_list[j])))
            if sim >= 0.22:
                dups.append((i + 1, j + 1, sim))
    return dups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--max-chars", type=int, default=250)
    ap.add_argument("--max-line", type=int, default=75)
    ap.add_argument("--no-self-check", action="store_true", help="跳过自身162条原帖查重")
    ap.add_argument("--no-delivered-check", action="store_true", help="跳过历史已交付文案查重")
    ap.add_argument("--record", action="store_true", help="将本次通过检查的文案记入已交付历史库，防止下次重复")
    a = ap.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else (a.text or "")
    posts = split_posts(raw)
    if not posts:
        print("没找到帖子")
        sys.exit(1)

    self_tweets = [] if a.no_self_check else load_self_tweets()
    delivered_tweets = [] if a.no_delivered_check else load_delivered_tweets()
    bad = 0
    for i, p in enumerate(posts, 1):
        probs, chars = check(p, a.max_chars, a.max_line, self_tweets, delivered_tweets)
        print(f"#{i} {chars}字 " + ("OK" if not probs else "问题: " + "；".join(probs)))
        bad += bool(probs)

    batch_dups = check_batch_self_overlap(posts) if len(posts) > 1 else []
    if batch_dups:
        print("\n[批内撞车警告]")
        for i, j, sim in batch_dups:
            print(f"  #{i} 与 #{j} 批内重合度过高 ({sim:.2f})，疑似重复选题或洗稿")
        bad += len(batch_dups)

    print(f"\n共 {len(posts)} 条，{bad} 处问题待改")
    if bad == 0 and a.record:
        added = append_delivered(posts)
        print(f"已归档 {added} 条新交付文案至 {DELIVERED_CORPUS.name}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
