#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""x-ai-banger 草稿自检：排版、字数、emoji、禁用词、机器对仗。

用法:
    python lint_draft.py --file 草稿.txt
    python lint_draft.py --text "一条帖子"
    多条帖子用单独一行的 --- 或 === 分隔
"""
import argparse
import re
import sys

BANNED = [
    "首先", "其次", "总之", "综上", "赋能", "闭环", "抓手", "矩阵",
    "值得关注", "值得一提", "毋庸置疑", "翻译一下", "说到底", "本质上", "归根结底",
]
NOT_X = re.compile(r"不是[^。！？\n]{0,25}而是")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")


def split_posts(raw):
    parts = re.split(r"^\s*(?:---|===)\s*$", raw, flags=re.M)
    return [p.strip() for p in parts if p.strip()]


def check(post, max_chars, max_line):
    probs = []
    chars = len(re.sub(r"\s+", "", post))
    if chars > max_chars:
        probs.append(f"字数 {chars} > {max_chars}")
    lines = [l for l in post.split("\n") if l.strip()]
    if not lines:
        return ["空帖"], chars
    long_lines = [(i + 1, len(l)) for i, l in enumerate(lines) if len(l) > max_line]
    if long_lines:
        probs.append("行超长: " + "，".join(f"第{n}行{ln}字" for n, ln in long_lines))
    run = mx = 0
    for l in post.split("\n"):
        if l.strip():
            run += 1
            mx = max(mx, run)
        else:
            run = 0
    if mx > 1:
        probs.append(f"连续 {mx} 行没空行（列表体除外，人工确认）")
    emo = len(EMOJI.findall(post))
    if emo > 2:
        probs.append(f"emoji {emo} 个 > 2")
    hits = [w for w in BANNED if w in post]
    if hits:
        probs.append("禁用词: " + "、".join(hits))
    if "——" in post:
        probs.append("书面破折号 ——")
    if NOT_X.search(post):
        probs.append("not-X-but-Y 对仗")
    if "**" in post:
        probs.append("Markdown 粗体")
    return probs, chars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--max-chars", type=int, default=250)
    ap.add_argument("--max-line", type=int, default=30)
    a = ap.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else (a.text or "")
    posts = split_posts(raw)
    if not posts:
        print("没找到帖子")
        sys.exit(1)
    bad = 0
    for i, p in enumerate(posts, 1):
        probs, chars = check(p, a.max_chars, a.max_line)
        print(f"#{i} {chars}字 " + ("OK" if not probs else "问题: " + "；".join(probs)))
        bad += bool(probs)
    print(f"\n共 {len(posts)} 条，{bad} 条待改")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
