#!/usr/bin/env python3
"""Rebuild all four Skill lookup corpora from the one canonical post database."""
from __future__ import annotations
import json,pathlib

ROOT=pathlib.Path(__file__).resolve().parents[1]
ALIAS={
 'ai-xingyu':('兴雨 @YxzRainy',),
 'ai-jangxiin':('JangXiin @JangXiin',),
 'ai-yuziyyaa':('Yuziyyaa @Yuziyyaa',),
 'ai-dzy':('Dzy @j4kcdq',),
}

def sync(db:pathlib.Path=ROOT/'data/posts.jsonl',root:pathlib.Path=ROOT)->None:
    content=db.read_text(encoding='utf-8')
    records=[json.loads(x) for x in content.splitlines() if x.strip()]
    for skill,names in ALIAS.items():
        refs=root/'.agents/skills'/skill/'references'
        refs.mkdir(parents=True,exist_ok=True)
        (refs/'cross-author-corpus.jsonl').write_text(content,encoding='utf-8')
        (refs/'source-corpus.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in records if r.get('author') in names),encoding='utf-8')
    print('Rebuilt 4 cross-source indices:',len(records),'records')

if __name__=='__main__':sync()
