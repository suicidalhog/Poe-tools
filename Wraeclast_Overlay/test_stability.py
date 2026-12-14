import json, tempfile, unittest
from pathlib import Path
import storage,economy
from engine import pob_xml,item_stats
from test_engine import XML

class Stability(unittest.TestCase):
 def test_backup_recover(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'profiles.json'; key=json.dumps(['PoE 2','Standard','A']); a={'profiles':{key:{'notes':'first'}}}; b={'profiles':{key:{'notes':'second'}}}
   storage.save(p,a); storage.save(p,b); self.assertEqual(storage.read_db(p.with_suffix('.bak')),a)
   p.write_text('corrupt'); db,w=storage.load(p); self.assertTrue(w); self.assertEqual(db,a); self.assertEqual(p.read_text(),'corrupt'); self.assertRaises(Exception,storage.save,p,b)
   storage.recover(p,db); self.assertEqual(storage.read_db(p),a); self.assertEqual(len(list(Path(d).glob('*.corrupt-*.json'))),1)
 def test_bad_schema(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'profiles.json';p.write_text('{"profiles":[]}'); self.assertTrue(storage.load(p)[1])
 def test_lock(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'lock'; a=storage.Instance(p)
   try:self.assertRaises(RuntimeError,storage.Instance,p)
   finally:a.close()
   storage.Instance(p).close()
 def test_leagues(self):
  self.assertEqual(economy.leagues([{'id':'test','name':'Test'}]),{'Test':'test'}); self.assertIn('poe2/api/economy/',economy.url('PoE 2','My League')); self.assertRaises(ValueError,economy.leagues,{})
 def test_prices(self):
  obj={'core':{'primary':'exalted'},'items':[{'id':'divine','name':'Divine Orb'}],'lines':[{'id':'divine','primaryValue':100,'volumePrimaryValue':500}]}; self.assertEqual(economy.prices(obj),('exalted',[('Divine Orb',100,500)])); self.assertRaises(ValueError,economy.prices,{})
 def test_flat_vs_percent(self):
  self.assertEqual(item_stats("+50 to maximum life\n10% increased maximum life"),{"Vida":50,"Vida (%)":10})
 def test_xml(self):self.assertEqual(pob_xml(XML),XML)
if __name__=='__main__':unittest.main()
