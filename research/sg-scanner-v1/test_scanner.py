"""Offline verification. No real API calls or accounts. Uses the supplied snapshot."""
import json,os,unittest,tempfile,io,contextlib
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from audit import load,audit
import free_checks as f
import scanner
ROOT=Path(__file__).resolve().parent
try:
    from parse_sg import parse_units,compatible,channel,price,integer
    has_lxml=True
except ModuleNotFoundError:
    has_lxml=False

@unittest.skipUnless(has_lxml,'Install requirements.txt for HTML handling')
class TestLabels(unittest.TestCase):
    def test_integer(self):
        self.assertEqual(parse_units('9 sold in 30 days'),('9','integer',9,None))
        self.assertEqual(parse_units('1,259 sold in 30 days')[2],1259)
        self.assertEqual(parse_units('0 sold in 30 days')[2],0)
        self.assertIsNone(integer(None));self.assertEqual(integer(0),0)
        self.assertEqual(price('1,235.55'),1235.55)
    def test_precision(self):
        _,kind,n,half=parse_units('2.0k sold in 30 days')
        self.assertEqual((kind,n,half),('rounded',2000,50.0))
        self.assertTrue(compatible(kind,n,half,1967))
        self.assertFalse(compatible(kind,n,half,2238))
        self.assertEqual(parse_units('1k+ sold in 30 days')[1],'lower')
    def test_unknown(self):
        for text in ('9 sold','1.7K sold','4 repurchases','1 added to cart','9 sold in 7 days','9.2 sold in 30 days','2x sold in 30 days','Monthly Sales: 4',None):
            self.assertEqual(parse_units(text)[1],'missing')

class TestAccounts(unittest.TestCase):
    def test_plan_not_live(self):
        with patch.object(f,'request',side_effect=AssertionError('no network')):
            self.assertEqual(len(f.omkar_plan()),5);self.assertEqual(len(f.blade_plan()),3)
            with self.assertRaises(ValueError):f.probe('omkar',False,1,False,None)
            with self.assertRaises(ValueError):f.probe('blade',False,1,False,None)
    def test_unknown_paid_guard(self):
        for val in [{},{'credits':900},{'freeBalance':8},{'freeCredits':1,'paidCredits':0},{'freeCredits':100,'paidCredits':1},{'freeCredits':100,'paidCredits':-1},{'freeCredits':True,'paidCredits':0}]:
            with self.assertRaises(ValueError):f.guard(f.balance(val),2)
        f.guard(f.balance({'data':{'freeCredits':6,'paidCredits':0}}),6)
    def test_rate_change(self):
        spec={'platform':'shopee','operation':'products/search','free':True,'credits':2,'maxItems':20,'fields':[{'name':'country','type':'MY | SG'}]}
        self.assertEqual(f.check_rate({'entries':[spec]}),2)
        for fail in [{'free':False},{'credits':3},{'operation':'products/category'},{'fields':[]}]:
            with self.assertRaises(ValueError):f.check_rate({'entries':[dict(spec,**fail)]})
    def test_sg_only(self):
        a={'success':True,'data':{'items':[{'url':'https://shopee.sg/a','itemId':'9735412334567778888','currency':'SGD','price':2.5,'monthlySold':0}]}}
        row=f.normalize('sh_search',a)['products'][0]
        self.assertEqual(row['sales_value'],0)
        self.assertEqual(row['item_id'],'9735412334567778888')
        self.assertIsNone(row['confirmed_30d'])
        a['data']['items'][0]['currency']='IDR'
        with self.assertRaises(ValueError):f.normalize('sh_search',a)
        with self.assertRaises(ValueError):f.normalize('lz_category',{'country':'my','currency':'MYR','results':[]})
    def test_missing(self):
        d={'country':'sg','currency':'SGD','results':[{'id':1},{'id':2,'sold_count':None},{'id':3,'sold_count':0},{'id':4,'sold_count':102},{'id':5,'sold_count':'1.7k'}]}
        r=f.normalize('lz_category',d)
        self.assertEqual([r['valid_integer'],r['explicit_zero'],r['missing_or_null'],r['unparsed']],[2,1,2,1])
        self.assertFalse(r['merged_into_primary'])
        self.assertEqual(r['period'],'unknown_period')
        self.assertFalse(any(v['confirmed_30d']is not None for v in r['products']))
    def test_unexpected_source(self):
        with self.assertRaises(ValueError):f.request('https://example.org/')
        with self.assertRaises(ValueError):f.request(f.CATALOG,'not-a-credential')
        with self.assertRaises(ValueError):f.request(f.EC+'products/category')
    def test_not_enough_credit(self):
        with patch.object(f,'secret',return_value='mock'),patch.object(f,'request',side_effect=[({'data':{'paidCredits':9,'freeCredits':100}},None),({'entries':[{'platform':'shopee','operation':'products/search','free':True,'credits':2,'maxItems':20,'fields':[{'name':'country','type':'SG'}]}]},None)])as p:
            with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):f.probe('blade',True,3,False,None)
            self.assertEqual(p.call_count,2)
    def test_offline_product_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=[({'freeBalance':2,'paidBalance':0},None),
             ({'entries':[{'platform':'shopee','operation':'products/search','free':True,'credits':2,'maxItems':20,'fields':[{'name':'country','type':'SG'}]}]},None),
             ({'success':True,'data':{'items':[{'url':'https://shopee.sg/a','itemId':'321','currency':'SGD','price':7,'monthlySold':3}]}},'2'),({'freeBalance':0,'paidBalance':0},None)]
            with patch.object(f,'secret',return_value='mock'),patch.object(f,'request',side_effect=data)as p,contextlib.redirect_stdout(io.StringIO()):
                f.probe('blade',True,1,False,Path(tmp)/'report')
                self.assertEqual(p.call_count,4)
                out=load(Path(tmp)/'report/1_sh_search.json')
                self.assertEqual(out['valid_integer'],1)
                self.assertIsNone(out['products'][0]['confirmed_30d'])
                self.assertNotIn('mock',json.dumps(out))

class TestSG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin=load(ROOT/'sample/observations.json')
        cls.repeat=load(ROOT/'sample/second.json')
        cls.data=audit(cls.origin,cls.repeat)
        cls.s=cls.data['summary']
    def test_counts(self):
        self.assertEqual(self.s,load(ROOT/'sample/summary.json'))
        self.assertEqual(self.s['tiers'],{'integer':531,'rounded':20,'review':68})
        self.assertEqual(self.s['precision'],{'integer':587,'rounded':32})
        self.assertEqual(self.s['primary_n'],self.s['item_ids'])
        self.assertEqual((self.s['html_cards'],self.s['card_checks'],self.s['duplicate_labels']),(310,310,89))
    def test_controls(self):
        self.assertEqual((self.s['controls'],self.s['control_30d']),(17,0))
        self.assertEqual((self.s['balanced_boards'],self.s['broken_n']),(28,59))
        self.assertEqual({x['name']:x['delta']for x in self.data['panels'] if x['panel']=='primary'and not x['balanced']},{'卫生纸':2885,'电动剃须刀':18,'女款太阳镜':10})
    def test_strict(self):
        for r in self.data['products']:
            self.assertTrue(r['item_id'].isdecimal() and r['linked_sku'].isdecimal() and r['link_ok'])
            self.assertEqual(r['panel'],'primary')
            self.assertEqual(r['compare_30d']is not None, r['tier']=='integer')
            if r['tier']=='integer':
                self.assertTrue(r['board_balanced'])
                self.assertNotEqual(r['cross_check'],'different')
                self.assertEqual(r['integer_30d'],r['ranking_score'])
            if r['precision']=='rounded':
                self.assertIsNone(r['integer_30d'])
                self.assertIsNone(r['compare_30d'])
    def test_conflict(self):
        self.assertEqual(len(self.data['pairs']),186)
        self.assertEqual(sum(not p['sales_same']for p in self.data['pairs']),9)
        self.assertEqual(self.s['cross_same_sku_conflicts'],8)
        self.assertEqual(self.s['repeat_n'],179)
        self.assertEqual(self.s['repeat_sales_diffs'],0)
    def test_no_double_count(self):
        a=deepcopy(self.origin)
        r=next(x for x in a['rows']if x['tier']=='integer')
        a['rows'].append(deepcopy(r))
        result=audit(a)
        self.assertEqual([x['compare_30d']for x in result['products']if x['item_id']==r['item_id']],[None,None])
    def test_asymmetric_missingness(self):
        q=self.data['diagnostics']
        self.assertEqual(q['both_present'],385)
        self.assertEqual(q['observed_integer_bins'][1],dict(low=1,high=20,items=184,missing_other=163))
        self.assertEqual(sum(x['missing_other'] for x in q['observed_integer_bins'][2:]),0)
        t=q['thresholds'][-1]
        self.assertEqual([t['labeled_30d'],t['other'],len(t['added_ids']),len(t['lost_ids'])],[70,81,11,0])
        self.assertIn('13695112997',t['added_ids'])
    def test_replay_no_network(self):
        with tempfile.TemporaryDirectory()as tmp,patch('socket.socket.connect',side_effect=AssertionError('network disabled')),contextlib.redirect_stdout(io.StringIO()):
            d=scanner.replay(ROOT/'sample',Path(tmp))
            self.assertEqual(d,self.data)
            self.assertEqual(load(Path(tmp)/'summary.json'),self.s)
if __name__=='__main__':unittest.main()
