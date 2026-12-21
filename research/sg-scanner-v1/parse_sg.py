"""Normalize factual SG top-list observations. Excludes names, images and tracking data.
A source label, its underlying rank metric and an unqualified sold count are distinct.
"""
from __future__ import annotations
import argparse,hashlib,html as std_html,json,re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
from lxml import html
from all_boards import state
from collect import BASE,SG

def clean(t):
    return ' '.join(std_html.unescape(str(t or '')).split())

def node_texts(n,token):
    return [clean(t.text_content())for t in n.xpath('.//*[contains(concat(" ",normalize-space(@class)," ")," '+token+' ")]')]

def one(n,token):
    a=node_texts(n,token)
    return a[0] if len(a)==1 else ''

def read_json(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write_json(path,obj):Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def price(v):
    try:
        if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?',str(v)):return None
        return float(Decimal(str(v).replace(',','')))
    except (ValueError,InvalidOperation):return None
def integer(v):
    if v is None or isinstance(v,bool):return None
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.0+)?',str(v)): return None
    return int(Decimal(str(v).replace(',','')))
def parse_units(text):
    """Only parse an explicit 30-day visible label. Keep abbreviated sales out of exact counts."""
    m=re.fullmatch(r'((?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?)([km]?)(\+?) sold in 30 days',clean(text),re.I)
    if not m: return (None,'missing',None,None)
    number,scale,plus=m.groups()
    if not scale and '.' in number: return (None,'missing',None,None)
    multiplier={'':1,'k':1000,'m':1000000}[scale.lower()]
    level=Decimal(number.replace(',',''))*multiplier
    if level!=level.to_integral_value():return (None,'missing',None,None)
    delta=Decimal(multiplier)/10**(len(number.split('.')[1]) if '.'in number else 0)/2
    kind='lower' if plus else 'rounded' if scale else 'integer'
    return (''.join(m.groups()),kind,int(level),float(delta) if kind=='rounded' else None)
def compatible(kind,n,half,value):
    if n is None or value is None:return False
    if kind=='integer':return n==value
    if kind=='rounded':return abs(n-value)<=half
    if kind=='lower':return value>=n
    return False
def channel(tabs,cid):
    for t in tabs:
        for a in t.get('buChannelList',[]):
            for b in [a]+[c for g in a.get('channelList',[]) for c in g.get('channelList',[])]:
                if str(b.get('channelId'))==cid:return t,b
    return {},{}

def parse_page(m,s,label):
    q=html.fromstring(s)
    tabs,items=state(s)
    cid=m['url'].rsplit('/',1)[-1]
    tab,scope=channel(tabs,cid)
    desc=scope.get('propertyValue') or scope.get('buDesc') or 'unknown'
    tab_title=one(q,'title-active')
    metric=one(q,'buyer_desc')
    header=one(q,'buyer')
    tab_usp=scope.get('tabUsp') or {}
    header_count=integer(header[:-len(metric)].strip()) if metric and header.endswith(metric) else None
    metadata_count=integer(tab_usp.get('count'))
    is30=(tab.get('tabType')==tab_title=='Top Sold' and tab.get('channelType')=='most_popular'
          and '30 days' in tab.get('cyclesTxt','') and metric==tab_usp.get('txt')=='sold')
    role=('primary' if scope.get('bu')=='ALL' and desc=='All' and scope.get('propertyType')=='ALL' else 'segment') if is30 else 'control'
    if m['role']=='repurchase_control' and is30:role='quarantine'
    if m['role']!='repurchase_control' and not is30:role='quarantine'
    title=one(q,'title_text')
    cards=q.xpath('//*[@data-product]')
    clock=re.search(r'"serverTime"\s*:\s*"?([0-9]{13})"?',s)
    server=datetime.fromtimestamp(int(clock[1])/1000,SG).isoformat(timespec='seconds') if clock else None
    # Use class and source IDs to tie initial HTML cards to the matching public result.
    group=dict(board=m['board'],panel=role,topic=label['topic'],name=label['name'],title=title,
               channel=cid,scope=desc,metric=tab_title,window_days=30 if is30 else None,
               tab_count=metadata_count,header=header_count,server_time=server,
               observed_sgt=m['observed_sgt'],source=m['url'],html_cards=len(cards),
               row_count=len(items),label_consistent=(title==clean(scope.get('tabTitle'))),
               header_consistent=header_count is not None and header_count==metadata_count,
               normalized_html_sha256=hashlib.sha256(s.encode('utf8')).hexdigest())
    rows=[]
    for index,item in enumerate(items,1):
        item_id=str(item.get('itemId') or '')
        sku=str(item.get('skuId') or '')
        path=str(item.get('itemUrl') or '').split('?',1)[0]
        expected=f'//www.lazada.sg/products/pdp-i{item_id}-s{sku}.html'
        url_ok=bool(item_id.isdecimal() and sku.isdecimal() and path in [expected,'https:'+expected])
        cur=clean(item.get('itemUspV2'))
        timed=is30 and item.get('channelType')=='most_popular' and str(item.get('channelId'))==cid
        shown,kind,val,round_half=parse_units(cur) if timed else (None,'excluded',None,None)
        score=integer(item.get('rankingScore'))
        other=integer(item.get('itemSoldCnt'))
        shown_ok=shown is not None and shown==clean(item.get('itemSoldCntShow'))
        consistent=compatible(kind,val,round_half,score) and shown_ok
        unit_price=price(item.get('itemDiscountPrice')) if item.get('currency')=='sg' else None
        card_ok=None; hits=None
        if index<=len(cards):
            c=cards[index-1]
            hits=node_texts(c,'usp').count(cur)
            card_ok=bool(hits and unit_price is not None and price(one(c,'price'))==unit_price
                         and clean(one(c,'tile-title-container'))==clean(item.get('itemTitle')))
        sale_integer=val if kind=='integer' else None
        repurchase_value=integer(cur.split(' ')[0]) if re.fullmatch(r'[\d,]+ repurchases?',cur) and tab_title=='Top Repurchased' else None
        row=dict(board=m['board'],panel=role,topic=label['topic'],name=label['name'],
          position=index,rank=integer(item.get('ranking')),item_id=item_id,linked_sku=sku,
          cat_id=str(item.get('catId') or ''),cat_l1=str(item.get('catIdLv1') or ''),
          price_sgd=unit_price,sale_label=shown,precision=kind,integer_30d=sale_integer,
          approx_30d=val if kind=='rounded' else None,lower_bound_30d=val if kind=='lower' else None,
          ranking_score=score,other_sold=other,other_vs_score=('missing' if other is None else 'same' if other==score else 'different'),
          repurchases=repurchase_value,evidence='html+page' if index<=len(cards) else 'page',
          card_ok=card_ok,label_repeats=hits,score_matches=consistent,link_ok=url_ok,
          item_link='https:'+expected if url_ok else None,stock_flag=str(item.get('stockStatus','')),
          observed_sgt=m['observed_sgt'],url=m['url'])
        rows.append(row)
    scores=[r['ranking_score']for r in rows]
    ranks=[r['rank']for r in rows if r['rank'] is not None]
    group['score_sum']=sum(scores) if scores and None not in scores else None
    group['delta']=header_count-group['score_sum'] if None not in [header_count,group['score_sum']] else None
    group['rank_gaps']=sorted(set(range(1,max(ranks+[0])+1))-set(ranks))
    group['complete_order']=ranks==list(range(1,len(rows)+1))
    group['balanced']=group['delta']==0 and group['header_consistent']
    group['distinct']=len(set(t['item_id'] for t in rows if t['item_id']))
    group['integers']=sum(t['precision']=='integer'for t in rows)
    group['roundeds']=sum(t['precision']=='rounded'for t in rows)
    group['evidence_ok']=sum(t['score_matches']for t in rows)
    group['card_ok']=sum(t['card_ok'] is True for t in rows)
    group['first']=rows[0]['sale_label'] if rows else None
    group['tenth']=next((x['sale_label']for x in rows if x['rank']==10),None)
    group['tail']=rows[-1]['sale_label'] if rows else None
    group['min_price']=min((r['price_sgd'] for r in rows if r['price_sgd'] is not None),default=None)
    group['price_median']=median([r['price_sgd'] for r in rows if r['price_sgd'] is not None]) if any(r['price_sgd'] is not None for r in rows) else None
    for r in rows:
        r['board_balanced']=group['balanced']
        r['tier']=('exclude' if role!='primary' else 'review' if (not group['balanced'] or not group['complete_order']
             or not group['label_consistent'] or not r['link_ok'] or not r['score_matches'] or r['card_ok'] is False
             or r['price_sgd'] is None or not r['cat_id'] or group['distinct']!=len(rows)) else
             'integer' if r['precision']=='integer' else 'rounded' if r['precision']=='rounded' else 'review')
    return group,rows
def offline_parse(folders,boards):
    labels={i['board'][1:]:i for i in boards}
    result=dict(boards=[],rows=[],attempts=[])
    for base in map(Path,folders):
        meta=read_json(base/'manifest.json')
        for m in meta:
            record={k:v for k,v in m.items() if k not in ('topic','name')}
            result['attempts'].append(record)
            if m['state']!='ok':continue
            s=(base/(m['board']+'.html')).read_text(encoding='utf8')
            if m['role']=='ordinary':
                record['static_item_ids']=len(set(re.findall(r'"itemId"\s*:\s*"?(\d+)',s)))
                record['explicit_labels']=len(re.findall('sold in 30 days',s))
                continue
            if m['role']=='vendor':continue
            try:
                label=labels[m['board'][1:]]
                if label['url'].rsplit('/',1)[0]!=m['url'].rsplit('/',1)[0]:raise ValueError('board name mismatch')
                board,rows=parse_page(m,s,label)
                if not rows:raise ValueError('empty result')
                result['boards'].append(board)
                result['rows'].extend(rows)
            except (ValueError,IndexError,TypeError,StopIteration,KeyError,AttributeError) as e:
                record['parse_error']=type(e).__name__
    result['boards'].sort(key=lambda t:(t['panel'],int(t['board'][1:])))
    result['rows'].sort(key=lambda t:(t['panel'],int(t['board'][1:]),t['position']))
    seen=Counter(r['item_id'] for r in result['rows'] if r['panel']=='primary')
    for r in result['rows']:
        if r['panel']=='primary' and seen[r['item_id']]>1:r['tier']='review'
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('runs',nargs='+')
    ap.add_argument('--boards',type=Path,default=BASE/'boards.json')
    ap.add_argument('--out',type=Path,default=Path('observations.json'))
    a=ap.parse_args()
    if a.out.exists():raise SystemExit('Choose a new --out file.')
    data=offline_parse(a.runs,read_json(a.boards))
    write_json(a.out,data)
    print('Parsed panels:',dict(Counter(b['panel'] for b in data['boards'])))
    print('Tiers:',dict(Counter(r['tier']for r in data['rows'])))
    print('Failed:',[(m['board'],m.get('parse_error',m['state'])) for m in data['attempts'] if m['state']!='ok' or 'parse_error'in m])
