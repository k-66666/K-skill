#!/usr/bin/env python3
"""Import mixed-blogger posts from CSV/Excel/JSONL/TXT into canonical JSONL.

Never infer author identity solely from stylistic similarity.
Python >=3.10. openpyxl is required only for Excel input.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
from datetime import datetime, timezone
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[1]
POST_RE = re.compile(r'https?://(?:www\.)?(?:x\.com|twitter\.com)/([A-Za-z0-9_]+)/status/(\d+)', re.I)
DATE_NOW = lambda: datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
KNOWN_AUTHORS = {
    'yxzrainy': '兴雨 @YxzRainy', '兴雨': '兴雨 @YxzRainy',
    'jangxiin': 'JangXiin @JangXiin', 'xiin': 'JangXiin @JangXiin',
    'yuziyyaa': 'Yuziyyaa @Yuziyyaa', 'youzi': 'Yuziyyaa @Yuziyyaa',
    'j4kcdq': 'Dzy @j4kcdq', 'dzy': 'Dzy @j4kcdq',
    '果汁仙人': '果汁仙人',
}
BODY_KEYS = ('正文', '内容', '帖子正文', '原帖正文', '帖子全文', '完整原文', '完整文案', '原文', '帖子内容', '全文', '推文', '推文内容', 'tweet', 'post_text', 'text', 'content', 'body')
AUTHOR_KEYS = ('博主', '作者', '作者名', '作者显示名', '用户名', '@用户名', '@handle', '账号', '账号名称', 'author', 'username', 'handle', 'user')
URL_KEYS = ('原帖链接', '帖子链接', '链接', 'url', 'post_url', 'link', 'tweet_url', 'source_url')
DATE_KEYS = ('发布时间', '发帖时间', '时间', '日期', 'posted_at', 'published_at', 'date', 'created_at')
VIEWS_KEYS = ('浏览量', '浏览', '播放量', '曝光量', 'views', 'impressions')
LIKES_KEYS = ('点赞', '点赞数', '赞', 'likes', 'favorite_count')
COMMENTS_KEYS = ('评论', '评论数', '回复', '回复数', 'replies', 'comments')
REPOST_KEYS = ('转发', '转发数', '转', 'reposts', 'retweets')
COLLECTED_KEYS = ('来源', '备注', '备注来源', 'source_name')
FOLLOWERS_KEYS = ('粉丝数', '粉丝', 'followers', 'follower_count')
COLLECT_KEYS = ('收藏', '收藏数', 'bookmarks', 'collects')


def tostr(v: Any) -> str:
    if v is None: return ''
    if isinstance(v, datetime): return v.strftime('%Y-%m-%d %H:%M:%S')
    s = str(v).replace('\r\n', '\n').replace('\r', '\n').replace('\u2028', '\n').replace('\u2029', '\n').replace('\x85', '\n')
    return s.strip()


def norm_name(v: Any) -> str:
    return re.sub(r'[\s_\-：:()（）]+','',tostr(v)).casefold()


def get(row: dict[str, Any], aliases: tuple[str, ...]) -> str:
    by_name = {norm_name(k): tostr(v) for k, v in row.items()}
    for a in aliases:
        s = by_name.get(norm_name(a))
        if s: return s
    # Header variants such as "发帖时间（东京时间 UTC+9）" should still map to "发帖时间".
    for a in aliases:
        key = norm_name(a)
        for k, v in by_name.items():
            if v and k.startswith(key):
                return v
    return ''


def detect_tz(row: dict[str, Any]) -> str:
    for k in row:
        m = re.search(r'UTC\s*([+-]\d{1,2})(?::?(\d{2}))?', str(k), re.I)
        if m:
            return f'UTC{m.group(1)}' + (f':{m.group(2)}' if m.group(2) else '')
    return ''


def normalized_text(s: str) -> str:
    s = unicodedata.normalize('NFKC', s).casefold()
    s = re.sub(r'https?://\S+', '', s)
    return ''.join(c for c in s if c.isalnum() or '\u4e00'<=c<='\u9fff')


def url_id(url: str) -> str:
    m=POST_RE.search(url)
    return f'x:{m.group(2)}' if m else ''


def content_key(text: str) -> str:
    return hashlib.sha256(normalized_text(text).encode('utf-8')).hexdigest()


def author_of(row: dict[str,Any], sheet: str, url: str) -> tuple[str,str]:
    supplied = get(row,AUTHOR_KEYS)
    # Explicit column is evidence of submitted attribution; it is NOT independently verified.
    if supplied:
        key=norm_name(supplied).lstrip('@')
        if key in KNOWN_AUTHORS: return KNOWN_AUTHORS[key], '用户提供的作者字段'
        match=POST_RE.search(url)
        if match:
            handle=match.group(1)
            if norm_name(handle) != key:
                return f'{supplied} @{handle}', '用户提供的作者显示名 + 原帖URL账号名'
            return supplied, '用户提供的作者字段（未独立核实）'
        return supplied, '用户提供的作者字段（未独立核实）'
    match=POST_RE.search(url)
    if match:
        handle=match.group(1); canonical=KNOWN_AUTHORS.get(handle.casefold())
        return (canonical or '@'+handle), '原帖URL中的账号名'
    if norm_name(sheet) in KNOWN_AUTHORS:
        return KNOWN_AUTHORS[norm_name(sheet)], '工作表名称（未经独立核实）'
    return '未确认作者', '未提供可核对的作者信息'


def classify(text: str)->list[str]:
    tags=[]; compact=text.replace(' ','')
    if re.search(r'(?:不懂就问|问个问题|为什么|到底).{0,50}[?？]|[?？]{1,}',text,re.S): tags.append('讨论/提问')
    if re.search(r'卧槽|离谱|事大了|太猛|破防|震惊|服了|!!!|！！！',text): tags.append('强情绪/快评')
    if re.search(r'之前.{0,45}现在|以前.{0,45}现在|结果|对比|vs\.?|反过来|却|但是',compact,re.I|re.S): tags.append('反差/对照')
    if re.search(r'我(?:最近|今天|刚|发现|用|试|碰到|遇到|同学)|自己(?:用|试|测)',text): tags.append('第一人称/经历叙述')
    if re.search(r'教程|如何|操作步骤|部署|开源|github|写代码|编程|API|mcp',text,re.I): tags.append('开发/教程')
    if re.search(r'发布|上线|官宣|更新|新增|推出|灰测|突发|launch|release|roll(?:ing|ed)? out|announc|available now|ships?',text,re.I): tags.append('消息/产品动态')
    if re.search(r'\b(leak|leaked|rumor|rumour|reportedly|spotted|sources? say|my sources|unconfirmed)\b',text,re.I): tags.append('爆料/未证实')
    if re.search(r'\b(benchmark|bench|score|scores|leaderboard|eval|percent|%)\b',text,re.I): tags.append('数据/评测')
    return tags or ['日常观察/待人工细分']


def flags_for(text: str, url: str) -> list[str]:
    flags=[]
    if 56<=len(text)<=61: flags.append('长度56-61：疑似采集截断，需核对完整原帖')
    if re.search(r'(?:\.\.\.|…|更多|查看全文)$', text.strip()): flags.append('尾部可能截断')
    if re.search(r'\b\d+[kKmM]?\s+\d+[kKmM]?\s+\d+[kKmM]?\s*$',text): flags.append('末尾可能混入互动数字')
    if not url: flags.append('缺少原帖链接')
    if not text: flags.append('正文为空')
    return flags


def as_number(s: str) -> int|None:
    raw=tostr(s).replace(',','').replace('，','').lower()
    if not raw:return None
    m=re.fullmatch(r'([\d.]+)\s*(万|亿|k|m)?', raw)
    if not m:return None
    mul={'万':10000,'亿':100000000,'k':1000,'m':1000000,None:1}[m.group(2)]
    return int(float(m.group(1))*mul)


def make_post(row:dict[str,Any], filename:str, sheet:str, rownum:int) -> dict[str,Any]|None:
    body = get(row,BODY_KEYS)
    if not body:
        # For TXT / MD, the loader populates text explicitly. For tables lacking standard
        # headers choose nothing rather than misinterpreting arbitrary cells as post bodies.
        return None
    link=get(row,URL_KEYS)
    if not link:
        # Distinguish full-post permalink from incidental citation within a post.
        m=POST_RE.search(body)
        if m and len(POST_RE.findall(body))==1 and len(body)<190:
            # A cited link is not reliable authorship; keep as unknown rather than guessing.
            pass
    author,evidence=author_of(row,sheet,link)
    now=DATE_NOW()
    post={
        'source_row':f'{filename}:{sheet}:{rownum}',
        'author':author,'author_evidence':evidence,
        'posted_at':get(row,DATE_KEYS),'text':body,'primary_text':body,
        'url':link,'views':get(row,VIEWS_KEYS),'likes':get(row,LIKES_KEYS),
        'replies':get(row,COMMENTS_KEYS),'reposts':get(row,REPOST_KEYS),
        'views_num':as_number(get(row,VIEWS_KEYS)), 'likes_num':as_number(get(row,LIKES_KEYS)),
        'types':classify(body),'topics':[], 'mechanisms':[],
        'flags':flags_for(body,link),
        'source_file':filename,'sheet_name':sheet,
        'ingested_at':now,'annotation_method':'启发式自动标签（待人工复核）',
        'original_author_verified':False,
    }
    handle_match=POST_RE.search(link)
    if handle_match: post['handle']='@'+handle_match.group(1)
    for field,keys,numeric in (
        ('display_name',('作者显示名','display_name','name'),False),
        ('followers',FOLLOWERS_KEYS,True),
        ('collects',COLLECT_KEYS,True),
    ):
        value=get(row,keys)
        if value:
            post[field]=value
            if numeric: post[field+'_num']=as_number(value)
    tz=detect_tz(row)
    if tz: post['posted_at_tz']=tz
    post['post_id'] = url_id(link) or 'text:'+content_key(body)[:24]
    if author=='未确认作者': post['flags'].append('作者待确认：不得根据文风冒认')
    return post


def read_tabular(path:pathlib.Path):
    suffix=path.suffix.lower()
    if suffix == '.csv':
        with path.open('r',encoding='utf-8-sig',newline='') as f:
            yield from ((row,'CSV',idx) for idx,row in enumerate(csv.DictReader(f),2))
    elif suffix == '.xlsx':
        try:
            from openpyxl import load_workbook
            wb=load_workbook(path,read_only=True,data_only=True)
            for ws in wb.worksheets:
                values=ws.iter_rows(values_only=True)
                try: header=next(values)
                except StopIteration: continue
                names=[tostr(h) if h is not None else f'_column{i}' for i,h in enumerate(header)]
                for idx,vals in enumerate(values,2):
                    if all(v is None for v in vals): continue
                    yield (dict(zip(names,vals)),ws.title,idx)
            wb.close()
        except ImportError:
            import zipfile, xml.etree.ElementTree as ET
            NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
            def col_idx(cell_ref: str) -> int:
                letters = ''.join(ch for ch in cell_ref if ch.isalpha()).upper()
                n = 0
                for ch in letters:
                    n = n * 26 + (ord(ch) - 64)
                return max(0, n - 1)
            with zipfile.ZipFile(path) as z:
                shared = []
                if 'xl/sharedStrings.xml' in z.namelist():
                    root = ET.fromstring(z.read('xl/sharedStrings.xml'))
                    for si in root.findall(f'{NS}si'):
                        shared.append(''.join(t.text or '' for t in si.iter(f'{NS}t')))
                wb_root = ET.fromstring(z.read('xl/workbook.xml'))
                sheet_titles = [s.attrib.get('name', f'Sheet{i+1}') for i, s in enumerate(wb_root.iter(f'{NS}sheet'))]
                sheet_files = sorted(n for n in z.namelist() if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'))
                for title, sfile in zip(sheet_titles, sheet_files):
                    sroot = ET.fromstring(z.read(sfile))
                    parsed_rows = []
                    for r_elem in sroot.iter(f'{NS}row'):
                        row_map = {}
                        for idx_c, c in enumerate(r_elem.findall(f'{NS}c')):
                            ci = col_idx(c.attrib.get('r', '')) if c.attrib.get('r') else idx_c
                            t = c.attrib.get('t')
                            v = c.find(f'{NS}v')
                            is_el = c.find(f'{NS}is')
                            if t == 's' and v is not None and v.text is not None:
                                val = shared[int(v.text)]
                            elif is_el is not None:
                                val = ''.join(x.text or '' for x in is_el.iter(f'{NS}t'))
                            elif v is not None and v.text is not None:
                                val = v.text
                            else:
                                val = ''
                            row_map[ci] = val
                        if row_map:
                            mx = max(row_map) + 1
                            parsed_rows.append([row_map.get(k, '') for k in range(mx)])
                    if not parsed_rows:
                        continue
                    header = parsed_rows[0]
                    names = [tostr(h) if tostr(h) else f'_column{i}' for i, h in enumerate(header)]
                    for idx, vals in enumerate(parsed_rows[1:], 2):
                        if all(not tostr(v) for v in vals):
                            continue
                        padded = vals + [''] * max(0, len(names) - len(vals))
                        yield (dict(zip(names, padded)), title, idx)
    elif suffix == '.jsonl':
        with path.open('r',encoding='utf-8-sig') as f:
            for idx,line in enumerate(f,1):
                if not line.strip(): continue
                obj=json.loads(line)
                if isinstance(obj,str): obj={'text':obj}
                if not isinstance(obj,dict): continue
                yield obj,'JSONL',idx
    elif suffix in ('.txt','.md'):
        txt=path.read_text('utf-8-sig')
        # Blank paragraphs are not guaranteed to be post boundaries; use explicit
        # "---" separators. If absent, treat the whole file as one item.
        blocks=re.split(r'(?m)^\s*---\s*$',txt)
        for idx,block in enumerate(blocks,1):
            if block.strip(): yield {'text':block.strip()},'TEXT',idx


def list_input_files(path:pathlib.Path):
    supported={'.csv','.xlsx','.jsonl','.txt','.md'}
    if path.is_file():return [path]
    if not path.exists():raise FileNotFoundError(str(path))
    return sorted(x for x in path.rglob('*') if x.is_file() and x.suffix.lower() in supported and x.name!='README.md')


def load_existing(db:pathlib.Path):
    rows=[]
    if db.exists():
        with db.open('r',encoding='utf-8') as f:
            for line in f:
                if line.strip(): rows.append(json.loads(line))
    return rows


def atomic_text(path:pathlib.Path, content:str):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(content,encoding='utf-8')
    tmp.replace(path)


def import_files(input_path:pathlib.Path,db:pathlib.Path,manifest_path:pathlib.Path,apply:bool=False, report_path:pathlib.Path|None=None,no_sync:bool=False):
    rows=load_existing(db)
    original_count=len(rows)
    seen_urls={url_id(r.get('url','')) for r in rows if url_id(r.get('url',''))}
    seen_texts={content_key(r.get('primary_text') or r.get('text') or '') for r in rows if (r.get('primary_text') or r.get('text'))}
    manifest=json.loads(manifest_path.read_text('utf-8')) if manifest_path.exists() else {'files':{}}
    stats=collections.Counter();by_author=collections.Counter();by_style=collections.Counter()
    source_records=[]
    for f in list_input_files(input_path):
        try: relative=str(f.resolve().relative_to(REPO.resolve())).replace('\\','/')
        except ValueError: relative=f.name
        signature=hashlib.sha256(f.read_bytes()).hexdigest()
        if manifest['files'].get(relative)==signature:
            stats['files_unchanged']+=1
            continue
        stats['files_processed']+=1
        file_total=0
        for row,sheet,n in read_tabular(f):
            file_total+=1
            record=make_post(row,relative,sheet,n)
            if record is None:
                stats['skipped_missing_text']+=1
                continue
            identity=url_id(record['url'])
            fingerprint=content_key(record['primary_text'])
            if (identity and identity in seen_urls) or fingerprint in seen_texts:
                stats['duplicate']+=1
                continue
            if identity:seen_urls.add(identity)
            seen_texts.add(fingerprint)
            rows.append(record)
            stats['new']+=1
            by_author[record['author']]+=1
            for tag in record['types']:by_style[tag]+=1
            if record['author']=='未确认作者':stats['unknown_author']+=1
            if record['flags']:stats['flagged']+=1
        manifest['files'][relative]=signature
        source_records.append({'file':relative,'rows_read':file_total})
    stats['before']=original_count
    stats['after']=len(rows)
    result={'stats':dict(stats),'authors':dict(by_author.most_common()),'types':dict(by_style.most_common()),'sources':source_records,'apply':apply,'timestamp':DATE_NOW()}
    if apply and stats['files_processed']:
        atomic_text(db,''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
        atomic_text(manifest_path,json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        if not no_sync and db.resolve()==(REPO/'data/posts.jsonl').resolve():
            sys.path.insert(0,str(REPO/'scripts'))
            from sync_indices import sync
            sync(db,REPO)
        if report_path:
            report=f'''# 混合素材增量导入报告\n\n- 生成时间（UTC）：{result['timestamp']}\n- 本次新增加入：**{stats['new']}** 条\n- 重复或已有：{stats['duplicate']} 条\n- 作者未确认：{stats['unknown_author']} 条\n- 内容需要人工复核：{stats['flagged']} 条\n- 素材总量：**{original_count} → {len(rows)}** 条\n\n## 新增作者（以原帖链接或提供字段识别）\n\n'''
            for k,v in by_author.most_common():report+=f'- {k}: {v}\n'
            report+='\n## 自动分类（每条可多标签）\n\n'
            for k,v in by_style.most_common():report+=f'- {k}: {v}\n'
            report+='\n## 本次处理文件\n\n'
            for s in source_records:report+=f'- `{s["file"]}`：读取 {s["rows_read"]} 行\n'
            report+='\n> 作者字段来源只来自已填写字段、原帖链接或明确的工作表名。风格相近不等于作者相同。此处是启发式分类，不是模型微调，也不是全网查重。\n'
            atomic_text(report_path,report)
    return result


def main():
    ap=argparse.ArgumentParser(description='每日混合博主素材导入：自动去重，保留原帖，作者与风格分开标记')
    ap.add_argument('--input',default=str(REPO/'data/incoming'))
    ap.add_argument('--db',default=str(REPO/'data/posts.jsonl'))
    ap.add_argument('--manifest',default=str(REPO/'data/import-manifest.json'))
    ap.add_argument('--report',default=str(REPO/'reports/latest.md'))
    ap.add_argument('--apply',action='store_true',help='默认只预览；确认后增加此参数写入')
    ap.add_argument('--no-sync',action='store_true',help='测试专用：不更新 Skill 索引')
    a=ap.parse_args()
    result=import_files(pathlib.Path(a.input),pathlib.Path(a.db),pathlib.Path(a.manifest),a.apply,pathlib.Path(a.report),a.no_sync)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
