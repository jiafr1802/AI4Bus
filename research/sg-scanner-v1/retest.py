"""Repeat a small set of diagnostics, never appending them to the original sample."""
from parse_sg import *
from collect import get_panel
def keys_to_check(results):
    boards=results['boards']
    main={r['item_id']:r for r in results['rows'] if r['panel']=='primary'}
    selected={b['board'] for b in boards if b['panel']=='primary' and not b['balanced']}
    for r in results['rows']:
        x=main.get(r['item_id'])
        if r['panel']=='segment' and x and x['sale_label']!=r['sale_label']:
            selected.add(r['board']);selected.add(x['board'])
    # reference cases: rounded label, SKU mismatch, ordinary integer
    selected.update(v['board'] for v in boards if v['panel']=='primary' and v['board'][1:] in ('13','08','28'))
    return sorted(selected)
def repeat(results,out):
    keys=keys_to_check(results)
    maps={b['board']:b for b in results['boards']}
    if len(keys)>12:raise ValueError('Large change in baseline. Review before repeating.')
    seeds=[dict(board=k,topic=maps[k]['topic'],name=maps[k]['name'],url=maps[k]['source'],role='recheck')for k in keys]
    print('Short retest including filtered pages:',len(seeds))
    if seeds: get_panel(out,seeds,2,False)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('baseline')
    ap.add_argument('target')
    a=ap.parse_args()
    repeat(read_json(a.baseline),a.target)
