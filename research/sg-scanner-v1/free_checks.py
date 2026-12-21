"""Optional SG API probes, isolated from Lazada public-panel observations.
Default mode makes no network requests. Requires a new uncharged free account, no paid plan,
no credit card, automatic billing or credit top-up. No stored secrets or redirects.
"""
from __future__ import annotations
import os,json,re,argparse,sys,getpass,uuid,ssl,warnings
from datetime import datetime,timezone,timedelta
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.parse import urlencode,urlsplit
from urllib.error import HTTPError,URLError
from pathlib import Path
from collections import Counter
from audit import load,save
from scanner import output_dir

EC='https://api.ecomblade.com/api/v1/'
LA='https://lazada-scraper.omkar.cloud/'
SH='https://shopee-scraper.omkar.cloud/'
CATALOG='https://ecomblade.com/docs/catalog.json'
Q=['iphone tempered glass','baby wet wipes','sports water bottle']
ROUTES={
 'sh_search':(EC+'products/search','monthlySold','monthly_unspecified'),
 'lz_category':(LA+'products/category','sold_count','unknown_period'),
 'sh_hot':(SH+'products/trending','sold_count','unknown_period'),
 'sh_flash':(SH+'deals/flash-sale','sold_count','promotion_period_unspecified'),
 'sh_tree':(SH+'categories/list',None,None)
}
def omkar_plan():
    return [('lz_category',dict(country='sg',category=c,page=1))for c in ['laptops','audio-2']]+[
        ('sh_tree',dict(country='sg')),('sh_hot',dict(country='sg')),('sh_flash',dict(country='sg',page=1))]
def blade_plan():
    return [('sh_search',dict(platform='shopee',country='SG',query=query,page=1))for query in Q]
def check_rate(catalog):
    x=next((e for e in catalog.get('entries',[])if e.get('platform')=='shopee'and e.get('operation')=='products/search'),{})
    if x.get('free')is not True or x.get('credits')!=2 or x.get('maxItems')!=20 or not any(t.get('name')=='country' and 'SG' in t.get('type','').split(' | ')for t in x.get('fields',[])):
        raise ValueError('Free eligibility, country or endpoint cost not confirmed.')
    return x['credits']
def to_count(x):
    if type(x)is int and x>=0:return x
    if isinstance(x,str)and re.fullmatch(r'\d+',x):return int(x)
    return None
def balance(reply):
    """Explicit numeric credit buckets only. Unknown usage formats fail closed."""
    d=reply.get('data',reply)
    if isinstance(d,dict)and isinstance(d.get('balance'),dict):d=d['balance']
    if not isinstance(d,dict):return dict(free=None,paid=None,recognized=False)
    def bucket(keys):
        values=[to_count(d[k])for k in keys if k in d]
        return values[0]if len(values)==1 else None
    f=bucket(['freeCredits','free_credits','freeCreditsRemaining','free_credits_remaining','monthlyCreditsRemaining','monthly_credits_remaining','freeBalance','free_balance'])
    p=bucket(['paidCredits','paid_credits','purchasedCredits','purchased_credits','paidBalance','paid_balance','purchasedBalance','purchased_balance','paidCreditsRemaining','paid_credits_remaining'])
    return dict(free=f,paid=p,recognized=(f is not None and p is not None))
def guard(b,n):
    if not b.get('recognized') or b['paid']!=0 or b['free']<n:
        raise ValueError('No spend. Requires explicit free and zero paid balances.')
def normalize(route,d):
    if not isinstance(d,dict) or d.get('success',True)is False:raise ValueError('Bad response')
    if route not in ROUTES:raise ValueError('Unauthorized route')
    if route=='sh_search':
        body=d.get('data',{})
        if not isinstance(body,dict)or body.get('status',200)!=200:raise ValueError('Unknown payload')
        items=body.get('items')
        if str(body.get('country','SG')).upper()!='SG':raise ValueError('Not SG')
    else:
        if d.get('country')!='sg' or (route=='lz_category'and d.get('currency')!='SGD'):raise ValueError('Market or currency mismatch')
        items=d.get('results')
    if not isinstance(items,list) or not all(isinstance(i,dict)for i in items):raise ValueError('Missing, truncated or non-live result')
    if route=='sh_tree':
        leaf=[{'root':str(r['id']),'id':str(c['id']),'name':str(c.get('name',''))[:88]} for r in items for c in r.get('children',[])if str(c.get('parent_id'))==str(r.get('id'))]
        return {'source':route,'country':'SG','roots':len(items),'children':len(leaf),'level2':leaf,'merged_into_primary':False}
    base,field,window=ROUTES[route]
    output=[]
    for r in items:
        if route=='sh_search':
            if r.get('currency')!='SGD' or urlsplit(r.get('url','')).hostname not in ('shopee.sg','www.shopee.sg'):
                raise ValueError('Unverified Shopee country/currency')
        elif r.get('currency')and r['currency']!='SGD':raise ValueError('Foreign currency')
        id_=str(r.get('itemId',r.get('id','')))
        if not id_.isdigit():raise ValueError('Missing product ID')
        seller=r.get('shopId') or r.get('shop_id') or (r.get('seller') or {}).get('id')
        if seller is not None and not str(seller).isdigit():seller=None
        val=r.get(field)
        count=to_count(val)
        price=(r.get('pricing') or r).get('price')
        if type(price)not in (int,float)or price<0:price=None
        output.append(dict(item_id=id_,shop_id=str(seller)if seller is not None else None,
           price_sgd=price,sales_value=count,field_present=(field in r),field_nonnull=val is not None,
           is_zero=count==0,invalid_type=val is not None and count is None,confirmed_30d=None))
    return {'source':route,'country':'SG','period':window,'source_field':field,'merged_into_primary':False,
        'row_count':len(output),'unique_items':len({r['item_id']for r in output}),
        'valid_integer':sum(r['sales_value']is not None for r in output),'explicit_zero':sum(r['is_zero']for r in output),
        'missing_or_null':sum(not r['field_nonnull']for r in output),'unparsed':sum(r['invalid_type']for r in output),'products':output}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None
def request(url,token=None):
    base=url.split('?',1)[0]
    if base not in {v[0]for v in ROUTES.values()}|{CATALOG,EC+'usage'}:raise ValueError('Unapproved API destination')
    headers={'Accept':'application/json'}
    if base==CATALOG:
        if token is not None:raise ValueError('Public preflight expects no key')
    else:
        if not token:raise ValueError('No key')
        if base.startswith(EC):
            headers['Authorization']='Bearer '+token
            if base==EC+'products/search':headers['Idempotency-Key']=str(uuid.uuid4())
        else:headers['API-Key']=token
    try:
        with build_opener(NoRedirect()).open(Request(url,headers=headers),timeout=130)as resp:
            raw=resp.read(8000001)
            if len(raw)>8000000:raise ValueError('Received oversized payload')
            bill=resp.headers.get('X-API-Units')
            return json.loads(raw.decode('utf-8-sig')),bill
    except HTTPError as e:raise RuntimeError('API returned HTTP '+str(e.code)+'. No retry.') from None
    except (URLError,TimeoutError,ValueError,UnicodeError):raise RuntimeError('No usable response. Stopped without retry.') from None
def secret(name,interactive):
    key=os.environ.get(name,'').strip()
    if not key and interactive:
        if not sys.stdin.isatty():raise ValueError('Enter credentials only in a private interactive terminal.')
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            key=getpass.getpass(name+' (hidden): ').strip()
    if not key or not key.isascii()or not key.isprintable() or ' 'in key:raise ValueError('Missing or invalid '+name)
    return key
def probe(mode,confirmed,limit,interactive,out):
    if mode not in ('omkar','blade','usage'):raise ValueError('Unsupported mode')
    if mode!='usage'and not confirmed:raise ValueError('No requests. Free plan confirmation missing.')
    if limit<1 or limit>5:raise ValueError('Invalid request bound')
    if mode=='omkar':
        tasks=omkar_plan()[:limit];key=secret('OMKAR_API_KEY',interactive)
    else:
        key=secret('ECOMBLADE_API_KEY',interactive)
        info=balance(request(EC+'usage',key)[0])
        print('Recognized credit data only:',info)
        if mode=='usage':return
        tasks=blade_plan()[:limit]
        cost=check_rate(request(CATALOG)[0]);guard(info,cost*len(tasks))
    dst=output_dir(out,mode)
    for i,(route,params)in enumerate(tasks,1):
        if i>1 and mode=='blade':
            current=balance(request(EC+'usage',key)[0])
            guard(current,(len(tasks)-i+1)*cost)
            if current['free']!=info['free']-cost*(i-1):raise ValueError('Unexpected reservation; stopped.')
        payload,charged=request(ROUTES[route][0]+'?'+urlencode(params),key)
        cleaned=normalize(route,payload)
        cleaned.update(params=params,at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'))
        if mode=='blade':cleaned['charged_units']=to_count(charged)
        save(dst/(str(i)+'_'+route+'.json'),cleaned)
        print(route,cleaned.get('row_count',cleaned.get('children')),cleaned.get('valid_integer'))
        if mode=='blade'and to_count(charged)!=cost:raise ValueError('Unconfirmed charged units. Stopped.')
    if mode=='blade':
        after=balance(request(EC+'usage',key)[0])
        guard(after,0)
        if after['free']!=info['free']-cost*len(tasks):raise ValueError('Check the provider dashboard before any other calls.')
    print('Saved separate API observations:',dst.resolve())
def cli():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['plan','omkar','usage','blade','import'],default='plan',nargs='?')
    ap.add_argument('--confirm-free-account',action='store_true',help='Only if verified free-only, sufficient quota, no payments attached or billing enabled.')
    ap.add_argument('--prompt',action='store_true',help='Prompt for a key in a private local terminal only.')
    ap.add_argument('--limit',type=int,default=1)
    ap.add_argument('--out')
    ap.add_argument('--file',type=Path)
    ap.add_argument('--route',choices=list(ROUTES))
    args=ap.parse_args()
    if args.mode=='plan':
        print(json.dumps({'free_eligible_after_verification':blade_plan(),'free_plan_only':omkar_plan(),'requests_sent':0},indent=2))
    elif args.mode=='import':
        if not args.file or not args.route:ap.error('Provide --file and --route')
        result=normalize(args.route,load(args.file))
        dest=output_dir(args.out,args.mode)
        save(dest/(args.route+'.json'),result)
        print('Imported locally to',dest)
    else: probe(args.mode,args.confirm_free_account,args.limit,args.prompt,args.out)
if __name__=='__main__':
    try:cli()
    except (RuntimeError,ValueError,getpass.GetPassWarning)as e:raise SystemExit(str(e)) from None
    except Exception:raise SystemExit('Import or request stopped. Review local plan and response schema.')from None
