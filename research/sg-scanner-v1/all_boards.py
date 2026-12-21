"""Follow the unsegmented All option specified by the source. No guessing IDs."""
from collect import *
def state(s):
    x=json.JSONDecoder().raw_decode(re.split(r'window\.__FIRST_SCREEN_DATA\s*=\s*',s,1)[1])[0]
    a=next(z for z in x['data'].values() if isinstance(z,dict) and 'topListData' in z)
    return a['tabDataRes']['data']['result'],a['topListData']['result']
def list_all(directory):
    directory=Path(directory)
    targets=[]
    for m in json.loads((directory/'manifest.json').read_text(encoding='utf8')):
        if m['role']!='sample' or m['state']!='ok':continue
        tabs,items=state((directory/(m['board']+'.html')).read_text(encoding='utf8'))
        tab=next(k for k in tabs if k.get('tabType')=='Top Sold')
        entry=next((k for k in tab['buChannelList'] if k.get('bu')=='ALL' and k.get('buDesc')=='All' and k.get('propertyType')=='ALL'),None)
        if not entry:continue
        url=m['url'].rsplit('/',1)[0]+'/'+str(entry['channelId'])
        if url==m['url']:continue
        targets.append(dict(board='A'+m['board'][1:],name=m['name'],topic=m['topic'],url=url,role='all_check'))
    return targets
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('first_run')
    ap.add_argument('output')
    ap.add_argument('--gap',type=float,default=2)
    a=ap.parse_args()
    urls=list_all(a.first_run)
    print('All targets',len(urls))
    if urls:get_panel(a.output,urls,max(2,a.gap),False)
