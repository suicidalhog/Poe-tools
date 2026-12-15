import json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import anoint_planner as a

def doc(game='PoE 2'):
    return {'schema':1,'game':game,'patch':'test','source':'fixture synthetic','recipes':[{'notable':'Example','ingredients':['A','B','A']}]}

class AnointTests(unittest.TestCase):
    def test_quantity_and_order(self):
        c=a.validate(doc(),'PoE 2','test')
        q={'total':8,'unit':'Chaos','rows':[('Delirium','A',2,2,4),('Delirium','B',1,4,4)]}
        with patch.object(a.mq,'material_basket',return_value=q) as m:
            r=a.estimate(c,Mock(),'PoE 2','Standard','test','example',8)
            self.assertTrue(r['within']);self.assertEqual(r['ingredients'],('A','B','A'))
            self.assertEqual(m.call_args.args[3],{('Delirium','A'):2,('Delirium','B'):1})
            self.assertIn('8 Chaos',a.report(r))
    def test_missing_quote(self):
        with patch.object(a.mq,'material_basket',side_effect=ValueError('stale')):
            r=a.estimate(a.validate(doc(),'PoE 2','test'),Mock(),'PoE 2','Standard','test','Example',0)
            self.assertIsNone(r['within']);self.assertIsNone(r['quote']);self.assertIn('desconhecido',a.report(r))
    def test_wrong_scope(self):
        with self.assertRaises(ValueError):a.validate(doc(),'PoE 1','test')
        with self.assertRaises(ValueError):a.validate(doc(),'PoE 2','other')
    def test_duplicate_oils(self):
        d=doc('PoE 1');d['recipes'].append({'notable':'Other','ingredients':['A','A','B']})
        with self.assertRaises(ValueError):a.validate(d,'PoE 1','test')
    def test_order_distinct_poe2(self):
        d=doc();d['recipes'].append({'notable':'Other','ingredients':['A','A','B']})
        self.assertEqual(len(a.validate(d,'PoE 2','test')['recipes']),2)
    def test_duplicate_names(self):
        d=doc();d['recipes'].append({'notable':'example','ingredients':['C','C','C']})
        with self.assertRaises(ValueError):a.validate(d,'PoE 2','test')
    def test_import_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'r.json';p.write_text(json.dumps(doc()),encoding='utf-8')
            with self.assertRaises(ValueError):a.read_catalog(p,'PoE 2','test')
            self.assertEqual(a.read_catalog(p,'PoE 2','test',True)['patch'],'test')
            p.write_text('{"schema":1,"schema":1}',encoding='utf-8')
            with self.assertRaises(ValueError):a.read_catalog(p,'PoE 2','test',True)
    def test_reject_invalid(self):
        for ingredients in ([],['A','B'],['A','B',None],['A','B','\n'],['A','a','B']):
            d=doc();d['recipes'][0]['ingredients']=ingredients
            with self.assertRaises(ValueError):a.validate(d,'PoE 2','test')
