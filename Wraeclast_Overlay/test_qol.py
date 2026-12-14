import unittest, tempfile, json
from pathlib import Path
import lootcraft as lc, storage
RAW='Item Class: Boots\nRarity: Rare\nStorm Step\nLeather Boots\n--------\nItem Level: 82\n--------\n+80 to maximum life\n+30% to fire resistance'
class TestQoL(unittest.TestCase):
 def test_item(self):
  x=lc.item(RAW);self.assertEqual(x['base'],'Leather Boots');self.assertEqual(x['ilvl'],82);self.assertEqual(x['stats']['Vida'],80)
 def test_targets(self):
  x,decision,h,m,u,d=lc.inspect(RAW,lc.targets('Vida=75\nRes. fogo=35\nRes. gelo=20'),80);self.assertEqual(h,['Vida']);self.assertEqual(m,['Res. fogo']);self.assertEqual(u,['Res. gelo']);self.assertIn('CRAFT',decision)
 def test_protect(self):
  for x in [RAW+'\nCorrupted', RAW.replace('Rare','Unique'),RAW+'\nMirrored',RAW+'\n+5 to maximum life (fractured)']:
   self.assertIn('PROTEGER',lc.inspect(x,{'Vida':70})[1])
 def test_no_discard(self):self.assertIn('não descartar',lc.inspect(RAW,{})[1])
 def test_all_targets(self):self.assertIn('USAR OU VENDER',lc.inspect(RAW,{'Vida':70},80)[1])
 def test_delta_unknown(self):self.assertEqual(lc.inspect(RAW,{},current=RAW.replace('+80','+50'))[-1]['Vida'],30)
 def test_invalid(self):
  for x in ['garbage','Rarity: Currency\nChaos Orb','Rarity: Rare\n--------']:
   self.assertRaises(ValueError,lc.item,x)
  for x in ['foo=10','Vida=nan','Vida=1\nVida=2','Vida=-1']:
   self.assertRaises(ValueError,lc.targets,x)
 def test_craft_reuse(self):
  d=lc.craft_model(20,15,10,65);self.assertEqual(d['mean'],170);self.assertEqual(d['attempts'],3);self.assertAlmostEqual(d['chance'],.271);self.assertEqual(d['cost95'],455)
 def test_craft_replace(self):
  d=lc.craft_model(20,15,10,70,True);self.assertEqual(d['mean'],350);self.assertEqual(d['attempts'],2);self.assertAlmostEqual(d['chance'],.19);self.assertEqual(d['cost95'],1015)
 def test_craft_guaranteed(self):
  d=lc.craft_model(1,1,100,1);self.assertEqual(d['chance'],0);self.assertEqual(lc.craft_model(1,1,100,2)['chance'],1)
 def test_craft_invalid(self):
  for p in (0,101,'nan','inf'):self.assertRaises(ValueError,lc.craft_model,0,1,p,10)
  self.assertRaises(ValueError,lc.craft_model,0,0,10,10)
 def test_game_routes(self):
  self.assertRaises(ValueError,lc.route,'PoE 2','Alteration');self.assertRaises(ValueError,lc.route,'PoE 1','Exalted Orb');self.assertEqual(len(lc.route('PoE 2','Essence')),4)
 def test_trade(self):
  for game,path in [('PoE 1','/trade/search/'),('PoE 2','/trade2/search/poe2/')]:
   u,b=lc.trade_brief(game,'Test League','Leather Boots','Vida',5,'Divine');self.assertIn(path+'Test%20League',u);self.assertIn('5 Divine',b)
   self.assertRaises(ValueError,lc.trade_brief,game,'SSF Standard','Boots','',5,'D')
 def test_quotes(self):
  self.assertEqual(lc.quote_summary('1\n5\n2\n4'),(4,1,3,5));self.assertRaises(ValueError,lc.quote_summary,'nan')
 def test_storage(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'profiles.json';k=json.dumps(['PoE 1','Standard','A']);k2=json.dumps(['PoE 2','Standard','B']);db={'profiles':{k:{'qol_queue':[lc.entry('Boots','Loot','Review')],'qol_settings':{'targets':'Vida=70'}},k2:{}}};storage.save(path,db);loaded=storage.read_db(path);self.assertEqual(loaded,db);self.assertNotIn('qol_queue',loaded['profiles'][k2]);db['profiles'][k]['qol_queue'][0]['kind']='bad';storage.save(path,db);self.assertRaises(ValueError,storage.read_db,path)
