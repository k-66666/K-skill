#!/usr/bin/env python3
"""full-library cross-author candidate similarity detection; no semantic-plagiarism verdict.
Standard library only, Python >=3.9. Never equate LOW with originality verified.
"""
from __future__ import annotations
import argparse, collections, difflib, json, math, pathlib, re, unicodedata, sys

HERE=pathlib.Path(__file__).resolve().parent.parent
CORPUS=HERE/'references'/'cross-author-corpus.jsonl'
MODEL_RE=re.compile(r'(?i)(gpt[ -]?\d+(?:\.\d+)?(?:\s?(?:astra|sol|pro|max|flash))?|claude(?:\s?code)?|codex|gemini(?:\s?\d+(?:\.\d+)?)?|deepseek(?:\s?v\d+(?:\.\d+)?)?|qwen\s?\d*(?:[-\s]?(?:max|preview))?|grok(?:\s?\d+(?:\.\d+)?)?|anthropic|open\s?ai|google|opus|sonnet|fable(?:\s?\d+(?:\.\d+)?)?|kimi|glm|豆包|千问|千问\d*|智谱|阿里云|马斯克|奥特曼|tibo|模型|ai)',re.I)
NUM_RE=re.compile(r'(?<!\w)\d+(?:\.\d+)?(?:%|倍|万|k|m|美元|小时|天)?',re.I)
URL_RE=re.compile(r'(?:https?://\S+|\bx\.com/\S+)',re.I)

def clean(s:str)->str:
 s=URL_RE.sub('',s)
 return ''.join(ch for ch in unicodedata.normalize('NFKC',s).casefold() if ch.isalnum() or '\u4e00'<=ch<='\u9fff')

def skeleton(s):
 s=unicodedata.normalize('NFKC',URL_RE.sub('',s)).casefold()
 s=MODEL_RE.sub(' 模型名 ',s)
 s=NUM_RE.sub(' 数字 ',s)
 return clean(s)

def ngrams(s,n=4):
 if not s:return set()
 return {s[i:i+n] for i in range(max(1,len(s)-n+1))}

def common_phrase(a,b):
 mt=difflib.SequenceMatcher(None,a,b,autojunk=False).find_longest_match(0,len(a),0,len(b))
 return a[mt.a:mt.a+mt.size]

def load_index():
 rows=[]
 with CORPUS.open(encoding='utf-8') as fp:
  for ln in fp:
   if not ln.strip():continue
   r=json.loads(ln); text=r.get('primary_text') or r.get('text') or ''
   r['_n']=clean(text);r['_s']=skeleton(text)
   r['_g']=ngrams(r['_n']);rows.append(r)
 return rows

def candidates_for(query,rows,top=5):
 q=clean(query); q_s=skeleton(query)
 if len(q)<12:raise ValueError('文案不足12个有效字符，无法可靠筛查')
 q4=ngrams(q)
 # Reweight rare ngrams: repeated model names and generic transitions shouldn't alone yield high risk.
 df=collections.Counter(g for r in rows for g in r['_g'])
 def wt(g):return min(6.5,math.log((1+len(rows))/(1+df.get(g,0)))+1)
 weights={g:wt(g) for g in q4};wsum=sum(weights.values()) or 1
 prelim=[]
 for r in rows:
  g=r['_g']; inter=q4 & g
  if not inter:continue
  cover=sum(weights[x] for x in inter)/wsum
  jacc=len(inter)/max(1,len(q4|g))
  prelim.append((max(cover,jacc*.95),cover,jacc,r))
 prelim.sort(key=lambda v:v[0],reverse=True)
 results=[]
 # Top ~100 prefiltered by TF-IDF overlap; handle shared structure even if model names changed.
 for _,cover,jacc,r in prelim[:120]:
  a=r['_n'];b=r['_s']; seq=difflib.SequenceMatcher(None,q,a,autojunk=False).ratio()
  maskseq=difflib.SequenceMatcher(None,q_s,b,autojunk=False).ratio() if len(q_s)>18 and len(b)>18 else 0
  phrase=common_phrase(q,a)
  length=len(phrase)
  exact=(q==a)
  # HIGH: substantial verbatim text and ordering; not a legal verdict.
  if exact or (length>=min(21,max(12,int(.46*len(q)))) and (seq>=.55 or cover>=.58)) or (cover>=.78 and seq>=.55) or seq>=.84:
   level='高：直接相似/较多独特字句重复，优先重写'
  elif cover>=.35 or seq>=.53 or (length>=11 and len(q)<90) or (maskseq>=.82 and max(seq,cover)>=.25):
   level='中：可能借鉴结构或文本，需逐项人工审阅'
  else:
   level='低：未检出显著字面重合，不代表独立原创'
  score=max(seq,cover, min(1,length/max(1,len(q))),maskseq*.8)
  results.append({'risk':level,'score':round(score,3),'weighted_ngram_coverage':round(cover,3),'seq_ratio':round(seq,3), 'skeleton_ratio':round(maskseq,3),'longest_common_chars':length,'common_phrase':phrase[:85], 'source':{'author':r['author'],'row':r['source_row'],'posted_at':r['posted_at'],'url':r['url'],'excel_text':r.get('text','')[:500], 'analysis_text':r.get('primary_text','')[:500], 'flags':r.get('flags',[])}})
 results.sort(key=lambda z:(2 if z['risk'].startswith('高') else 1 if z['risk'].startswith('中') else 0,z['score']),reverse=True)
 return results[:max(1,top)]

def main():
 p=argparse.ArgumentParser(description='跨四博主本地全部本地文本相似风险筛查（非全网、非语义抄袭鉴定）')
 g=p.add_mutually_exclusive_group(required=True)
 g.add_argument('--text');g.add_argument('--file',help='UTF-8 文案文件');g.add_argument('--batch',help='UTF-8 JSONL，每行可为 {"text":"..."} 或一条 JSON 字符串')
 p.add_argument('--top',type=int,default=5);p.add_argument('--json',action='store_true')
 args=p.parse_args()
 texts=[]
 if args.text is not None:texts=[args.text]
 elif args.file:texts=[pathlib.Path(args.file).read_text('utf-8')]
 else:
  for line in pathlib.Path(args.batch).read_text('utf-8').splitlines():
   if line.strip():
    val=json.loads(line);texts.append(val['text'] if isinstance(val,dict) else val)
 rows=load_index();outputs=[]
 for i,t in enumerate(texts,1):
  try:matches=candidates_for(t,rows,args.top)
  except ValueError as e:
   print(str(e),file=sys.stderr);sys.exit(2)
  outputs.append({'draft_index':i,'text':t,'matches':matches,'disclaimer':'仅比对本地全部（采集文字可能截断）；高/中/低是检索提示，不是抄袭定论，也无法识别所有语义改写。'})
 if args.json:print(json.dumps(outputs if len(outputs)>1 else outputs[0],ensure_ascii=False,indent=2))
 else:
  for o in outputs:
   print(f'=== 候选文案 {o["draft_index"]} ===')
   print(o['disclaimer'])
   for j,m in enumerate(o['matches'],1):
    src=m['source'];print(f'{j}. {m["risk"]} | score {m["score"]} | TF-IDF覆盖 {m["weighted_ngram_coverage"]} | 连续字 {m["longest_common_chars"]}')
    print(f'   {src["author"]} Excel行{src["row"]} 原帖 {src["url"]}')
    print('   重合片段：'+(m['common_phrase'] or '(无足够连续重合)'))
    print('   Excel文本：'+src['excel_text'][:220].replace('\n',' / '))
    if src['flags']:print('   数据提醒：'+'、'.join(src['flags'][:3]))

if __name__=='__main__':main()
