"""Audit numeric evidence from Singapore. Offline replay needs only Python 3.10+.
Usage: python audit.py panel.json --again second.json --out new_audit.json
"""
from collections import Counter,defaultdict
from pathlib import Path
from datetime import datetime
from statistics import median
from decimal import Decimal,ROUND_HALF_UP
from copy import deepcopy
import argparse,json

def load(f):return json.loads(Path(f).read_text(encoding='utf-8-sig'))
def save(f,d):Path(f).write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def count(a,k):return dict(Counter(r[k]for r in a))
def nsum(a,k):return sum(bool(r[k]) for r in a)
def money(v):
    return float(Decimal(str(round(v,5))).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)) if v is not None else None
def non_null(a,k):return [r[k]for r in a if r.get(k)is not None]

def observe_again(first,second):
    if not second:return [],set()
    out=[];bad=set()
    for b in second['boards']:
        k=b['board']
        old=next(t for t in first['boards'] if t['board']==k)
        if old['source']!=b['source']:raise ValueError('Changed URL on repeat')
        a={x['item_id']:x for x in first['rows']if x['board']==k}
        c={x['item_id']:x for x in second['rows']if x['board']==k}
        joint=set(a)&set(c)
        delta=(datetime.fromisoformat(b['observed_sgt'])-datetime.fromisoformat(old['observed_sgt'])).total_seconds()
        r=dict(board=k,name=b['name'],scope=b['scope'],url=b['source'],first=old['observed_sgt'],second=b['observed_sgt'],
          delay_seconds=int(delta),size=len(a),second_size=len(c),common=len(joint),lost=len(a)-len(joint),added=len(c)-len(joint),
          header_gap_initial=old['delta'],header_gap_repeat=b['delta'])
        for f in ['sale_label','rank','linked_sku','price_sgd','other_sold','ranking_score']:
            changed={i for i in joint if a[i][f]!=c[i][f]}
            r[f+'_changes']=len(changed)
            if f=='sale_label':bad.update(changed)
        out.append(r)
    return out,bad

def audit(first,second=None):
    first=deepcopy(first)
    panels={b['board']:b for b in first['boards']}
    catalog=[b for b in first['boards'] if b['panel']=='primary']
    rows=[r for r in first['rows'] if r['panel']=='primary']
    if not catalog or not rows: raise ValueError('No unsegmented 30-day sample available')
    by_id=defaultdict(list);segs=defaultdict(list)
    for r in first['rows']:
        if r['panel']=='primary':by_id[r['item_id']].append(r)
        if r['panel']=='segment':segs[r['item_id']].append(r)
    again,bad=observe_again(first,second)
    pairs=[]
    for r in rows:
        i=r['item_id'];b=panels[r['board']]
        r['board_gap']=b['delta']
        matches=segs[i];changes=0
        for s in matches:
            pairs.append(dict(item_id=i,name=r['name'],main=r['board'],segment=s['board'],scope=panels[s['board']]['scope'],
                all_sales=r['sale_label'],segment_sales=s['sale_label'],all_price=r['price_sgd'],segment_price=s['price_sgd'],
                sku_same=r['linked_sku']==s['linked_sku'],sales_same=s['sale_label']==r['sale_label'],price_same=s['price_sgd']==r['price_sgd'],
                all_sku=r['linked_sku'],segment_sku=s['linked_sku'],all_link=r['url'],segment_link=s['url']))
            changes+=int(r['sale_label']!=s['sale_label'])
        r['cross_check']='different' if changes else 'same' if matches else 'unpaired'
        r['sku_cross_change']=any(r['linked_sku']!=s['linked_sku'] for s in matches)
        r['price_cross_change']=any(r['price_sgd']!=s['price_sgd'] for s in matches)
        reasons=[]
        if len(by_id[i])!=1:reasons.append('主样本 ID 重复')
        if not b['balanced']:reasons.append('总数差 '+(str(b['delta']) if b['delta']is not None else '未知'))
        if not b['complete_order']:reasons.append('名次不连续')
        if changes:reasons.append('跨榜销量冲突')
        if i in bad:reasons.append('复读变化')
        if r['tier']=='review' and not reasons:reasons.append('字段待查')
        if reasons:r['tier']='review'
        r['reason']='、'.join(reasons) or ('k 缩写' if r['precision']=='rounded' else '')
        r['compare_30d']=r['integer_30d'] if r['tier']=='integer' else None
    for b in catalog:
        entries=[r for r in rows if r['board']==b['board']]
        b['tier_counts']=count(entries,'tier')
        b['cross_conflicts']=sum(r['cross_check']=='different'for r in entries)
        b['price_median']=money(b['price_median'])
        b['cat_id']=sorted(set(r['cat_id']for r in entries))
        b['rank10_int']=next((r['compare_30d']for r in entries if r['rank']==10),None)
        b['top3_int']=sum((r['compare_30d']or 0)>0 for r in entries if r['rank'] is not None and r['rank']<=3)
        b['ge_100_int']=sum((r['compare_30d']or 0)>=100 for r in entries)
        b['ge_300_int']=sum((r['compare_30d']or 0)>=300 for r in entries)
        b['n_other_missing']=sum(r['other_sold'] is None for r in entries)
        b['n_other_diff']=sum(r['other_vs_score']=='different' for r in entries)
    compare=[r for r in rows if r['tier']=='integer']
    clear=[r for r in rows if r['precision']=='integer']
    known=[r for r in clear if r['other_sold']is not None]
    within=[r for r in rows if r['card_ok']is not None]
    allsales=[r for r in first['rows']if r['panel']in ['primary','segment']]
    control=[r for r in first['rows']if r['panel']=='control']
    s=dict(platform='Lazada',country='SG',currency='SGD',api_charges_sgd=0,primary_boards=len(catalog),primary_n=len(rows),
      item_ids=len(by_id),product_links=nsum(rows,'link_ok'),prices=len(non_null(rows,'price_sgd')), 
      first_obs=min(r['observed_sgt'] for r in rows),last_obs=max(r['observed_sgt'] for r in rows),
      groups=len({r['topic']for r in rows}),leaf_ids=len({r['cat_id']for r in rows}),l1_ids=len({r['cat_l1']for r in rows}),
      labels=len(non_null(rows,'sale_label')),precision=count(rows,'precision'),tiers=count(rows,'tier'),
      n_score_match=nsum(rows,'score_matches'),integer_vs_other=count(clear,'other_vs_score'),other_vs_score=count(rows,'other_vs_score'),
      other_lower_than_integer=sum(r['other_sold']<r['integer_30d'] for r in known),other_greater_than_integer=sum(r['other_sold']>r['integer_30d']for r in known),
      integer_vs_other_rel_median=median([(r['other_sold']-r['integer_30d'])/r['integer_30d'] for r in known if r['integer_30d']>0]) if any(r['integer_30d'] for r in known)else None,
      html_cards=len(within),card_checks=nsum(within,'card_ok'),duplicate_labels=sum((r['label_repeats']or 0)>1 for r in within),
      n_complete_order=nsum(catalog,'complete_order'),balanced_boards=nsum(catalog,'balanced'),
      broken_n=sum(not r['board_balanced']for r in rows),broken_rounded=sum(not r['board_balanced'] and r['precision']=='rounded'for r in rows),
      segments=sum(b['panel']=='segment' for b in first['boards']),segment_rows=len(allsales)-len(rows),controls=len(control),
      control_30d=len(non_null(control,'integer_30d')),control_repurchases=len(non_null(control,'repurchases')),
      distinct_across_sales=len({r['item_id'] for r in allsales}),pairs=len(pairs),cross_same=nsum(pairs,'sales_same'),
      cross_conflicts=sum(not r['sales_same'] for r in pairs),cross_same_sku_total=nsum(pairs,'sku_same'),
      cross_same_sku_conflicts=sum(not r['sales_same'] and r['sku_same']for r in pairs),cross_price_diff=sum(not r['price_same']for r in pairs),
      short_retests=len(again),repeat_n=sum(q['common']for q in again),repeat_sales_diffs=sum(q['sale_label_changes']for q in again),
      repeat_price_diffs=sum(q['price_sgd_changes']for q in again),repeat_rank_diffs=sum(q['rank_changes']for q in again),
      rounded_consistent=sum(r['score_matches']for r in rows if r['precision']=='rounded'),
      display_300plus=sum(r['compare_30d']>=300 for r in compare),display_100plus=sum(r['compare_30d']>=100 for r in compare),
      terms_found=sum(bool(r.get('hint')) for r in rows))
    pairs.sort(key=lambda t:(t['sales_same'],t['main'],t['item_id']))
    paired=[r for r in compare if r['other_sold'] is not None]
    # Only a diagnostic. Do not silently substitute an unqualified sold count.
    diagnostics={'observed_integer_bins':[],'thresholds':[],'both_present':len(paired)}
    for lo,hi in [(0,0),(1,20),(21,49),(50,99),(100,299),(300,999),(1000,None)]:
        sub=[r for r in clear if r['integer_30d']>=lo and (hi is None or r['integer_30d']<=hi)]
        diagnostics['observed_integer_bins'].append(dict(low=lo,high=hi,items=len(sub),missing_other=sum(r['other_sold'] is None for r in sub)))
    for n in [50,100,200,300]:
        yes={r['item_id'] for r in paired if r['compare_30d']>=n}
        proxy={r['item_id'] for r in paired if r['other_sold']>=n}
        diagnostics['thresholds'].append(dict(gte=n,labeled_30d=len(yes),other=len(proxy),added_ids=sorted(proxy-yes),lost_ids=sorted(yes-proxy)))
    return dict(summary=s,panels=first['boards'],products=rows,pairs=pairs,repeat=again,diagnostics=diagnostics)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('observations')
    ap.add_argument('--again')
    ap.add_argument('--out',type=Path,default=Path('report.json'))
    args=ap.parse_args()
    if args.out.exists():raise SystemExit('Choose a new destination')
    d=audit(load(args.observations),load(args.again) if args.again else None)
    save(args.out,d)
    print(json.dumps(d['summary'],ensure_ascii=False,indent=2))
