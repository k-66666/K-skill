#!/usr/bin/env python3
from __future__ import annotations
import json,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]
rows=[json.loads(x) for x in (root/'data/posts.jsonl').read_text('utf-8').splitlines() if x.strip()]
assert len(rows)>=3497
assert all((r.get('primary_text') or r.get('text')) for r in rows)
for name in ['ai-xingyu','ai-jangxiin','ai-yuziyyaa','ai-dzy']:
    here=root/'.agents/skills'/name
    assert (here/'SKILL.md').exists()
    cross=here/'references/cross-author-corpus.jsonl'
    assert sum(1 for _ in cross.open(encoding='utf-8'))==len(rows), name
    assert (here/'scripts/check_overlap.py').exists()
print('PASS: canonical rows',len(rows),'and all four Skill lookup files are in sync')
