#!/usr/bin/env python3
"""Local source lookup over all four author archives. Standard library only."""
from __future__ import annotations
import argparse, pathlib, json, re, sys
CORPUS=pathlib.Path(__file__).resolve().parent.parent/'references'/'cross-author-corpus.jsonl'
p=argparse.ArgumentParser(description='检索用户上传的本地全部帖子（仅本地，不实时联网）')
p.add_argument('--query',required=True,help='关键词，空格分词，默认多词匹配越多排序越前')
p.add_argument('--author',default='',help='兴雨/JangXiin/Yuziyyaa/Dzy')
p.add_argument('--limit',type=int,default=10)
p.add_argument('--sort',choices=['relevance','views','date'],default='relevance')
p.add_argument('--json',action='store_true');p.add_argument('--raw',action='store_true')
a=p.parse_args();words=[w.lower() for w in re.split(r'\s+',a.query.strip()) if w];matches=[]
for line in CORPUS.read_text('utf-8').splitlines():
 if not line.strip():continue
 r=json.loads(line)
 if a.author and a.author.lower() not in r['author'].lower():continue
 hay=(r.get('primary_text') or r.get('text') or '').lower()
 count=sum(hay.count(w) for w in words)
 if not count:continue
 matches.append((count,r))
if a.sort=='relevance':matches.sort(key=lambda z:(z[0],z[1].get('views_num') or 0),reverse=True)
elif a.sort=='views':matches.sort(key=lambda z:(z[1].get('views_num') or 0,z[0]),reverse=True)
else:matches.sort(key=lambda z:(z[1]['posted_at'],z[0]),reverse=True)
res=[{'author':r['author'],'source_row':r['source_row'],'posted_at':r['posted_at'],'views_num':r.get('views_num'),'url':r['url'],'text':r['text'] if a.raw else r.get('primary_text',r['text']),'flags':r.get('flags',[])} for _,r in matches[:a.limit]]
if a.json:print(json.dumps({'total_matches':len(matches),'results':res,'notice':'素材库并非实时信息，部分有截断或混杂内容'},ensure_ascii=False,indent=2))
else:
 print(f'匹配 {len(matches)} 条；显示 {len(res)} 条。来源为用户提供的本地素材库，不保证原帖完整或内容已核实。')
 for i,r in enumerate(res,1):
  print(f'{i}. {r["author"]} / 行{r["source_row"]} / {r["posted_at"]} / 浏览{r["views_num"]}')
  print(f'   {r["url"]}')
  print('   '+r['text'][:330].replace('\n',' / '))
  if r['flags']:print('   提醒：'+'、'.join(r['flags'][:4]))
