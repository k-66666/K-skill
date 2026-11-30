#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""x-ai-banger v2 草稿自检（去僵化版）：
1. 彻底撤掉“强制爆点抓手”和“强制每行必须空行”——允许自然的一句话随感、紧凑短帖与零 emoji 人话
2. 保留核心硬防线：明显 AI 腔起手/收尾/句式拦截 + 禁用公文词
3. 三重防重与反抄袭：
   - 批内两两查重（防止同批次反复洗同一个切口）
   - 历史已交付库查重（delivered_history.txt，支持 --record 自动归档）
   - 自身老帖 + 本地真帖语料库查重（防止动态 Few-Shot 浸泡时照抄范例）

用法:
    python lint_draft.py --file 草稿.txt
    python lint_draft.py --file 草稿.txt --record
    python lint_draft.py --text "一条帖子"
"""
import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
SELF_CORPUS = HERE / "references" / "all_original_tweets.txt"
DELIVERED_CORPUS = HERE / "references" / "delivered_history.txt"
CLEAN_CORPUS = HERE / "references" / "clean_corpus.jsonl"

BANNED = [
    "首先", "其次", "总之", "综上", "赋能", "闭环", "抓手", "矩阵",
    "值得关注", "值得一提", "毋庸置疑", "翻译一下", "说到底", "本质上", "归根结底",
    "下半场", "重构了", "颠覆了", "护城河", "降维打击", "细思极恐",
    "我先自首", "做个最真实的", "问个扎心的", "你会保哪一个", "这账怎么算",
    "断网停服", "当场瘫痪", "口嫌体正直", "合着这玩意儿", "我倒觉得", "别打太极",
    "像在开班会", "像居委会大妈", "像政务大厅",
]

AI_OPENERS = [
    re.compile(r"^(?:刷到一个很有意思|看了一圈.{0,12}(?:发现|定位|节奏|动作)|最近发现一个(?:特别|挺)?(?:现实|有意思)|突然发现一个.{0,8}趋势|发现一个(?:特别|挺)?真实的规律|我算是彻底看明白了|我突然意识到一个.{0,8}事实|同一笔.{1,10}预算|做个最真实的.{1,6}选一|今天看到个挺真实|对比了(?:一下|几家)|听说.{2,12}(?:发了|上线|推出|更新)|以前.{2,18}(?:现在|如今)|一个反常识的事实[：:]|最恐怖的事发生了[：:]|说人话就是[：:]|打工人最后的.{0,12}[：:])"),
]

AI_CLOSERS = [
    re.compile(r"(?:才是真正.{0,15}的关键|踩得比以前稳多了|省事多了|省心太多|越来越明显了|最硬的税|关键时刻越值钱|保质期.{0,10}算的|全坐在同一张牌桌上|比谁都积极|这波格局打开了|拭目以待|未来已来|这账怎么算|你会保哪一个)[！!？?。…\s]*$"),
    re.compile(r"一边.{2,18}一边.{2,18}[！!？?。…\s]*$"),
]

SURVEY_BINARY_RE = re.compile(r"(?:是|还能)[^。！？\n]{1,10}[，,]\s*还是(?:直接|当场|彻底)[^。！？\n]{1,10}[？?]")
MIRROR_COMPARE_RE = re.compile(r"在[^。\n]{1,12}那边[\s\S]{1,60}在(?:国内|[^。\n]{1,12}这边)")
PARALLEL_VERB_RE = re.compile(r"(?:赢在|擅长|适合|胜在)")
OBSERVER_PERSONA_RE = re.compile(r"(?:^|[，,\s：:])(?:看?有人|看到个|看?一堆人|一帮人|某人|有老哥|有个哥们|结果有人|终于有人|评论区(?:直接|一句))")

MODEL_NOISE_RE = re.compile(
    r"(?i)(?:gpt[-\s]?\d+(?:\.\d+)?(?:\s*(?:astra|sol|max|pro|mini|flash|cyber))?|"
    r"gemini(?:\s*\d+(?:\.\d+)?)?(?:\s*(?:neon|carbon|argon|hydrogen|krypton|ultra|pro|flash))?|"
    r"claude(?:\s*(?:code|desktop|cli|fable|opus|sonnet|saga|ship))?(?:\s*\d+(?:\.\d+)?)?|"
    r"fable\s*\d+(?:\.\d+)?|opus\s*\d+(?:\.\d+)?|antigravity|agy\s*cli|ai\s*studio|"
    r"openai|anthropic|google|deepmind|deepseek(?:\s*v?\d+(?:\.\d+)?(?:\s*(?:flash|pro|coder))?(?:\s*\d{4})?)?|qwen(?:\s*\d+(?:\.\d+)?)?|"
    r"glm(?:\s*\d+(?:\.\d+)?)?|inkling(?:\s*\d+)?(?:\s*mini)?|gestalt|grok(?:\s*\d+(?:\.\d+)?)?|"
    r"cursor|codex|tesla|fsd(?:\s*v?\d+)?|lean|mathlib|豆包|元宝|混元|kimi)"
)

NOT_X = re.compile(r"不是[^。！？\n]{0,25}而是")
EMOJI = re.compile("[\U0001F300-\U0010FFFF\u2600-\u27BF\u2B00-\u2BFF]")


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
            if len(c) >= 12:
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
        if len(c) >= 12:
            tweets.append((t, ngrams(c, 3), ngrams(c, 4)))
    return tweets


def load_clean_corpus_tweets():
    if not CLEAN_CORPUS.exists():
        return []
    tweets = []
    with CLEAN_CORPUS.open("r", encoding="utf-8", errors="ignore") as fp:
        for line in fp:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                t = (obj.get("clean_text") or "").strip()
                c = clean_for_ngram(t, strip_models=True)
                if len(c) >= 12:
                    tweets.append((t, ngrams(c, 3), ngrams(c, 4)))
            except Exception:
                continue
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


def max_corpus_sim(post, ref_tweets):
    c = clean_for_ngram(post, strip_models=True)
    if len(c) < 12 or not ref_tweets:
        return 0.0, ""
    g3 = ngrams(c, 3)
    g4 = ngrams(c, 4)
    best_sim = 0.0
    best_snip = ""
    for orig_t, og3, og4 in ref_tweets:
        if not g3 or not og3:
            continue
        denom3 = max(18, min(len(g3), len(og3)))
        denom4 = max(16, min(len(g4), len(og4)))
        ov3 = len(g3 & og3) / denom3
        ov4 = len(g4 & og4) / denom4 if g4 and og4 else 0
        score = max(ov3, ov4 * 1.15)
        if score > best_sim:
            best_sim = score
            best_snip = orig_t.replace("\n", " ")[:32]
    return best_sim, best_snip


def check(post, max_chars, self_tweets, delivered_tweets=None, corpus_tweets=None):
    probs = []
    chars = len(re.sub(r"\s+", "", post))
    if chars > max_chars:
        probs.append(f"字数 {chars} > {max_chars}")
    lines = [l.strip() for l in post.split("\n") if l.strip()]
    if not lines:
        return ["空帖"], chars

    # Only flag genuine walls of text (>5 consecutive dense lines totaling >180 chars)
    cur_run = []
    for l in post.split("\n"):
        if l.strip():
            cur_run.append(l.strip())
        else:
            if len(cur_run) >= 5 and sum(len(x) for x in cur_run) > 180:
                probs.append(f"连续 {len(cur_run)} 行大段密集文本，建议适当断行")
            cur_run = []
    if len(cur_run) >= 5 and sum(len(x) for x in cur_run) > 180:
        probs.append(f"连续 {len(cur_run)} 行大段密集文本，建议适当断行")

    emo = len(EMOJI.findall(post))
    if emo > 3:
        probs.append(f"emoji {emo} 个 > 3")
    hits = [w for w in BANNED if w in (re.sub(r"矩阵乘法", "", post) if w == "矩阵" else post)]
    if hits:
        probs.append("禁用公文/套话词: " + "、".join(hits))
    if "——" in post:
        probs.append("书面破折号 ——")
    if NOT_X.search(post):
        probs.append("not-X-but-Y 机器对仗")
    if SURVEY_BINARY_RE.search(post):
        probs.append("AI 问卷二选一腔（改单句直问）")
    if MIRROR_COMPARE_RE.search(post):
        probs.append("AI 镜像对比模板（在A那边…在B这边…）")
    if len(PARALLEL_VERB_RE.findall(post)) >= 3:
        probs.append("AI 对称排比结构（≥3处 赢在/擅长/适合）")
    if OBSERVER_PERSONA_RE.search(post):
        probs.append("旁观转播视角（禁用 看有人/看到个/一堆人/有老哥/评论区说）")
    if chars > 55 and "\n\n" not in post:
        probs.append("中长帖缺少空行换行呼吸感")
    if "**" in post:
        probs.append("Markdown 粗体")

    first_line = lines[0]
    for pat in AI_OPENERS:
        if pat.search(first_line):
            probs.append(f"AI/套路起手式: {first_line[:18]}")
            break
    last_line = lines[-1]
    for pat in AI_CLOSERS:
        if pat.search(last_line):
            probs.append(f"AI总结/对称尾句: {last_line[:22]}")
            break

    # NOTE: Intentionally NO forced "爆点抓手" check and NO forced blank-line check!
    # Quiet 1-liners, casual banter, and compact 2-3 line human posts are first-class citizens.

    sim_self, snip_self = max_corpus_sim(post, self_tweets)
    if sim_self >= 0.30:
        probs.append(f"疑似撞自己历史原帖(重合度{sim_self:.2f}): 「{snip_self}...」")

    sim_deliv, snip_deliv = max_corpus_sim(post, delivered_tweets)
    if sim_deliv >= 0.30:
        probs.append(f"撞车之前已交付旧文案(重合度{sim_deliv:.2f}): 「{snip_deliv}...」")

    sim_corp, snip_corp = max_corpus_sim(post, corpus_tweets)
    if sim_corp >= 0.36:
        probs.append(f"疑似照抄参考语料库原帖(重合度{sim_corp:.2f}): 「{snip_corp}...」")

    return probs, chars


def check_batch_self_overlap(posts):
    cleaned = [clean_for_ngram(p, strip_models=True) for p in posts]
    g3_list = [ngrams(c, 3) for c in cleaned]
    dups = []
    for i in range(len(posts)):
        for j in range(i + 1, len(posts)):
            if not g3_list[i] or not g3_list[j]:
                continue
            inter = g3_list[i] & g3_list[j]
            sim = len(inter) / max(14, min(len(g3_list[i]), len(g3_list[j])))
            if sim >= 0.24:
                dups.append((i + 1, j + 1, sim))
    return dups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--max-chars", type=int, default=260)
    ap.add_argument("--no-self-check", action="store_true", help="跳过自身老帖查重")
    ap.add_argument("--no-delivered-check", action="store_true", help="跳过历史已交付文案查重")
    ap.add_argument("--no-corpus-check", action="store_true", help="跳过全量参考语料反抄袭查重")
    ap.add_argument("--record", action="store_true", help="将通过检查的文案记入已交付历史库")
    a = ap.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else (a.text or "")
    posts = split_posts(raw)
    if not posts:
        print("没找到帖子")
        sys.exit(1)

    self_tweets = [] if a.no_self_check else load_self_tweets()
    delivered_tweets = [] if a.no_delivered_check else load_delivered_tweets()
    corpus_tweets = [] if a.no_corpus_check else load_clean_corpus_tweets()

    # Batch-level AI-slop distribution check (e.g. clown emoji spam across a batch)
    clown_cnt = sum(1 for p in posts if "🤡" in p)

    bad = 0
    for i, p in enumerate(posts, 1):
        probs, chars = check(p, a.max_chars, self_tweets, delivered_tweets, corpus_tweets)
        print(f"#{i} {chars}字 " + ("OK" if not probs else "问题: " + "；".join(probs)))
        bad += bool(probs)

    if len(posts) >= 5 and clown_cnt > max(1, len(posts) * 0.2):
        print(f"\n[批内语气警告] 🤡 出现 {clown_cnt}/{len(posts)} 条，疑似机械情绪复读，请删减")
        bad += 1

    batch_dups = check_batch_self_overlap(posts) if len(posts) > 1 else []
    if batch_dups:
        print("\n[批内撞车警告]")
        for i, j, sim in batch_dups:
            print(f"  #{i} 与 #{j} 批内重合度过高 ({sim:.2f})，疑似重复切口或洗稿")
        bad += len(batch_dups)

    print(f"\n共 {len(posts)} 条，{bad} 处问题待改")
    if bad == 0 and a.record:
        added = append_delivered(posts)
        print(f"已归档 {added} 条新交付文案至 {DELIVERED_CORPUS.name}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
