#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dynamic Uniform Few-Shot Sampler for x-ai-banger v2.

Core philosophy:
- All cleaned posts in `references/clean_corpus.jsonl` are good posts — NEVER bias
  exclusively toward top-10 clickbait!
- Sample uniformly & stratified across length tiers (极短/短帖/中帖/长帖) and organic
  vibe forms so every batch immerses the model in fresh, natural human X voice.

Usage:
    python sample_vibe.py --n 12
    python sample_vibe.py --n 15 --domain all --author 兴雨
    python sample_vibe.py --n 10 --domain ai --seed 20261126
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent.parent
CORPUS = HERE / "references" / "clean_corpus.jsonl"


def load_corpus(domain: str, author: str | None, include_media_dep: bool) -> list[dict]:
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
        out.append(r)
    return out


def stratified_uniform_sample(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    """Uniformly sample across organic length tiers and vibe forms without view/like bias."""
    if len(rows) <= n:
        res = list(rows)
        rng.shuffle(res)
        return res

    # Target natural human timeline mix: plenty of ultra-short & short, some medium, 1-2 longer
    tier_buckets: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        tier_buckets[r.get("length_tier", "短帖(31-70字)")].append(r)
    for b in tier_buckets.values():
        rng.shuffle(b)

    # Ratios approximate real X timeline diversity (ultra-short 25%, short 40%, medium 25%, long 10%)
    plan = [
        ("极短(<=30字)", max(1, round(n * 0.25))),
        ("短帖(31-70字)", max(1, round(n * 0.40))),
        ("中帖(71-150字)", max(1, round(n * 0.25))),
        ("长帖(>150字)", max(1, n - max(1, round(n * 0.25)) - max(1, round(n * 0.40)) - max(1, round(n * 0.25)))),
    ]

    picked: list[dict] = []
    picked_ids: set[str] = set()
    used_vibes: dict[str, int] = defaultdict(int)

    for tier, quota in plan:
        pool = tier_buckets.get(tier, [])
        # Prefer diverse vibe_forms within the tier, still uniform over engagement
        pool.sort(key=lambda x: (used_vibes[x.get("vibe_form", "")], rng.random()))
        for r in pool:
            if len([x for x in picked if x.get("length_tier") == tier]) >= quota:
                break
            if r["id"] not in picked_ids:
                picked.append(r)
                picked_ids.add(r["id"])
                used_vibes[r.get("vibe_form", "")] += 1

    # Fill any remainder uniformly from remaining rows
    if len(picked) < n:
        rem = [r for r in rows if r["id"] not in picked_ids]
        rng.shuffle(rem)
        picked.extend(rem[: n - len(picked)])

    picked = picked[:n]
    rng.shuffle(picked)
    return picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12, help="抽取真帖条数（建议 10-15）")
    ap.add_argument("--domain", choices=["ai", "all"], default="ai", help="ai=纯AI核心帖, all=AI+日常人设混合")
    ap.add_argument("--author", default=None, help="可选：只抽某位博主，如 兴雨 / Dzy / JangXiin / Yuziyyaa / 果汁仙人")
    ap.add_argument("--seed", type=int, default=None, help="可选：固定随机种子用于复现")
    ap.add_argument("--include-media-dep", action="store_true", help="是否包含依赖配图的极短帖")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    rows = load_corpus(args.domain, args.author, args.include_media_dep)
    if not rows:
        raise SystemExit("筛选条件下没有匹配到帖子。")
    picked = stratified_uniform_sample(rows, args.n, rng)

    print(f"=== 随机盲抽 {len(picked)} 条真人完整推文（语料池 {len(rows)} 条，无高赞偏置，仅用于沉浸语感，严禁照抄原梗）===\n")
    for idx, r in enumerate(picked, start=1):
        meta = f"{r['author_short']} · {r['vibe_form']} · {r['char_len']}字"
        print(f"【样本 {idx}｜{meta}】")
        if r.get("quoted_context"):
            print(f"[引用背景] {r['quoted_context'][:60]}")
        print(r["clean_text"])
        print()


if __name__ == "__main__":
    main()
