"""No API calls. Collect numeric coverage statistics from provider documentation only."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import urlopen
from lxml import html
from parse_sg import write_json
def sg_doc(url):
    with urlopen(url,timeout=25) as h: s=h.read().decode('utf8')
    for p in html.fromstring(s).xpath('//pre'):
        try:d=json.loads(p.text_content().strip())
        except ValueError:continue
        if isinstance(d,dict) and d.get('country')=='sg' and isinstance(d.get('results'),list):return d
    raise ValueError('No SG documentation example')
if __name__=='__main__':
    calls={'lz_cat':'lazada-scraper/category-products','sh_hot':'shopee-scraper/trending-products','sh_deal':'shopee-scraper/flash-sale-deals','sh_tree':'shopee-scraper/categories'}
    info=dict(mode='vendor_documentation_only',checked=datetime.now(timezone.utc).isoformat(timespec='seconds'),sources={})
    for k,s in calls.items():
        url='https://www.omkar.cloud/tools/'+s
        try:
            data=sg_doc(url)
            rows=[v for v in data['results']if isinstance(v,dict)]
            stats={'n':len(rows),'price':sum((v.get('pricing')or v).get('price')is not None for v in rows),'sold_count':sum(v.get('sold_count') is not None for v in rows),'monthly_sold':sum(v.get('monthly_sold') is not None for v in rows),'sold_equal_zero':sum(v.get('sold_count')==0 for v in rows),'children':sum(len(v.get('children') or [])for v in rows),'currency':data.get('currency')}
            stats['declared_n']=data.get('count')
            print(k,stats,flush=True)
        except Exception as e:stats={'error':type(e).__name__}; print(k,stats,flush=True)
        info['sources'][k]=dict(url=url,**stats)
    with urlopen('https://ecomblade.com/docs/catalog.json',timeout=20) as h:rate=json.loads(h.read())
    info['ecomblade']={'version':rate['version'],'platforms':{x['platform']+'/'+x['operation']:{c:x[c] for c in ['free','credits','maxItems']}for x in rate['entries'] if x['operation']in ['products/search','products/category'] and x['platform'] in ['shopee','lazada','tiktok']}}
    write_json('documentation.json',info)
