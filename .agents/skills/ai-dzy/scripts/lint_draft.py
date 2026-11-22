#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Style/clarity heuristic lint for the 4 blogger skills (ai-xingyu, ai-jangxiin, ai-yuziyyaa, ai-dzy)."""
from __future__ import annotations
import argparse, json, pathlib, re

STYLE = pathlib.Path(__file__).resolve().parent.parent.name

AI_CLICHE_RE = re.compile(
    r"(?:在这个快速发展的时代|让我们拭目以待|科技发展的浪潮|引发了广泛关注|值得我们深思|归根结底|本质上|说到底|意味着一个新时代|才是真正.{0,12}关键|越来越明显了)"
)
AI_OPENER_RE = re.compile(
    r"^(?:刷到一个很有意思|看了一圈.{0,12}(?:发现|定位|节奏|动作)|最近发现一个(?:特别|挺)?(?:现实|有意思)|突然发现一个.{0,8}趋势)"
)
GENERIC_Q_RE = re.compile(r"(?:大家怎么看|你们怎么看|这合理吗)[？?]?\s*$")


def split_posts(raw: str) -> list[str]:
    fences = re.findall(r"```(?:text|md|markdown)?\s*\n(.*?)\n```", raw, re.S | re.I)
    if fences:
        return [p.strip() for p in fences if p.strip()]
    parts = re.split(r"^\s*(?:---|===)\s*$", raw, flags=re.M)
    return [p.strip() for p in parts if p.strip()]


def lint_one(text: str) -> dict:
    clean = text.strip()
    chars = len(re.sub(r"\s+", "", clean))
    lines = [x.strip() for x in re.split(r"\n+", clean) if x.strip()]
    warnings = []
    tips = []

    def warn(code, msg):
        warnings.append({"code": code, "message": msg})

    if chars < 14:
        warn("too-short", f"有效字数仅 {chars} 字，检查是否完整")
    if chars > 240:
        warn("too-long", f"有效字数 {chars} > 240，建议删去铺垫聚焦单一冲突")
    if len(lines) > 10:
        warn("too-many-lines", f"共 {len(lines)} 行，建议精简行数")
    if AI_CLICHE_RE.search(clean):
        warn("cliche", "命中公众号总结/升华套话（说到底/本质上/才是真正关键等），请直接删掉")
    if lines and AI_OPENER_RE.search(lines[0]):
        warn("ai-opener", f"命中 AI 微评论起手式：{lines[0][:18]}")
    if GENERIC_Q_RE.search(clean):
        warn("generic-question", "结尾使用了万能空洞提问（大家怎么看/这合理吗），请改为具体判断或有代价的二选一")

    if STYLE == "ai-xingyu":
        if not re.search(r"(?:居然|竟然|却|反而|结果|但是|不是哥们|众所周知|讲真|好消息|坏消息|唯一不是|到底|为什么|？？|🤡|🤣)", clean):
            tips.append("兴雨风格提示：缺少明显的反常数字对比或夺笋反讽（如：众所周知/不是哥们儿/🤡/🤣）")
    elif STYLE == "ai-jangxiin":
        if re.search(r"[！？!?]{3,}", clean):
            warn("too-emphatic", "JangXiin 声线克制冷静，避免连打三个以上感叹号/问号")
        if clean.startswith(("卧槽", "突发", "WTF")):
            warn("wrong-opening", "JangXiin 一般不用“卧槽/突发/WTF”起手")
    elif STYLE == "ai-yuziyyaa":
        if len(lines) < 2 and chars > 35:
            tips.append("Youzi 风格通常拆成 4～5 行极短碎句快切（如：突发重磅消息🚨 / 卧槽！！）")
        if max((len(l) for l in lines), default=0) > 36:
            tips.append("Youzi 风格单行宜短促（建议每行 8～24 字），当前存在较长复合句")
    elif STYLE == "ai-dzy":
        if ("？" not in clean and "?" not in clean) and not re.search(r"(?:：|:|其实|根本|这才是|定律)", clean):
            tips.append("Dzy 风格通常包含御三家数据/定位列举、国内用户大实话共鸣、或带硬约束的反常识提问")

    return {
        "skill": STYLE,
        "chars_no_whitespace": chars,
        "semantic_lines": len(lines),
        "warnings": warnings,
        "tips": tips,
    }


def main():
    p = argparse.ArgumentParser(description="四博主风格与去AI味编辑检查")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--text")
    g.add_argument("--file")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    raw = a.text if a.text is not None else pathlib.Path(a.file).read_text("utf-8")
    posts = split_posts(raw)
    results = [lint_one(post) for post in posts]
    if a.json:
        print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
    else:
        for idx, res in enumerate(results, 1):
            print(f"#{idx} [{res['skill']}] {res['chars_no_whitespace']}字 / {res['semantic_lines']}行")
            if not res["warnings"] and not res["tips"]:
                print("  OK：未触发AI套话警告，符合该博主声线特征")
            for w in res["warnings"]:
                print("  [警告] " + w["message"])
            for t in res["tips"]:
                print("  [建议] " + t)


if __name__ == "__main__":
    main()
