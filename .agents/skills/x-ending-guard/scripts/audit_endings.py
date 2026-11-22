#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit formulaic Chinese X post endings while preserving Guozhi Xianren's authentic endings."""
import argparse
import re
from pathlib import Path

TAIL_PATTERNS = [
    ("模板互动", re.compile(r"(?<!@grok\s)(?<!@grok)(你们怎么看|大家怎么看|这合理吗|问题来了|谁还敢|是不是还得|以后是不是|到底算什么)[？?！!。～~\s😀-🙏]*$")),
    ("空洞结论", re.compile(r"(说到底|归根结底|这才是|本质上|真正的.{0,12}是|所以说|才是真正.{0,12}关键|越来越明显了)[^。！？!?]{0,35}[。！？!?\s]*$")),
    ("跨界假幽默", re.compile(r"(元素周期表|班主任|老师傅|考证|男模|厨师|会计).{0,15}[？?！!。🤣😂😭🤡\s]*$")),
    ("过强的泛行业推断", re.compile(r"^(以后|未来).{0,25}(整个行业|所有程序员|全行业).{0,20}(是不是|都得|要被|要失业)[^。！？!?]{0,20}[？?！!。]*$")),
]
EMOJI_ONLY = re.compile(r"^[\s🤣😂😭🤡😱🤩🥹🔒👀🥲]+$")
QUESTION_END = re.compile(r"[？?][\s🤣😂😭🤡😱🤩🥲]*$")


def split_posts(text):
    fences = re.findall(r"```(?:text|md|markdown)?\s*\n(.*?)\n```", text, re.S | re.I)
    if fences:
        return [p.strip() for p in fences if p.strip()]
    parts = re.split(r"^\s*(?:---|===)\s*$", text, flags=re.M)
    if len(parts) > 1:
        return [p.strip() for p in parts if p.strip()]
    return [p.strip() for p in re.split(r"\n\s*\n\s*\n+", text) if p.strip()]


def audit(post):
    lines = [s.strip() for s in post.splitlines() if s.strip()]
    if not lines:
        return []
    tail = lines[-1]
    issues = []
    if EMOJI_ONLY.fullmatch(tail):
        issues.append("末行仅表情，检查是否可以删除")
    for label, pat in TAIL_PATTERNS:
        if pat.search(tail):
            issues.append(label + "：" + tail[:50])
    if len(lines) >= 2 and len(tail) > 6 and tail in lines[-2]:
        issues.append("疑似末句复读")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Review suspicious endings in Chinese AI X drafts.")
    parser.add_argument("--file", required=True, type=Path, help="UTF-8 draft file")
    args = parser.parse_args()
    posts = split_posts(args.file.read_text(encoding="utf-8"))
    flagged = 0
    question_count = 0
    for i, post in enumerate(posts, 1):
        lines = [s.strip() for s in post.splitlines() if s.strip()]
        question_count += bool(lines and QUESTION_END.search(lines[-1]))
        issues = audit(post)
        if issues:
            flagged += 1
            print(f"Post {i}: " + " | ".join(issues))
    if len(posts) >= 3 and question_count / len(posts) > 0.6:
        print(f"Batch warning: {question_count}/{len(posts)} posts end as questions; keep question endings <= 2 per 5-post batch.")
    print(f"Reviewed {len(posts)} draft(s); {flagged} flagged for manual review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
