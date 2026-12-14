import unittest,copy
import xml.etree.ElementTree as ET
import upgrade_market as u
import market_comparables as m
from test_market_comparables import RAW,NOW,fixture
from test_intelligence import xml


def build(dps=100,ehp=200,ring='old',other='helmet',tree='1',config='true'):
    r=ET.fromstring(xml(dps,ehp,config=config));r.find('./Tree/Spec').set('nodes',tree)
    ET.SubElement(r,'Skills');items=ET.SubElement(r,'Items',activeItemSet='1');s=ET.SubElement(items,'ItemSet',id='1')
    for ident,slot,text in [('1','Ring 1',ring),('2','Helmet',other)]:
        ET.SubElement(items,'Item',id=ident).text=text;ET.SubElement(s,'Slot',name=slot,itemId=ident)
    return ET.tostring(r,encoding='unicode')

class UpgradeMarket(unittest.TestCase):
    def setUp(self):
        self.raw=build();self.candidate=build(130,220,RAW);self.a=u.audit(self.raw,self.candidate,'Ring 1');self.s=m.parse_snapshot(fixture(),'PoE 2','Test',NOW)
    def test_single_slot(self):
        self.assertEqual(self.a['item_text'],RAW);self.assertAlmostEqual(self.a['deltas']['FullDPS'][3],30)
    def test_multiple_changes(self):
        for b in (build(130,220,RAW,'new helmet'),build(130,220,RAW,tree='1,2'),build(130,220,RAW,config='false'),build(130,220,'old')):
            with self.assertRaises(ValueError):u.audit(self.raw,b,'Ring 1')
    def test_wrong_slot(self):
        with self.assertRaises(ValueError):u.audit(self.raw,self.candidate,'Helmet')
    def test_skills_and_attributes(self):
        for path in ('Skills','Build','Items/ItemSet/Slot'):
            r=ET.fromstring(self.candidate);r.find(path).set('changed','true')
            with self.assertRaises(ValueError):u.audit(self.raw,ET.tostring(r,encoding='unicode'),'Ring 1')
    def test_ambiguous_sets(self):
        r=ET.fromstring(self.candidate);ET.SubElement(r.find('Items'),'ItemSet',id='2')
        with self.assertRaises(ValueError):u.audit(self.raw,ET.tostring(r,encoding='unicode'),'Ring 1')
    def test_exact_market(self):
        x=u.price_candidate(self.a,self.s,RAW,True,NOW);self.assertEqual((x['count'],x['price'],x['unit']),(5,3,'Divine'));self.assertAlmostEqual(x['ehp'],10)
    def test_confirmation_and_small_sample(self):
        for raw,confirm in ((RAW,False),(RAW.replace('+100','+99'),True)):
            with self.assertRaises(ValueError):u.price_candidate(self.a,self.s,raw,confirm,NOW)
    def test_mismatched_market_item(self):
        a=u.audit(self.raw,build(130,220,RAW.replace('+100','+99')),'Ring 1')
        with self.assertRaisesRegex(ValueError,'diverge'):u.price_candidate(a,self.s,RAW,True,NOW)
    def test_rank(self):
        x=u.price_candidate(self.a,self.s,RAW,True,NOW);h=self.a['base']['hash']
        self.assertAlmostEqual(u.rank([x],h,self.s,3,'DPS',now=NOW)[0]['score'],10);self.assertFalse(u.rank([x],h,self.s,2,now=NOW))
        y=dict(x,ehp=-10);self.assertFalse(u.rank([y],h,self.s,3,'DPS',now=NOW));self.assertTrue(u.rank([y],h,self.s,3,'DPS',max_ehp_loss=10,now=NOW))
    def test_snapshot_and_scope(self):
        x=u.price_candidate(self.a,self.s,RAW,True,NOW);h=self.a['base']['hash'];s=copy.deepcopy(self.s);s['rows'][0]=(s['rows'][0][0],99)
        for b,snap,t in ((h,s,NOW),('other',self.s,NOW),(h,self.s,NOW+4000)):
            with self.assertRaises(ValueError):u.rank([x],b,snap,10,now=t)
    def test_no_missing_metrics(self):
        a=copy.deepcopy(self.a);a['deltas'].pop('TotalEHP')
        with self.assertRaises(ValueError):u.price_candidate(a,self.s,RAW,True,NOW)
    def test_reindexed_items(self):
        r=ET.fromstring(self.candidate);r.find('./Items/Item').set('id','7');r.find('./Items/ItemSet/Slot').set('itemId','7');self.assertEqual(u.audit(self.raw,ET.tostring(r,encoding='unicode'),'Ring 1')['item_text'],RAW)
