import unittest, base64,zlib
from engine import *
XML='''<PathOfBuilding><Build className="Witch" ascendClassName="Infernalist" level="80"/><Items activeItemSet="1"><Item id="1">Rarity: RARE\nTest\nBoots\n+50 to maximum life</Item><ItemSet id="1"><Slot name="Boots" itemId="1"/></ItemSet></Items><Skills><Skill><Gem nameSpec="Comet"/><Gem nameSpec="Support"/></Skill></Skills><Tree><Spec title="Level 10" nodes="1,2" treeVersion="0_5"><URL>https://example.com/tree</URL></Spec></Tree></PathOfBuilding>'''
class Test(unittest.TestCase):
 def test_pob(self):
  for raw in [XML,base64.urlsafe_b64encode(zlib.compress(XML.encode())).decode().rstrip('=')]:
   b=pob_load(raw);self.assertEqual(b['asc'],'Infernalist');self.assertIn('Boots',b['slots']);self.assertEqual(b['groups'],['Comet + Support']);self.assertEqual(b['trees'][0]['title'],'Level 10')
 def test_stats(self):
  a='+50 to maximum life\n+10% to all elemental resistances';b='+75 to maximum life\n+20% to fire resistance';d=dict((k,delta) for k,_,_,delta in compare(a,b));self.assertEqual(d['Vida'],25);self.assertEqual(d['Res. fogo'],10);self.assertEqual(d['Res. gelo'],-10)
 def test_craft(self):
  self.assertEqual(craft(20,15,.1),(170,29,455));self.assertEqual(craft(2,3,1),(5,1,5));self.assertRaises(ValueError,craft,2,3,0)
 def test_regex(self):self.assertEqual(regex_build('life\n+fire'),'"life|\\+fire"')
 def test_trade(self):self.assertIn('SSF%20Standard',trade_url('PoE 2','SSF Standard'))
 def test_bad(self):self.assertRaises(ValueError,pob_load,'<!DOCTYPE x><PathOfBuilding/>')
if __name__=='__main__':unittest.main()
