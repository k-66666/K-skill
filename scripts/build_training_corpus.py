#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build clean, deduplicated, training-ready Excel + SFT/DPO JSONL + Dynamic Few-Shot corpus.

Safely backs up `四位AI博主帖子汇总.xlsx` to `四位AI博主帖子汇总_原始备份.xlsx` on first run,
then rewrites `四位AI博主帖子汇总.xlsx` into a structured training-ready workbook and outputs
a unified master training package under `e:\\AI文案\\训练数据\\` plus syncs `clean_corpus.jsonl`
for `x-ai-banger`.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import pathlib
import random
import re
import shutil
from collections import Counter
from datetime import datetime
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

WORKSPACE = pathlib.Path(r"e:\AI文案")
REPO_ROOT = WORKSPACE / "Ai-Writting-Skills"
FOUR_XLSX = WORKSPACE / "其他人的文案" / "四位AI博主帖子汇总.xlsx"
FOUR_BACKUP = WORKSPACE / "其他人的文案" / "四位AI博主帖子汇总_原始备份.xlsx"
OUT_DIR = WORKSPACE / "训练数据"

# Per-sheet exact single-line scraper character caps verified empirically
SCRAPER_CAPS = {
    "兴雨": 59,
    "JangXiin": 57,
    "Yuziyyaa": 56,
    "Dzy": 60,
}

OTHER_EXCELS = [
    {
        "path": WORKSPACE / "我自己的文案（果汁仙人）" / "果汁仙人-AI帖浏览过1000-2026-11-21(1).xlsx",
        "sheets": ["AI帖浏览过1000"],
        "default_author": "果汁仙人 @mxllkm",
        "col_map": {"text": "原文", "time": "发帖时间（东京）", "views": "浏览", "likes": "赞", "reposts": "转", "replies": "回复数", "url": "原帖链接", "topic": "类型"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "中文区AI博主帖-2026-11-19.xlsx",
        "sheets": ["中文区AI博主帖"],
        "col_map": {"author": "作者名", "handle": "@handle", "text": "完整原文", "time": "发帖时间（东京时间 UTC+9）", "views": "浏览", "likes": "赞", "reposts": "转", "replies": "评论", "url": "原帖链接", "event": "跟的时事"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "中文区近5小时热帖-2026-11-19-1646(1).xlsx",
        "sheets": ["中文区近5小时热帖"],
        "col_map": {"author": "作者", "text": "完整文案", "time": "发帖时间(东京)", "views": "浏览", "likes": "赞", "reposts": "转", "url": "原帖链接", "topic": "话题分类"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "AI热帖-2026-11-17.xlsx",
        "sheets": ["AI热帖"],
        "col_map": {"author": "作者显示名", "handle": "@用户名", "text": "帖子全文", "time": "发帖时间（东京时间 UTC+9）", "views": "浏览", "likes": "点赞", "reposts": "转发", "replies": "回复", "url": "帖子链接", "topic": "话题分类"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "AI热帖-2026-11-18.xlsx",
        "sheets": ["AI热帖"],
        "col_map": {"author": "作者显示名", "handle": "@用户名", "text": "帖子全文", "time": "发帖时间（东京时间 UTC+9）", "views": "浏览", "likes": "点赞", "reposts": "转发", "replies": "回复", "url": "帖子链接", "topic": "话题分类"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "AI热帖-2026-11-19.xlsx",
        "sheets": ["中文区"],
        "col_map": {"author": "作者显示名", "handle": "@用户名", "text": "帖子全文", "time": "发帖时间（东京 UTC+9）", "views": "浏览", "likes": "点赞", "reposts": "转发", "replies": "回复", "url": "帖子链接", "topic": "话题分类"},
    },
    {
        "path": WORKSPACE / "其他人的文案" / "AI热帖-2026-11-20.xlsx",
        "sheets": ["中文区"],
        "col_map": {"author": "作者显示名", "handle": "@用户名", "text": "帖子全文", "time": "发帖时间（东京 UTC+9）", "views": "浏览", "likes": "点赞", "reposts": "转发", "replies": "回复", "url": "帖子链接", "topic": "话题分类"},
    },
]

# ---------- Helpers ----------

def parse_int(v: Any) -> int:
    if v is None:
        return 0
    s = str(v).strip().replace(",", "")
    if not s or s.lower() == "none":
        return 0
    m = re.match(r"^(\d+(?:\.\d+)?)([KkMm]?)$", s)
    if not m:
        digits = re.sub(r"[^\d]", "", s)
        return int(digits) if digits else 0
    val = float(m.group(1))
    unit = m.group(2).upper()
    if unit == "K":
        val *= 1000
    elif unit == "M":
        val *= 1_000_000
    return int(round(val))


def count_zh(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def x_metric_forms(n: int) -> set[str]:
    """Possible X display strings for a non-zero integer metric."""
    if n <= 0:
        return set()
    forms = {str(n)}
    if n >= 1_000_000:
        f1 = f"{math.floor(n / 100_000) / 10:.1f}".rstrip("0").rstrip(".") + "M"
        r1 = f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
        forms.update({f1, r1, f"{n // 1_000_000}M"})
    elif n >= 1000:
        # X formats 2351 -> 2.3K, 11608 -> 11K or 11.6K, 2073 -> 2K or 2.1K
        floor_1 = math.floor(n / 100) / 10
        round_1 = round(n / 100) / 10
        for x in (floor_1, round_1):
            s = f"{x:.1f}"
            forms.add(s + "K")
            if s.endswith(".0"):
                forms.add(s[:-2] + "K")
        forms.add(f"{n // 1000}K")
        forms.add(f"{int(round(n / 1000))}K")
    return forms


def token_matches_metric(tok: str, metric: int, allow_prefix: bool = False) -> bool:
    forms = x_metric_forms(metric)
    t_up = tok.upper()
    if t_up in {f.upper() for f in forms}:
        return True
    if allow_prefix and len(t_up) >= 1:
        for f in forms:
            fu = f.upper()
            if fu.startswith(t_up) and len(t_up) < len(fu):
                # Avoid false prefix like single digit '2' matching '2351' unless it's '2.' or part of multi-token footer
                if "." in t_up or len(t_up) >= 2:
                    return True
    return False


def strip_day_prefix(text: str, posted_at: str) -> tuple[str, bool]:
    """Strip leading day-of-month prefix like '13 ' when it matches posted_at day ± 1."""
    m = re.match(r"^(\d{1,2})\s+(.+)$", text, re.S)
    if not m:
        return text, False
    lead_day = int(m.group(1))
    rest = m.group(2)
    # Never strip numbered list item like '1 ' followed by nothing or '1. '
    if not (1 <= lead_day <= 31):
        return text, False
    dm = re.search(r"-(\d{2})(?:\s|$)", posted_at or "")
    if dm:
        pday = int(dm.group(1))
        valid_days = {pday, pday - 1, pday + 1}
        if pday == 1:
            valid_days.update({28, 29, 30, 31})
        if pday in (28, 29, 30, 31):
            valid_days.add(1)
        if lead_day in valid_days:
            return rest, True
    return text, False


def strip_trailing_metrics(text: str, replies: int, reposts: int, likes: int, views: int, hit_cap: bool) -> tuple[str, bool]:
    """Match & strip trailing X engagement footer against actual row metrics."""
    # Tokenize trailing numeric-like items separated by spaces
    m = re.search(r"((?:\s+\d+(?:\.\d*)?[KkMm]?){1,4})\s*$", text)
    if not m:
        return text, False
    tail_str = m.group(1)
    toks = tail_str.strip().split()
    expected = [x for x in (replies, reposts, likes, views) if x > 0]
    if not expected:
        return text, False

    def match_subseq(candidate_toks: list[str], exp_list: list[int], is_last_prefix_ok: bool) -> bool:
        """Check if candidate_toks matches an ordered subsequence of exp_list (respecting X's column order)."""
        if not candidate_toks or len(candidate_toks) > len(exp_list):
            return False
        # Must start with expected[0] (or if replies==0, reposts/likes/views; also handle occasional None replies)
        # Try contiguous prefix first (strongest guarantee)
        k = len(candidate_toks)
        # Case 1: matches prefix of exp_list (e.g. [rep, lk, vw] or [rep, lk] or [rep])
        ok = True
        for idx, tok in enumerate(candidate_toks):
            allow_p = is_last_prefix_ok and (idx == k - 1)
            if not token_matches_metric(tok, exp_list[idx], allow_prefix=allow_p):
                ok = False
                break
        if ok:
            # If single token, be extra strict so we don't strip a real number in prose
            if k == 1:
                tok0 = candidate_toks[0]
                prefix_text = text[: m.start()].rstrip()
                # Safe if ends with K/M
                if re.search(r"[KkMm]$", tok0):
                    return True
                # Exact views match when replies==reposts==likes==0 (e.g. "我先来我是1 59", "听说是 333")
                if replies == 0 and reposts == 0 and likes == 0 and token_matches_metric(tok0, views, allow_prefix=False) and views >= 10:
                    return True
                # Avoid stripping prose numbers like "只有 2" or "约 4200" or "第 1"
                if re.search(r"(?:只有|约|大概|超过|不到|高达|花了|用了|第|共|剩|加起来|卖|赚|亏|涨|跌|差|足足|整整|比|有|到|从|把|给|和|买|要|等|满|破|多|少|近|才|仅|连|已|为|在)\s*$", prefix_text):
                    return False
                if re.search(r"[。！？!?…~～🤣😂😭😎🐶🤡👍🔥💀🫡🙏❤️]+$", prefix_text):
                    return True
                if token_matches_metric(tok0, views, allow_prefix=False) and views >= 10:
                    return True
                # Exact replies match at end of clean sentence/clause (even if slightly under cap due to quote/emoji)
                if replies >= 2 and tok0 == str(replies) and re.search(r"[\u4e00-\u9fff吧啊呢吗呀了的看]$", prefix_text):
                    return True
                return False
            return True

        # Case 2: first token == replies AND (last token == views OR second token == reposts with 3-4 numeric tokens ending in K/M)
        if k >= 2 and replies > 0:
            if views > 0 and token_matches_metric(candidate_toks[0], replies, allow_prefix=False) and token_matches_metric(candidate_toks[-1], views, allow_prefix=is_last_prefix_ok):
                return True
            if k >= 3 and reposts > 0 and candidate_toks[0] == str(replies) and candidate_toks[1] == str(reposts) and re.search(r"[KkMm]$", candidate_toks[-1]):
                return True

        # Case 3: subsequence skipping one missing column (e.g. replies was None in Excel -> toks match [lk, vw] or [rt, vw])
        if k >= 2:
            ei = 0
            matched_cnt = 0
            for idx, tok in enumerate(candidate_toks):
                allow_p = is_last_prefix_ok and (idx == k - 1)
                found = False
                while ei < len(exp_list):
                    if token_matches_metric(tok, exp_list[ei], allow_prefix=allow_p):
                        ei += 1
                        matched_cnt += 1
                        found = True
                        break
                    ei += 1
                if not found:
                    break
            if matched_cnt == k:
                return True
        return False

    # Try stripping longest matching suffix of toks (from full toks down to 1)
    for start in range(len(toks)):
        sub = toks[start:]
        if match_subseq(sub, expected, is_last_prefix_ok=hit_cap):
            # Reconstruct exact substring to cut from the right
            pattern = r"".join(r"\s+" + re.escape(t) for t in sub) + r"\s*$"
            new_text = re.sub(pattern, "", text).rstrip()
            return new_text, True

    # Fallback: if last token has K/M and matches views (e.g. "1 2.3K" where rep was None in Excel)
    if len(toks) >= 2 and re.search(r"[KkMm]$", toks[-1]) and token_matches_metric(toks[-1], views, allow_prefix=False):
        pattern = r"".join(r"\s+" + re.escape(t) for t in toks) + r"\s*$"
        # Only strip trailing cluster of 2..4 pure numbers ending in verified views
        new_text = re.sub(pattern, "", text).rstrip()
        return new_text, True

    return text, False


def split_quote(text: str) -> tuple[str, str]:
    """Separate author's own text from inline scraped Quote block."""
    # Pattern 1: newline Quote newline ...
    m = re.search(r"\n\s*Quote\s*\n(.*)$", text, re.S)
    if m:
        return text[: m.start()].strip(), m.group(1).strip()
    # Pattern 2: space Quote <Author/Handle> ...
    m2 = re.search(r"\s+Quote\s+([A-Za-z\u4e00-\u9fff@_].*)$", text, re.S)
    if m2:
        main = text[: m2.start()].strip()
        if len(main) >= 6:
            return main, m2.group(1).strip()
    return text, ""


def strip_media_and_urls(text: str) -> tuple[str, bool, str]:
    """Clean trailing t.co / x.com links, poll footers, video credits, and timestamps."""
    has_media = False
    embedded_urls = []

    # Video timestamps like "0:04 / 0:10" or "\n0:48\n0:54"
    if re.search(r"(?:^|\s)\d{1,2}:\d{2}\s*/\s*\d{1,2}:\d{2}\s*$", text):
        text = re.sub(r"(?:^|\s)\d{1,2}:\d{2}\s*/\s*\d{1,2}:\d{2}\s*$", "", text).strip()
        has_media = True
    if re.search(r"(?:\n\d{1,2}:\d{2}){1,3}\s*$", text):
        text = re.sub(r"(?:\n\d{1,2}:\d{2}){1,3}\s*$", "", text).strip()
        has_media = True

    # X Poll footer like "\n61 votes\n·\n23 hours left"
    if re.search(r"\n\d+\s+votes\s*\n·.*$", text, re.S):
        text = re.sub(r"\n\d+\s+votes\s*\n·.*$", "", text, flags=re.S).strip()
        has_media = True

    # Embedded video source credit like "From DIADEM DIADEM" or "From 888 888"
    if re.search(r"\s+From\s+(\S+)\s+\1\s*$", text):
        text = re.sub(r"\s+From\s+(\S+)\s+\1\s*$", "", text).strip()
        has_media = True

    # Embedded t.co or x.com/status URLs at end or standalone lines
    urls = re.findall(r"(?:https?://)?(?:t\.co/\w+|x\.com/\S+|twitter\.com/\S+)", text)
    if urls:
        embedded_urls.extend(urls)
        has_media = True
        text = re.sub(r"\s*(?:https?://)?(?:t\.co/\w+|x\.com/\S+|twitter\.com/\S+)", "", text)

    # Strip bare link label left dangling after URL removal (e.g. "\nGitHub：" or "\n论文：")
    text = re.sub(r"\n+(?:GitHub|论文|原文|链接|地址|项目地址|开源地址|传送门|直达|入口)[：:]\s*$", "", text, flags=re.I)

    # Strip invisible line-separator chars (\u2028, \u2029, \u200b) that break JSONL splitlines()
    text = text.replace("\u2028", "\n").replace("\u2029", "\n").replace("\u200b", "").replace("\ufeff", "")
    # Collapse 3+ blank lines to max 2, strip trailing spaces on each line
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text, has_media, " ".join(embedded_urls)


def is_japanese_or_non_zh(text: str) -> bool:
    """Reject pure English or Japanese tweets (Kanji shares CJK range with Chinese)."""
    kana = len(re.findall(r"[\u3040-\u30ff]", text))
    if kana >= 4:
        return True
    zh = count_zh(text)
    if zh < 3:
        return True
    # Also reject English posts with only a Japanese hashtag like #BrasilxJapão
    latin = len(re.findall(r"[A-Za-z]", text))
    if latin > 80 and zh < 10:
        return True
    return False


def looks_mid_sentence_truncated(text: str, raw_len: int) -> bool:
    """Catch long-post 'Show more' or mid-sentence cuts (e.g. ending in comma/half-word)."""
    t = text.strip()
    if re.search(r"[，、]$", t):
        return True
    if re.match(r"^[，。、！？\s]*(?:岁，|部测试！|的把)", t):
        return True
    # Catch scraped long tweets cut mid-clause around 110-255 chars
    if 105 <= raw_len <= 255 and re.search(r"(?:卖|可能|张一鸣\s*43|Gemini\s*4|Anthropic)$", t):
        return True
    return False


def is_reply_noise(text: str) -> bool:
    t = text.strip()
    if t.startswith("Replying to @"):
        return True
    # Direct @reply to someone other than @grok at start (e.g. "@kngq929032491 感谢兄弟支持！")
    m = re.match(r"^@([A-Za-z0-9_]+)\s*", t)
    if m:
        handle = m.group(1).lower()
        if handle not in {"grok", "openai", "anthropicai", "google", "googledeepmind", "elonmusk", "sama", "thsottiaux", "cursor_ai", "deepseek_ai", "claudeai"}:
            # If the rest is short conversational reply (<45 chars), treat as reply noise
            rest = t[m.end():].strip()
            if len(rest) < 45:
                return True
    return False


def is_media_dependent(text: str, quoted: str) -> bool:
    """Flag posts that make little sense without an attached image/video/quote."""
    t = text.strip()
    compact = re.sub(r"\s+", "", t)
    # Bare trailing colon expecting an image below ("程序员的未来:" / "如今 X 简中圈创作者现状：")
    if re.search(r"[:：]\s*$", t) and len(compact) <= 32:
        return True
    # Very short deictic pointer to an unseen picture/video/post
    if len(compact) <= 32 and re.search(r"(?:这张图|看图|如图|下图|图里|这个视频|这段视频|下面这个|看看这个|这图|这照片|这些照片|看看大佬做的这个)", compact):
        return True
    if not quoted and len(compact) <= 22 and re.search(r"^(?:笑死|离谱|真的假的|牛逼|太强了|这也行|我靠|卧槽)[！!？?。\.🤣😂😭]*$", compact):
        return True
    return False


# ---------- Domain, Entities, Vibe Form & Trigger Extraction ----------

AI_DOMAIN_RE = re.compile(
    r"(?i)(?:\bai\b|agi|llm|asi|rsi|mcp|rag|api|gpu|tpu|hbm|cuda|token|prompt|agent|vibe\s*coding|benchmark|swe|"
    r"openai|chatgpt|gpt|sora|codex|o1|o3|o4|astra|sol|"
    r"anthropic|claude|fable|opus|sonnet|haiku|dario|达里奥|"
    r"google|deepmind|gemini|neon|carbon|hydrogen|argon|krypton|antigravity|varun|logan|notebooklm|veo|imagen|nano\s*banana|"
    r"deepseek|梁文锋|梁圣|鲸鱼|"
    r"qwen|千问|通义|glm|智谱|kimi|月之暗面|豆包|字节|seedream|seedance|即梦|混元|元宝|腾讯|腾子|workbuddy|文心|百度|minimax|阶跃|星火|"
    r"xai|grok|马斯克|老马|musk|tesla|fsd|星舰|optimus|"
    r"nvidia|英伟达|黄仁勋|老黄|显卡|算力|芯片|台积电|博通|amd|intel|"
    r"meta|llama|muse|扎克伯格|apple|苹果|siri|cursor|windsurf|trae|copilot|devin|github|openclaw|龙虾|blender|threejs|unity|"
    r"大模型|模型|微调|蒸馏|推理|训练|开源|闭源|跑分|榜单|盲测|灰测|灰度|降智|封号|风控|额度|白嫖|订阅|会员|手搓|代码|编程|程序员|开发者|前端|后端|爬虫|自动化|智能体|世界模型|多模态|生图|视频生成|语音|机器人|人形机器人)"
)

ENTITY_PATTERNS = [
    ("GPT-6.2 Astra", r"(?i)6\.2\s*astra|astra"),
    ("GPT-6.2 Sol", r"(?i)6\.2\s*sol|\bsol\b"),
    ("GPT-6.2", r"(?i)gpt[-\s]?6\.2|6\.2"),
    ("GPT/ChatGPT", r"(?i)chatgpt|gpt"),
    ("OpenAI", r"(?i)openai|奥特曼|altman|tibo"),
    ("Claude Fable 5.2", r"(?i)fable\s*5\.2|fable"),
    ("Claude Opus 5.5", r"(?i)opus\s*5\.5|opus"),
    ("Claude Code", r"(?i)claude\s*code"),
    ("Claude/Anthropic", r"(?i)claude|anthropic|达里奥|dario"),
    ("Gemini 4 Neon", r"(?i)neon"),
    ("Gemini 4 Carbon", r"(?i)carbon"),
    ("Gemini 4 Hydrogen", r"(?i)hydrogen"),
    ("Gemini", r"(?i)gemini|谷歌|google|deepmind"),
    ("Antigravity", r"(?i)antigravity|varun"),
    ("DeepSeek", r"(?i)deepseek|梁文锋|梁圣|鲸鱼"),
    ("豆包/字节", r"(?i)豆包|字节|seedream|seedance|即梦"),
    ("Qwen/阿里", r"(?i)qwen|千问|通义|阿里"),
    ("GLM/智谱", r"(?i)\bglm\b|智谱"),
    ("Kimi", r"(?i)\bkimi\b"),
    ("混元/腾讯", r"(?i)混元|元宝|腾子|腾讯|workbuddy"),
    ("Grok/xAI", r"(?i)grok|xai|马斯克|老马"),
    ("Meta/Muse", r"(?i)\bmuse\b|\bmeta\b|扎克伯格"),
    ("英伟达/黄仁勋", r"(?i)英伟达|nvidia|黄仁勋|老黄|算力|显卡|tpu|芯片"),
    ("Cursor/Codex", r"(?i)cursor|codex|ide"),
    ("国内大模型", r"国产|国内.*模型|中国.*模型|文心|百度"),
]


OFFTOPIC_NSFW_RE = re.compile(
    r"(?:少妇|商K|商k|约炮|看片|走光|淫商|色情|情色|嫖|足浴|洗脚城|技师|丝袜|黑丝|胸部|大胸|脱衣服|床戏|成人片|av女优|片源)"
)


def classify_domain(text: str) -> str:
    if OFFTOPIC_NSFW_RE.search(text):
        return "日常/泛聊"
    # If the ONLY AI match is "@grok" while asking a non-AI question (e.g. gossip/dating/entertainment), don't put into pure AI核心
    text_no_grok = re.sub(r"(?i)@grok", "", text)
    return "AI核心" if AI_DOMAIN_RE.search(text_no_grok) else "日常/泛聊"


def length_tier(n: int) -> str:
    if n <= 30:
        return "极短(<=30字)"
    if n <= 70:
        return "短帖(31-70字)"
    if n <= 150:
        return "中帖(71-150字)"
    return "长帖(>150字)"


def classify_vibe_form(text: str, char_len: int) -> str:
    t = text.strip()
    if char_len > 150:
        return "深度观察/长帖"
    if re.search(r"(?:突发|重磅|爆料|刚刚|惊现|官宣|发布|上线|开源|上市|IPO|灰度|灰测|重置|开放)", t) and char_len >= 25:
        return "吃瓜/快讯/爆料"
    if re.search(r"(?:二选一|四选一|＞|>|vs|VS|第一档|第二档|对比|不如|平替|吊打|便宜|贵|美金|美元|\$|刀|块钱|元|性价比|账单)", t):
        return "对比/排行/算账"
    if re.search(r"(?:@grok|不懂就问|问个|你们觉得|你会选|你会留|怎么看|是不是|真的有人|为什么|为啥|啥情况|\?|？)", t) and (t.endswith(("?", "？")) or "？" in t or "?" in t):
        return "提问/拉互动"
    if re.search(r"(?:笑死|讲个笑话|冷知识|郑重声明|商业模式|焚诀|小剧场|我：|老板：|虚假的|真正的|正确的.*方式)", t):
        return "玩梗/段子/反差"
    if re.search(r"(?:封号|封禁|降智|额度|坑|气死|无语|傻|烂|离谱|吐槽|骂|难受|白嫖|睡不着|熬夜|崩溃|真香|卧槽|操|妈的|他🐎)", t):
        return "吐槽/痛点/情绪"
    if char_len <= 42:
        return "一句随感/暴论"
    return "圈内短评/观察"


def extract_entities(text: str) -> list[str]:
    found = []
    for label, pat in ENTITY_PATTERNS:
        if re.search(pat, text):
            # Avoid duplicate parent if child already added
            if label == "GPT-6.2" and any(x.startswith("GPT-6.2 ") for x in found):
                continue
            if label == "GPT/ChatGPT" and any("GPT" in x for x in found):
                continue
            if label == "Claude/Anthropic" and any("Claude" in x for x in found):
                continue
            if label == "Gemini" and any("Gemini" in x for x in found):
                continue
            found.append(label)
        if len(found) >= 3:
            break
    return found


def detect_situation(text: str, domain: str) -> str:
    if domain != "AI核心":
        if re.search(r"(?:买|钱|赚|工资|月入|贵|便宜|股票|投资)", text):
            return "日常消费或赚钱话题随口一聊"
        if re.search(r"(?:吃|睡|下午|晚上|周末|出门|朋友|女朋友|女大|游戏)", text):
            return "日常生活随手发一条动态"
        return "刷X时突然想到的生活杂谈"
    if re.search(r"(?:封号|封禁|地区|风控|\+86|梯子|申诉|卡死|绑卡|Stripe|Wise)", text):
        return "国内用户遇到账号风控、地区限制或支付门槛"
    if re.search(r"(?:额度|重置|限制|五小时|订阅|会员|价格|便宜|贵|美金|美元|\$|刀|涨价|白嫖|免费)", text):
        return "聊AI订阅价格、额度政策或性价比账单"
    if re.search(r"(?:灰度|灰测|跳票|延期|迟迟不发|等|睡醒|发布|偷跑|新模型|爆料|代号)", text):
        return "蹲守新模型发布、灰测权限或外网爆料"
    if re.search(r"(?:跑分|榜单|盲测|第一|吊打|平替|不如|强|弱|＞|>|vs|三档|排名)", text):
        return "对比几家主流模型的强弱表现和江湖地位"
    if re.search(r"(?:代码|编程|程序员|开发|手搓|threejs|blender|bug|前端|IDE|Agent|Vibe)", text, re.I):
        return "聊AI写代码、Agent工具链或开发者日常体感"
    if re.search(r"(?:IPO|上市|股票|市值|抄底|英伟达|黄仁勋|算力|芯片|TPU|收购|辞职|复职|政府|总统)", text):
        return "围观AI巨头资本动向、芯片算力或高层商战"
    if re.search(r"(?:蒸馏|开源|闭源|API|本地|私有)", text):
        return "聊模型开源生态、蒸馏争议或API开放动作"
    if "@grok" in text.lower():
        return "在X上直接艾特 @grok 抛出一个犀利问题或吐槽"
    if re.search(r"(?:朋友|家人|普通人|入门|学|效率|工作|取代|失业)", text):
        return "聊AI圈内外认知反差或普通人用AI的真实场景"
    return "刷AI时间线时的即时想法与短评"


def normalize_author_short(author: str) -> str:
    a = (author or "").strip()
    if "兴雨" in a or "YxzRainy" in a:
        return "兴雨"
    if "JangXiin" in a:
        return "JangXiin"
    if "Yuziyyaa" in a:
        return "Yuziyyaa"
    if "Dzy" in a or "j4kcdq" in a:
        return "Dzy"
    if "果汁仙人" in a or "mxllkm" in a:
        return "果汁仙人"
    # Clean handle in parens if long
    a = re.sub(r"\s*@\S+", "", a).strip()
    return a[:14] if a else "中文区AI博主"


def build_trigger_prompt(rec: dict[str, Any], rng: random.Random) -> str:
    """Build a natural, non-leaky, varied User prompt for SFT training."""
    entities = rec["entities"]
    situation = rec["situation"]
    vibe = rec["vibe_form"]
    char_len = rec["char_len"]
    author_short = rec["author_short"]
    event_note = rec.get("event_note", "").strip()
    quoted = rec.get("quoted_context", "").strip()

    # Length guidance bucket (approximate, natural)
    if char_len <= 25:
        len_hint = "20字左右，极短一句话说完"
    elif char_len <= 55:
        len_hint = "40～60字，短平快"
    elif char_len <= 110:
        len_hint = "80～110字左右"
    elif char_len <= 180:
        len_hint = "130～180字"
    else:
        len_hint = "200字以上的完整观察"

    # Subject phrase
    subj = "、".join(entities) if entities else ("AI圈" if rec["domain"] == "AI核心" else "生活日常")

    # If we have a real per-post event note or quoted snippet, prioritize it!
    context_bits = []
    if event_note:
        context_bits.append(f"背景：{event_note[:100]}")
    elif quoted:
        q_clean = re.sub(r"\s+", " ", quoted)[:90]
        context_bits.append(f"引用的原帖片段：{q_clean}")
    else:
        context_bits.append(f"话题：{subj}（{situation}）")

    ctx = context_bits[0]

    # Diverse prompt phrasings so model does NOT overfit to one single user prompt template!
    templates = [
        f"{ctx}\n帮我写一条中文 X 推文，风格偏{author_short}，形态：{vibe}，篇幅{len_hint}。直接给正文，像真人随手发的。",
        f"围绕这个场景发条推：{ctx}\n语感参考「{author_short}」，走「{vibe}」路子，大概{len_hint}，别端着也别写总结。",
        f"想发一条关于「{subj}」的 X 动态。\n{ctx}\n要求：{vibe}，{len_hint}，自然口语，直接输出推文。",
        f"{ctx}\n用{author_short}平时刷 X 的语气随手回一条，{vibe}，{len_hint}。",
        f"素材切口：{ctx}\n写一条中文区 X 帖子（{vibe}，{len_hint}），像真人在群里吐槽一样自然，不要AI味。",
    ]
    return rng.choice(templates)


def dedup_key(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffa-z0-9]", "", text.lower())


# ---------- Excel Styling Helper ----------

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Microsoft YaHei", size=10)
ALT_FILL = PatternFill("solid", fgColor="F5F8FC")


def write_styled_sheet(wb: openpyxl.Workbook, title: str, headers: list[str], rows: list[list[Any]], col_widths: list[int], wrap_cols: set[int]):
    ws = wb.create_sheet(title=title)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(rows) + 1)}"

    for r_idx, row in enumerate(rows, start=2):
        ws.append(row)
        is_alt = (r_idx % 2 == 1)
        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.font = BODY_FONT
            if is_alt:
                cell.fill = ALT_FILL
            cell.alignment = Alignment(
                vertical="top",
                horizontal="left" if c_idx in wrap_cols else "center",
                wrap_text=(c_idx in wrap_cols),
            )
    for i, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    return ws


# ---------- Main Pipeline ----------

def process_four_bloggers(src_path: pathlib.Path) -> tuple[list[dict], list[dict], list[dict]]:
    wb = openpyxl.load_workbook(src_path, read_only=True)
    clean_rows, trunc_rows, filt_rows = [], [], []
    rng = random.Random(20261126)

    for sname in wb.sheetnames:
        ws = wb[sname]
        rows = list(ws.iter_rows(values_only=True))
        cap = SCRAPER_CAPS.get(sname, 59)
        for idx, r in enumerate(rows[1:], start=2):
            if not r or len(r) < 3 or r[2] is None:
                continue
            author = str(r[0] or sname).strip()
            posted_at = str(r[1] or "").strip()
            raw = str(r[2]).strip()
            views = parse_int(r[3] if len(r) > 3 else 0)
            likes = parse_int(r[4] if len(r) > 4 else 0)
            reposts = parse_int(r[5] if len(r) > 5 else 0)
            replies = parse_int(r[6] if len(r) > 6 else 0)
            url = str(r[7] or "").strip()

            raw_len = len(raw)
            has_newline = ("\n" in raw)
            hit_cap = (cap <= raw_len <= cap + 2) and (not has_newline)

            # 1. Strip leading day prefix
            t, had_day_prefix = strip_day_prefix(raw, posted_at)

            # 2. Check reply noise early (before Quote split)
            if is_reply_noise(t):
                filt_rows.append({
                    "source": f"四位博主:{sname}",
                    "author": author,
                    "posted_at": posted_at,
                    "reason": "回复他人(@reply)",
                    "raw_text": raw,
                    "views": views,
                    "likes": likes,
                    "url": url,
                })
                continue

            # 3. Split inline Quote block
            t_no_quote, quoted_ctx = split_quote(t)
            had_quote = bool(quoted_ctx)

            # 4. Strip trailing engagement metrics verified against actual row columns
            t_clean, stripped_metrics = strip_trailing_metrics(t_no_quote, replies, reposts, likes, views, hit_cap=hit_cap)

            # 5. Strip media timestamps & trailing t.co / x.com URLs
            t_clean, has_media, embedded_url = strip_media_and_urls(t_clean)

            # 6. Check Chinese / Japanese / too short
            if is_japanese_or_non_zh(t_clean):
                filt_rows.append({
                    "source": f"四位博主:{sname}",
                    "author": author,
                    "posted_at": posted_at,
                    "reason": "非中文/日文/纯链接",
                    "raw_text": raw,
                    "views": views,
                    "likes": likes,
                    "url": url,
                })
                continue

            compact_len = len(re.sub(r"\s+", "", t_clean))
            if compact_len < 6:
                filt_rows.append({
                    "source": f"四位博主:{sname}",
                    "author": author,
                    "posted_at": posted_at,
                    "reason": f"过短碎句({compact_len}字)",
                    "raw_text": raw,
                    "views": views,
                    "likes": likes,
                    "url": url,
                })
                continue

            # 7. Strict Completeness Decision
            if looks_mid_sentence_truncated(t_clean, raw_len):
                trunc_rows.append({
                    "source": f"四位博主:{sname}",
                    "author": author,
                    "posted_at": posted_at,
                    "truncated_snippet": t_clean,
                    "raw_len": raw_len,
                    "views": views,
                    "likes": likes,
                    "url": url,
                    "raw_text": raw,
                })
                continue
            elif has_newline or raw_len > cap + 2:
                completeness = "完整原文"
            elif stripped_metrics:
                completeness = "完整(已洗掉尾部互动数)"
            elif had_quote and len(t_no_quote) >= 6:
                completeness = "完整(已拆分Quote引文)"
            elif raw_len < cap:
                completeness = "完整短帖"
            else:
                # Hit exact single-line scraper cap with NO footer match & NO Quote split -> TRUNCATED!
                trunc_rows.append({
                    "source": f"四位博主:{sname}",
                    "author": author,
                    "posted_at": posted_at,
                    "truncated_snippet": t_clean,
                    "raw_len": raw_len,
                    "views": views,
                    "likes": likes,
                    "url": url,
                    "raw_text": raw,
                })
                continue

            domain = classify_domain(t_clean)
            vibe = classify_vibe_form(t_clean, compact_len)
            media_dep = is_media_dependent(t_clean, quoted_ctx)
            entities = extract_entities(t_clean)
            situation = detect_situation(t_clean, domain)

            rec = {
                "source": f"四位博主:{sname}",
                "author": author,
                "author_short": normalize_author_short(author),
                "posted_at": posted_at,
                "clean_text": t_clean,
                "char_len": compact_len,
                "length_tier": length_tier(compact_len),
                "domain": domain,
                "vibe_form": vibe,
                "completeness": completeness,
                "media_dependent": media_dep,
                "has_quote_or_media": had_quote or has_media,
                "quoted_context": quoted_ctx,
                "event_note": "",
                "entities": entities,
                "situation": situation,
                "views": views,
                "likes": likes,
                "reposts": reposts,
                "replies": replies,
                "url": url,
                "raw_text": raw,
            }
            rec["trigger_prompt"] = build_trigger_prompt(rec, rng)
            clean_rows.append(rec)
    wb.close()
    return clean_rows, trunc_rows, filt_rows


def process_other_excels() -> tuple[list[dict], list[dict]]:
    clean_rows, filt_rows = [], []
    rng = random.Random(20261127)

    for cfg in OTHER_EXCELS:
        fp = cfg["path"]
        if not fp.exists():
            continue
        wb = openpyxl.load_workbook(fp, read_only=True)
        for sname in cfg["sheets"]:
            if sname not in wb.sheetnames:
                continue
            ws = wb[sname]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            hdr = [str(c).strip() if c is not None else "" for c in rows[0]]
            idx_map = {}
            for key, col_name in cfg["col_map"].items():
                if col_name in hdr:
                    idx_map[key] = hdr.index(col_name)

            def get_val(row, k):
                i = idx_map.get(k)
                if i is None or i >= len(row) or row[i] is None:
                    return ""
                return str(row[i]).strip()

            for r in rows[1:]:
                if not r:
                    continue
                raw = get_val(r, "text")
                if not raw:
                    continue
                if "author" in idx_map:
                    a = get_val(r, "author")
                    h = get_val(r, "handle")
                    author = f"{a} {h}".strip() if h and h not in a else a
                else:
                    author = cfg.get("default_author", "中文区AI博主")
                posted_at = get_val(r, "time")
                views = parse_int(get_val(r, "views"))
                likes = parse_int(get_val(r, "likes"))
                reposts = parse_int(get_val(r, "reposts"))
                replies = parse_int(get_val(r, "replies"))
                url = get_val(r, "url")
                event_note = get_val(r, "event")

                if is_reply_noise(raw):
                    filt_rows.append({
                        "source": fp.name,
                        "author": author,
                        "posted_at": posted_at,
                        "reason": "回复他人(@reply)",
                        "raw_text": raw,
                        "views": views,
                        "likes": likes,
                        "url": url,
                    })
                    continue

                t_no_quote, quoted_ctx = split_quote(raw)
                t_clean, has_media, _ = strip_media_and_urls(t_no_quote)

                if is_japanese_or_non_zh(t_clean):
                    filt_rows.append({
                        "source": fp.name,
                        "author": author,
                        "posted_at": posted_at,
                        "reason": "非中文/日文/纯链接",
                        "raw_text": raw,
                        "views": views,
                        "likes": likes,
                        "url": url,
                    })
                    continue

                if re.search(r"[，、]$", t_clean.strip()):
                    filt_rows.append({
                        "source": fp.name,
                        "author": author,
                        "posted_at": posted_at,
                        "reason": "疑似长帖截断(逗号结尾)",
                        "raw_text": raw,
                        "views": views,
                        "likes": likes,
                        "url": url,
                    })
                    continue

                compact_len = len(re.sub(r"\s+", "", t_clean))
                if compact_len < 6:
                    filt_rows.append({
                        "source": fp.name,
                        "author": author,
                        "posted_at": posted_at,
                        "reason": f"过短碎句({compact_len}字)",
                        "raw_text": raw,
                        "views": views,
                        "likes": likes,
                        "url": url,
                    })
                    continue

                domain = classify_domain(t_clean)
                vibe = classify_vibe_form(t_clean, compact_len)
                media_dep = is_media_dependent(t_clean, quoted_ctx)
                entities = extract_entities(t_clean)
                situation = detect_situation(t_clean, domain)

                rec = {
                    "source": fp.name,
                    "author": author,
                    "author_short": normalize_author_short(author),
                    "posted_at": posted_at,
                    "clean_text": t_clean,
                    "char_len": compact_len,
                    "length_tier": length_tier(compact_len),
                    "domain": domain,
                    "vibe_form": vibe,
                    "completeness": "完整原文",
                    "media_dependent": media_dep,
                    "has_quote_or_media": bool(quoted_ctx) or has_media,
                    "quoted_context": quoted_ctx,
                    "event_note": event_note,
                    "entities": entities,
                    "situation": situation,
                    "views": views,
                    "likes": likes,
                    "reposts": reposts,
                    "replies": replies,
                    "url": url,
                    "raw_text": raw,
                }
                rec["trigger_prompt"] = build_trigger_prompt(rec, rng)
                clean_rows.append(rec)
        wb.close()
    return clean_rows, filt_rows


def deduplicate(records: list[dict]) -> list[dict]:
    """Deduplicate by URL and normalized text, keeping the longer/richer record."""
    by_url: dict[str, dict] = {}
    no_url: list[dict] = []
    for r in records:
        u = (r.get("url") or "").split("?")[0].strip().lower()
        if u:
            prev = by_url.get(u)
            if prev is None:
                by_url[u] = r
            else:
                # Prefer longer clean_text or record with event_note
                score_new = (len(r["clean_text"]) + (50 if r.get("event_note") else 0))
                score_old = (len(prev["clean_text"]) + (50 if prev.get("event_note") else 0))
                if score_new > score_old:
                    by_url[u] = r
        else:
            no_url.append(r)

    merged = list(by_url.values()) + no_url
    seen_text: set[str] = set()
    final: list[dict] = []
    # Sort longer first so exact duplicates keep richest version
    merged.sort(key=lambda x: (len(x["clean_text"]), 1 if x.get("event_note") else 0), reverse=True)
    for r in merged:
        k = dedup_key(r["clean_text"])
        if not k or k in seen_text:
            continue
        seen_text.add(k)
        final.append(r)
    # Sort neatly by author then posted_at desc
    final.sort(key=lambda x: (x["author_short"], x.get("posted_at", "")), reverse=False)
    for i, r in enumerate(final, start=1):
        r["id"] = f"T{i:04d}"
    return final


def save_training_excel(path: pathlib.Path, clean: list[dict], trunc: list[dict], filt: list[dict], title_prefix: str):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Sheet 1: Clean training-ready
    h1 = [
        "编号", "来源", "博主", "发布时间", "清洗后完整正文(SFT Output)",
        "字数", "篇幅档位", "领域", "自然形态", "是否依赖配图",
        "建议训练输入(SFT User Prompt)", "完整度判定", "引文/时事背景",
        "浏览", "点赞", "原帖链接", "原始抓取值(留档)",
    ]
    r1 = [
        [
            r["id"], r["source"], r["author_short"], r["posted_at"], r["clean_text"],
            r["char_len"], r["length_tier"], r["domain"], r["vibe_form"],
            "是(建议纯文训练排除)" if r["media_dependent"] else "否(纯文可用)",
            r["trigger_prompt"], r["completeness"],
            r.get("event_note") or r.get("quoted_context") or "",
            r["views"], r["likes"], r["url"], r["raw_text"],
        ]
        for r in clean
    ]
    write_styled_sheet(
        wb, "训练可用_完整清洗", h1, r1,
        col_widths=[9, 18, 13, 18, 52, 8, 14, 11, 16, 18, 48, 20, 32, 10, 8, 36, 40],
        wrap_cols={5, 11, 13, 16, 17},
    )

    # Sheet 2: Truncated awaiting URL refetch
    if trunc:
        h2 = ["序号", "来源", "博主", "发布时间", "截断残片(禁用训练)", "原长度", "浏览", "点赞", "原帖链接(可用于补抓全文)", "状态"]
        r2 = [
            [i, t["source"], normalize_author_short(t["author"]), t["posted_at"], t["truncated_snippet"], t["raw_len"], t["views"], t["likes"], t["url"], "待按URL补全原文"]
            for i, t in enumerate(trunc, start=1)
        ]
        write_styled_sheet(
            wb, "已截断_待URL补全", h2, r2,
            col_widths=[8, 16, 13, 18, 52, 9, 10, 8, 44, 18],
            wrap_cols={5, 9},
        )

    # Sheet 3: Filtered archive
    h3 = ["序号", "来源", "博主", "发布时间", "过滤原因", "原文", "浏览", "点赞", "链接"]
    r3 = [
        [i, f["source"], normalize_author_short(f["author"]), f["posted_at"], f["reason"], f["raw_text"], f["views"], f["likes"], f["url"]]
        for i, f in enumerate(filt, start=1)
    ]
    write_styled_sheet(
        wb, "过滤留档_回复英文与短碎", h3, r3,
        col_widths=[8, 18, 13, 18, 18, 48, 10, 8, 40],
        wrap_cols={6, 9},
    )

    # Sheet 4: Summary dashboard
    ai_pure = [r for r in clean if r["domain"] == "AI核心" and not r["media_dependent"]]
    all_pure = [r for r in clean if not r["media_dependent"]]
    summary_rows = [
        ["总览指标", f"{title_prefix} - 完整清洗可用总条数", len(clean)],
        ["总览指标", "其中：纯文可用（非配图依赖，可直接进 SFT）", len(all_pure)],
        ["总览指标", "其中：AI核心 + 纯文可用（推荐首轮主力训练集）", len(ai_pure)],
        ["总览指标", "其中：依赖配图（保留在表内，纯文训练默认排除）", len(clean) - len(all_pure)],
        ["总览指标", "已截断残片（已隔离，绝不污染训练，留URL待补抓）", len(trunc)],
        ["总览指标", "过滤留档（纯回复/非中文/极短碎句）", len(filt)],
        ["", "", ""],
    ]
    for k, v in Counter(r["author_short"] for r in clean).most_common(15):
        summary_rows.append(["按博主分布(完整清洗)", k, v])
    summary_rows.append(["", "", ""])
    for k, v in Counter(r["vibe_form"] for r in clean).most_common():
        summary_rows.append(["按自然形态分布", k, v])
    summary_rows.append(["", "", ""])
    for k, v in Counter(r["length_tier"] for r in clean).most_common():
        summary_rows.append(["按篇幅分布", k, v])
    summary_rows.append(["", "", ""])
    for k, v in Counter(r["domain"] for r in clean).most_common():
        summary_rows.append(["按领域分布", k, v])

    write_styled_sheet(
        wb, "清洗统计总览", ["维度", "类别", "条数"], summary_rows,
        col_widths=[24, 48, 12], wrap_cols={2},
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


SYSTEM_PROMPT_SFT = (
    "你是活跃在 X（Twitter）中文 AI 圈的重度玩家和观察者。"
    "你说话直接、自然、像在群里跟朋友随手聊，不端着、不科普背景、不写公众号总结，也不刻意套模板。"
    "根据用户给的话题或场景，直接输出一条像真人随手发出的中文 X 推文正文。"
)


def export_training_files(master_clean: list[dict], master_trunc: list[dict]):
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Machine-readable clean corpus JSONL (for both training & dynamic Skill sampling)
    corpus_path = OUT_DIR / "clean_corpus.jsonl"
    with corpus_path.open("w", encoding="utf-8") as fp:
        for r in master_clean:
            obj = {k: v for k, v in r.items() if k != "raw_text"}
            fp.write(json.dumps(obj, ensure_ascii=False) + "\n")

    # 2. Pure-text AI-core SFT dataset (OpenAI / 百炼 / 硅基流动 / Fireworks messages format)
    ai_pure = [r for r in master_clean if r["domain"] == "AI核心" and not r["media_dependent"]]
    all_pure = [r for r in master_clean if not r["media_dependent"]]

    rng = random.Random(42)
    ai_shuffled = list(ai_pure)
    rng.shuffle(ai_shuffled)
    val_size = max(50, int(len(ai_shuffled) * 0.05))
    ai_val = ai_shuffled[:val_size]
    ai_train = ai_shuffled[val_size:]

    def write_openai_jsonl(path: pathlib.Path, items: list[dict]):
        with path.open("w", encoding="utf-8") as fp:
            for r in items:
                row = {
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT_SFT},
                        {"role": "user", "content": r["trigger_prompt"]},
                        {"role": "assistant", "content": r["clean_text"]},
                    ]
                }
                fp.write(json.dumps(row, ensure_ascii=False) + "\n")

    write_openai_jsonl(OUT_DIR / "sft_ai_train_openai.jsonl", ai_train)
    write_openai_jsonl(OUT_DIR / "sft_ai_val_openai.jsonl", ai_val)
    write_openai_jsonl(OUT_DIR / "sft_all_persona_openai.jsonl", all_pure)

    # 3. LLaMA-Factory / Unsloth Alpaca JSON format
    alpaca_rows = [
        {
            "instruction": r["trigger_prompt"],
            "input": "",
            "output": r["clean_text"],
            "system": SYSTEM_PROMPT_SFT,
        }
        for r in ai_train
    ]
    (OUT_DIR / "sft_ai_train_alpaca.json").write_text(
        json.dumps(alpaca_rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    alpaca_val = [
        {
            "instruction": r["trigger_prompt"],
            "input": "",
            "output": r["clean_text"],
            "system": SYSTEM_PROMPT_SFT,
        }
        for r in ai_val
    ]
    (OUT_DIR / "sft_ai_val_alpaca.json").write_text(
        json.dumps(alpaca_val, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 4. Truncated URLs CSV for future recovery
    csv_path = OUT_DIR / "truncated_urls_to_refetch.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["author", "posted_at", "views", "likes", "raw_len", "truncated_snippet", "url"])
        # Sort by views desc just so highest-signal recovery is at the top if scraping in batches
        for t in sorted(master_trunc, key=lambda x: x["views"], reverse=True):
            w.writerow([
                normalize_author_short(t["author"]),
                t["posted_at"],
                t["views"],
                t["likes"],
                t["raw_len"],
                t["truncated_snippet"],
                t["url"],
            ])

    return {
        "master_clean_total": len(master_clean),
        "all_pure_text": len(all_pure),
        "ai_pure_text": len(ai_pure),
        "ai_train": len(ai_train),
        "ai_val": len(ai_val),
        "truncated_total": len(master_trunc),
    }


def main():
    # Step 1: Safe idempotent backup of original 四位AI博主帖子汇总.xlsx
    if not FOUR_BACKUP.exists():
        shutil.copy2(FOUR_XLSX, FOUR_BACKUP)
        print(f"Created safety backup: {FOUR_BACKUP}")
    else:
        print(f"Using existing safety backup as clean source: {FOUR_BACKUP}")

    # Step 2: Process 四位AI博主帖子汇总_原始备份.xlsx
    four_clean_raw, four_trunc, four_filt = process_four_bloggers(FOUR_BACKUP)
    four_clean = deduplicate(four_clean_raw)

    # Rewrite 四位AI博主帖子汇总.xlsx into clean training-ready 4-sheet workbook (graceful fallback if Excel is currently open)
    target_four = FOUR_XLSX
    try:
        save_training_excel(target_four, four_clean, four_trunc, four_filt, "四位AI博主")
        print(f"Updated training-ready Excel: {target_four}")
    except PermissionError:
        target_four = FOUR_XLSX.with_name("四位AI博主帖子汇总_训练清洗版.xlsx")
        save_training_excel(target_four, four_clean, four_trunc, four_filt, "四位AI博主")
        print(f"Original Excel is currently open/locked; saved cleaned workbook to: {target_four}")
    print(f"  four_clean={len(four_clean)}, four_trunc={len(four_trunc)}, four_filt={len(four_filt)}")

    # Step 3: Process all other 7 Excels and merge into Master Training Corpus
    other_clean, other_filt = process_other_excels()
    master_clean = deduplicate(four_clean_raw + other_clean)
    master_filt = four_filt + other_filt

    # Also deduplicate truncated rows by URL (and exclude any URL that already has a full text in master_clean!)
    clean_urls = {(r.get("url") or "").split("?")[0].strip().lower() for r in master_clean if r.get("url")}
    seen_t_url = set()
    master_trunc = []
    for t in four_trunc:
        u = (t.get("url") or "").split("?")[0].strip().lower()
        if u and (u in clean_urls or u in seen_t_url):
            continue
        if u:
            seen_t_url.add(u)
        master_trunc.append(t)

    master_xlsx = OUT_DIR / "中文AI博主_全量训练语料总表.xlsx"
    save_training_excel(master_xlsx, master_clean, master_trunc, master_filt, "全量8表合并")
    print(f"Created unified master training Excel: {master_xlsx}")

    stats = export_training_files(master_clean, master_trunc)
    print("\n=== EXPORT STATS ===")
    print(json.dumps(stats, ensure_ascii=False, indent=2))

    # Print 12 random clean samples across length tiers so we can visually verify quality!
    rng = random.Random(123)
    print("\n=== RANDOM SPOT CHECK (12 CLEAN SAMPLES) ===")
    for r in rng.sample(master_clean, min(12, len(master_clean))):
        print(f"[{r['id']}|{r['author_short']}|{r['domain']}|{r['vibe_form']}|{r['char_len']}字|media_dep={r['media_dependent']}|{r['completeness']}]")
        print(f"  USER: {r['trigger_prompt'].replace(chr(10), ' / ')}")
        print(f"  TEXT: {r['clean_text']!r}")


if __name__ == "__main__":
    main()
