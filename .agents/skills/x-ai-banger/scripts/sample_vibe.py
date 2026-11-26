#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dynamic Uniform Few-Shot Sampler v2.1 for x-ai-banger & blogger sub-skills.

Upgraded after full-corpus study of 1,081 AI complete posts & 2,226 AI openers:
- NEVER biases toward top-10 viral clickbait (all cleaned posts are good posts).
- Supports sampling across ALL 5 REAL HOOK ENGINES (情绪直吼 / 反常数字拍脸 / 直球发问站队 / 暴论冷知识 / 低声冷面补刀),
  so every writing session absorbs the full range of real human X openings, pivots, rhythm, and zero-emoji/bare-stop habits!

Usage:
    python sample_vibe.py --n 15 --domain ai
    python sample_vibe.py --n 12 --domain all --author 兴雨
    python sample_vibe.py --n 10 --hook shock
    python sample_vibe.py --n 10 --hook fact --seed 42
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent.parent
CORPUS = HERE / "references" / "clean_corpus.jsonl"

HOOK_PATTERNS = {
    "shock": (
        "①群友直吼惊呼钩",
        re.compile(r"^(?:🚨|🔥|💥|😂|😱|🤣)?\s*(?:卧槽|我操|艹|我靠|我去|突发|重磅|出大事|事大|大事|天塌|完蛋|离谱|太离谱|笑死|TMD|我他|牛逼|惊了|救命|吓死|疯了|炸裂|震惊|坏了|完了|真假|不是哥们|不是兄弟|WTF|绷不住|破案了)", re.I),
    ),
    "question": (
        "③直球发问/站队钩",
        re.compile(r"^(?:@grok|嗨！?\s*@grok|不懂就问|问个|请问|为什么|为啥|到底|难道|假如|如果|有人知道|谁能|真的有人|是不是|有没有|你们|大家|二选一|四选一|我特别好奇|我很好奇|我就想知道)", re.I),
    ),
    "opinion": (
        "④暴论/冷知识/笑话钩",
        re.compile(r"^(?:说个|讲个|冷知识|一个.*冷知识|其实|说实话|讲真的|老实说|不得不|众所周知|发现一个|有一点|恕我直言|坦白说|千万不要|别再|永远不要|做好准备)", re.I),
    ),
    "fact": (
        "②反常事实/数字拍脸钩",
        re.compile(r"(?:\d+(?:\.\d+)?\s*(?:%|亿|万|倍|刀|美元|美金|元|块|天|分|秒|小时|M|K|GB|GW)|\$\s*\d+)", re.I),
    ),
}


def classify_hook_engine(text: str) -> str:
    t = text.strip()
    for key in ("shock", "question", "opinion"):
        if HOOK_PATTERNS[key][1].search(t):
            return key
    first_line = t.split("\n")[0][:45]
    if HOOK_PATTERNS["fact"][1].search(first_line):
        return "fact"
    return "casual"


HOOK_LABELS = {
    "shock": "①群友直吼惊呼钩",
    "fact": "②反常事实/数字拍脸钩",
    "question": "③直球发问/站队钩",
    "opinion": "④暴论/冷知识/笑话钩",
    "casual": "⑤低声冷面/群聊接话钩",
}


def load_corpus(domain: str, author: str | None, hook: str | None, include_media_dep: bool) -> list[dict]:
    if not CORPUS.exists():
        raise SystemExit(f"找不到干净语料库: {CORPUS}")
    with CORPUS.open("r", encoding="utf-8") as fp:
        rows = [json.loads(line) for line in fp if line.strip()]
    out = []
    for r in rows:
        if not include_media_dep and r.get("media_dependent"):
            continue
        if domain == "ai" and r.get("domain") != "AI核心":
            continue
        if author and author.lower() not in (r.get("author_short", "") + " " + r.get("author", "")).lower():
            continue
        h = classify_hook_engine(r["clean_text"])
        r["_hook"] = h
        if hook and h != hook:
            continue
        out.append(r)
    return out


def stratified_uniform_sample(rows: list[dict], n: int, rng: random.Random, balance_hooks: bool) -> list[dict]:
    if len(rows) <= n:
        res = list(rows)
        rng.shuffle(res)
        return res

    picked: list[dict] = []
    picked_ids: set[str] = set()

    if balance_hooks:
        # Ensure ALL 5 real hook engines appear in the immersion pack (uniformly sampled within each engine!)
        by_hook: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            by_hook[r["_hook"]].append(r)
        for b in by_hook.values():
            rng.shuffle(b)

        # Target hook mix: shock ~22%, fact ~22%, question ~18%, opinion ~16%, casual ~22%
        hook_order = ["shock", "fact", "question", "opinion", "casual"]
        quotas = {
            "shock": max(1, round(n * 0.22)),
            "fact": max(1, round(n * 0.22)),
            "question": max(1, round(n * 0.18)),
            "opinion": max(1, round(n * 0.16)),
        }
        quotas["casual"] = max(1, n - sum(quotas.values()))

        tier_counts: dict[str, int] = defaultdict(int)
        for hk in hook_order:
            pool = by_hook.get(hk, [])
            # Gently diversify length tiers while staying uniform across likes/views
            pool.sort(key=lambda x: (tier_counts[x.get("length_tier", "")], rng.random()))
            taken = 0
            for r in pool:
                if taken >= quotas[hk]:
                    break
                if r["id"] not in picked_ids:
                    picked.append(r)
                    picked_ids.add(r["id"])
                    tier_counts[r.get("length_tier", "")] += 1
                    taken += 1

    if len(picked) < n:
        rem = [r for r in rows if r["id"] not in picked_ids]
        rng.shuffle(rem)
        picked.extend(rem[: n - len(picked)])

    picked = picked[:n]
    rng.shuffle(picked)
    return picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=15, help="抽取真帖条数（建议 12-15）")
    ap.add_argument("--domain", choices=["ai", "all"], default="ai", help="ai=纯AI核心帖, all=AI+日常人设混合")
    ap.add_argument("--author", default=None, help="可选：只抽某位博主，如 兴雨 / Dzy / JangXiin / Yuziyyaa / 果汁仙人 / Patrick 老派")
    ap.add_argument("--hook", choices=["shock", "fact", "question", "opinion", "casual"], default=None, help="可选：定向只抽某一种钩子引擎")
    ap.add_argument("--seed", type=int, default=None, help="可选：随机种子")
    ap.add_argument("--include-media-dep", action="store_true", help="是否包含依赖配图的极短帖")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    rows = load_corpus(args.domain, args.author, args.hook, args.include_media_dep)
    if not rows:
        raise SystemExit("筛选条件下没有匹配到帖子。")
    picked = stratified_uniform_sample(rows, args.n, rng, balance_hooks=(args.hook is None))

    print(f"=== 随机盲抽 {len(picked)} 条真人完整推文（语料池 {len(rows)} 条，无高赞偏置，覆盖 5 大真实钩子引擎，仅用于浸泡语感，严禁照抄原梗）===\n")
    for idx, r in enumerate(picked, start=1):
        hk_label = HOOK_LABELS.get(r["_hook"], r["_hook"])
        meta = f"{r['author_short']} · {hk_label} · {r['char_len']}字"
        print(f"【样本 {idx}｜{meta}】")
        if r.get("quoted_context"):
            print(f"[引用背景] {r['quoted_context'][:70]}")
        elif r.get("event_note"):
            print(f"[事件背景] {r['event_note'][:70]}")
        print(r["clean_text"])
        print()


if __name__ == "__main__":
    main()
