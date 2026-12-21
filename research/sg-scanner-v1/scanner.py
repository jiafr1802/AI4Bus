"""AI4Bus SG Market Scanner V1. Offline replay by default. No scheduling or paid route."""
from __future__ import annotations
import argparse,os,json,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from audit import audit,load,save
BASE=Path(__file__).resolve().parent

def output_dir(where,mode):
    name=f'{mode}-sg-'+datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d-%H%M%S-%f')
    folder=Path(where or name)
    if folder.exists():raise SystemExit('Use a new directory. Existing output is never overwritten.')
    folder.mkdir(parents=True)
    return folder
def print_counts(d):
    s=d['summary']
    print('All panels:',s['primary_boards'],'items:',s['item_ids'],'labels:',s['labels'],'tiers:',s['tiers'])
    print('Header balance:',s['balanced_boards'],'/',s['primary_boards'],'| segment conflicts:',s['cross_conflicts'],'/',s['pairs'])
    print('Confirmed integer labels at least 100 / 300:',s['display_100plus'],s['display_300plus'])
    print('These are page labels, not settled orders. See the readme for interpretation.')
def replay(snapshot,out):
    a=load(snapshot/'observations.json')
    b=load(snapshot/'second.json') if (snapshot/'second.json').is_file()else None
    d=audit(a,b)
    if (snapshot/'summary.json').exists()and d['summary']!=load(snapshot/'summary.json'):
        raise SystemExit('Audit mismatch. Check the snapshot, settings and source schema.')
    save(out/'report.json',d)
    save(out/'summary.json',d['summary'])
    print_counts(d)
    return d
def fresh(out,repeat):
    from collect import get_panel
    from all_boards import list_all
    from parse_sg import offline_parse
    from describe import populate
    from retest import repeat as check
    seeds=load(BASE/'boards.json')
    if len(seeds)>32 or len({s['board']for s in seeds})!=len(seeds):
        raise ValueError('Review the SG sample size and board IDs.')
    with tempfile.TemporaryDirectory(prefix='sg-panel-',dir=out) as tmp:
        home=Path(tmp)
        p=home/'probe'
        get_panel(p,seeds,2,True)
        folders=[p]
        try: targets=list_all(p)
        except (ValueError,KeyError,StopIteration,IndexError)as e:
            save(out/'no_all.json',{'status':type(e).__name__,'error':'Source changed. Manual review needed.'})
            targets=[]
        if targets:
            get_panel(home/'all',targets,2,False)
            folders.append(home/'all')
        a=offline_parse(folders,seeds)
        try:hints=populate(folders)
        except Exception:hints={}
        for r in a['rows']:r['hint']=hints.get((r['board'],r['item_id']),'')
        save(out/'observations.json',a)
        b=None
        if repeat and a['boards']:
            check(a,home/'repeat')
            if (home/'repeat'/'manifest.json').exists():
                b=offline_parse([home/'repeat'],seeds)
                save(out/'second.json',b)
    if not any(v['panel']=='primary'for v in a['boards']):
        raise SystemExit('No valid All page. Inspect observations.json attempts. Missing sales are unknown.')
    d=audit(a,b)
    save(out/'report.json',d);save(out/'summary.json',d['summary']);print_counts(d)
    short=len(seeds)-1-d['summary']['primary_boards']
    if short: print('WARNING: missing unsegmented product groups:',short,'see attempts and panels.')
    return d
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',nargs='?',choices=('replay','live','keys'),default='replay')
    ap.add_argument('--country',choices=['SG'],default='SG')
    ap.add_argument('--snapshot',type=Path,default=BASE/'sample')
    ap.add_argument('--out')
    ap.add_argument('--retest',action='store_true',help='Repeat at most 12 diagnostic public board URLs once.')
    args=ap.parse_args()
    if args.mode=='keys':
        for n in ('ECOMBLADE_API_KEY','OMKAR_API_KEY'):
            print(n,'present' if os.getenv(n,'').strip() else 'absent')
        return
    if args.mode=='replay'and args.retest:ap.error('retest is for a live sample only')
    dest=output_dir(args.out,args.mode)
    if args.mode=='replay':replay(args.snapshot,dest)
    else:fresh(dest,args.retest)
    print('Saved to',dest.resolve())
if __name__=='__main__':main()
