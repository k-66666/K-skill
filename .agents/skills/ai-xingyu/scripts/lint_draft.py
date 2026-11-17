#!/usr/bin/env python3
"""Style/clarity heuristic lint; never predicts virality or certifies originality."""
from __future__ import annotations
import pathlib,re,json,argparse
STYLE=pathlib.Path(__file__).resolve().parent.parent.name
p=argparse.ArgumentParser(description='原创中文AI/科技短帖编辑检查（仅规则辅助）')
g=p.add_mutually_exclusive_group(required=True);g.add_argument('--text');g.add_argument('--file')
p.add_argument('--json',action='store_true');a=p.parse_args()
s=a.text if a.text is not None else pathlib.Path(a.file).read_text('utf-8')
clean=s.strip();chars=len(re.sub(r'\s+','',clean));lines=[x.strip() for x in re.split(r'\n+',clean) if x.strip()];warnings=[];tips=[]

def warn(code,msg):warnings.append({'code':code,'message':msg})
if chars<18:warn('too-short','有效字数不足18，可能没讲清楚一个完整观点')
if chars>200:warn('too-long','超过200非空字符；短帖可考虑只保留一个重点')
if len(lines)>8:warn('too-many-lines','短句超过8行，可能堆叠过多信息')
if re.search(r'(?i)@(?:grok|[a-z0-9_]{2,20})\b',clean):warn('at-mention','正文出现@提及，按该用户约定把来源放正文外')
if re.search(r'这(?:不|哪)是.{0,35}[，,].{0,12}(?:而是|就是)|真正的.{0,22}从来不是.{0,20}而是',clean):warn('ai-template','疑似公式化反转句；可改成个人的具体观察')
if re.search(r'(?:在这个快速发展的时代|让我们拭目以待|科技发展的浪潮|引发了广泛关注|值得我们深思|归根结底|本质上|意味着一个新时代)',clean):warn('cliche','模板化结尾/AI播报腔，建议删掉')
if re.search(r'大家怎么看[？?]?\s*$',clean):warn('generic-question','没有代价和条件的万能提问结尾，建议删除')
if re.search(r'(?:刚刚|今天|昨天|最新|刚发|官宣|正式发布|价格为|跑分领先|同比|增长了\d+)',clean):warn('fact-check','可能涉及时间/新闻/数据的事实断言，发布前需附原始链接核验')
if re.search(r'(?:我实测|我亲测|我朋友|我同学|我刚订阅|我刚买|刚刷到)',clean):warn('true-experience','核对第一人称经历是否真的由用户提供；不得由模型编造')
if re.search(r'(?:这玩意|这个模型|太强了|太离谱了|厉害了)[！!？?]*\s*$',clean) and chars<45:warn('vague-conclusion','评价模糊，可补一个具体的“强/离谱在哪里”')
if STYLE=='ai-xingyu':
 if not re.search(r'(?:比|却|反而|结果|但是|vs|VS|以前|现在|而|竟然|同样|一个|另一个|到底|为什么|难道|？|\?)',clean):tips.append('兴雨机制未明显出现：尽量给一个具体矛盾/反差，而不只是情绪')
 if clean.count('卧槽')>1:warn('repeated-hook','开头情绪词重复')
elif STYLE=='ai-jangxiin':
 if re.search(r'[！？!?]{2,}',clean):warn('too-emphatic','JangXiin 通常不连续堆叠问叹号')
 if clean.startswith('卧槽'):warn('wrong-opening','此风格一般不靠“卧槽”开头')
 if len(lines)>4:tips.append('JangXiin常用一到三段；检查是否拉得太长')
elif STYLE=='ai-yuziyyaa':
 if len(lines)<3 and chars>55:tips.append('此风格通常短行快切，但要在语义停顿处换行')
 if len(re.findall(r'[！？!?]{3,}',clean))>2:warn('too-loud','密集连续叹号可能使表达失去具体事实')
elif STYLE=='ai-dzy':
 if ('？' not in clean and '?' not in clean) and not re.search(r'(?:总结|清单|推荐|技巧|步骤)',clean):tips.append('Dzy 通常围绕一个具体可回答问题，或者有来源的清单')
 if re.search(r'[😭🤣🤡😱😂🚨]',clean):tips.append('Dzy 的 emoji 使用很少，核对是否串到其他写法')
if not re.search(r'[，。：；！？,.:;!?]',clean):tips.append('全文缺少语义停顿，检查是否过于像标题')
result={'skill':STYLE,'chars_no_whitespace':chars,'semantic_lines':len(lines),'warnings':warnings,'tips':tips,'notice':'这是编辑辅助检查，不判定新闻真假、创意是否独立或未来流量。相似度另用check_overlap.py。'}
if a.json:print(json.dumps(result,ensure_ascii=False,indent=2))
else:
 print('文案编辑检查:',STYLE,'字数',chars,'语义行',len(lines))
 if not warnings and not tips:print('未触发已知编辑规则（仍需人工审阅与事实核验）')
 for x in warnings:print('[检查] '+x['message'])
 for x in tips:print('[建议] '+x)
 print(result['notice'])
