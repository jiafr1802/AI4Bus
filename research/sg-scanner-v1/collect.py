"""Small public-page evidence sample. No authentication or payment. Python 3.10+."""
import json,re,time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib import robotparser
from lxml import html

SG=timezone(timedelta(hours=8))
FN='https://findniche.com/tiktok/trending-products-sg'
ORD='https://www.lazada.sg/shop-audio-2/'
BASE=Path(__file__).resolve().parent
class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None
def read_public(url,limit=4500000):
    if not re.fullmatch(r'https://(?:www\.lazada\.sg/(?:robots\.txt|trending/[a-zA-Z0-9-]+/[0-9]+|shop-[a-zA-Z0-9-]+/)|findniche\.com/(?:robots\.txt|tiktok/trending-products-sg))',url):
        raise ValueError('Unexpected resource')
    with build_opener(BlockRedirect()).open(Request(url),timeout=18) as f:
        data=f.read(limit+1)
        if len(data)>limit: raise ValueError('Page too large')
        now=datetime.now(SG)
        d=f.headers.get('Date')
        try: httpdate=parsedate_to_datetime(d).astimezone(SG).isoformat(timespec='seconds')
        except Exception:httpdate=None
        return data.decode('utf-8','replace'),dict(http=f.status,observed_sgt=now.isoformat(timespec='seconds'),http_date_sgt=httpdate,age_seconds=f.headers.get('Age'),last_modified=f.headers.get('Last-Modified'),bytes=len(data))
def get_panel(out,seeds,gap=2,checks=True):
    out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    meta=out/'manifest.json'
    if meta.exists(): raise ValueError('Select a new run directory to avoid overwriting prior evidence.')
    robots={}; paused=set();log=[]
    todo=([dict(board='T01',name='TikTok SG 第三方榜',url=FN,role='vendor'),dict(board='O01',name='Lazada 普通音频类目',url=ORD,role='ordinary')] if checks else [])+seeds
    for task in todo:
        url=task['url']; host=urlsplit(url).netloc
        m=dict(**task,observed_sgt=datetime.now(SG).isoformat(timespec='seconds'),state='skipped')
        try:
            if host not in robots:
                rp=robotparser.RobotFileParser()
                try:
                    txt,_=read_public('https://'+host+'/robots.txt')
                    if '<html' in txt.lower():raise ValueError('Unexpected robots response')
                    rp.parse(txt.splitlines())
                    robots[host]=rp
                except Exception: robots[host]=None
                time.sleep(gap)
            if (host,task['role'] in ['sample','repurchase_control']) in paused: m['state']='host_route_paused'
            elif not robots[host] or not robots[host].can_fetch('*',url):m['state']='robots_unconfirmed'
            else:
                s,p=read_public(url)
                m.update(**p)
                q=html.fromstring(s)
                m['cards']=len(q.xpath('//*[@data-product]'))
                if any(x in s[:3500].lower() for x in ['captcha','x5secdata','punish','please verify you are a human','access denied']):
                    m['state']='access_gate';paused.add((host,task['role'] in ['sample','repurchase_control']))
                else:
                    m['state']='ok'
                    if not re.fullmatch('[A-Z][0-9]{2}',m['board']):raise ValueError('Invalid board identifier')
                    (out/(m['board']+'.html')).write_text(s,encoding='utf8')
        except HTTPError as e:
            m.update(http=e.code,state='http_'+str(e.code))
            if e.code in [401,403,429,451]:paused.add((host,task['role'] in ['sample','repurchase_control']))
        except Exception as e:
            m.update(state=type(e).__name__)
        log.append(m);meta.write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
        print(m['board'],m['state'],m.get('http_date_sgt'),m.get('cards'),m.get('bytes'),flush=True)
        if m['state'] not in ('host_route_paused','robots_unconfirmed'): time.sleep(gap)
    return log
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--run-dir',required=True)
    parser.add_argument('--boards',default=str(BASE/'boards.json'))
    parser.add_argument('--gap',type=float,default=2)
    args=parser.parse_args()
    get_panel(Path(args.run_dir),json.loads(Path(args.boards).read_text(encoding='utf8')),max(2,args.gap))

