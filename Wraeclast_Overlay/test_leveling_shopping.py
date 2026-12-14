import unittest
from test_market_comparables import RAW,NOW,fixture
from test_leveling_loadout import XML
import market_comparables as mc
import leveling_shopping as ls
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

class Shopping(unittest.TestCase):
    def setup_xml(self,items=1):
        root=ET.fromstring(XML);group=root.find('./Items/ItemSet[@id="2"]');item=root.find('./Items/Item[@id="2"]');item.text=RAW
        for i in range(items-1):ET.SubElement(group,'Slot',name='Ring '+str(i),itemId='2')
        return ET.tostring(root,encoding='unicode')
    def snapshot(self):return mc.parse_snapshot(fixture(),'PoE 2','Test',NOW)
    def plan(self,**kw):return ls.plan(**dict(dict(raw=self.setup_xml(),level=15,snapshot=self.snapshot(),game='PoE 2',league='Test',unit='Divine',budget=5,confirmed=True,now=NOW),**kw))
    def test_one(self):
        x=self.plan();self.assertTrue(x['complete']);self.assertTrue(x['within']);self.assertEqual(x['subtotal'],'3');self.assertIn('mediana',ls.report(x))
    def test_two_same(self):
        x=self.plan(raw=self.setup_xml(2));self.assertEqual(x['subtotal'],'6');self.assertFalse(x['within']);self.assertEqual(x['rows'][0]['quantity'],2)
    def test_unknown(self):
        x=self.plan(raw=XML);self.assertFalse(x['complete']);self.assertIsNone(x['within']);self.assertIn('indeterminado',ls.report(x))
    def test_before_or_after(self):
        for n in (1,100):
            with self.assertRaises(ValueError):self.plan(level=n)
    def test_scope(self):
        for kw in ({'unit':'Chaos'},{'league':'Other'},{'confirmed':False},{'now':NOW+3600}):
            with self.assertRaises(ValueError):self.plan(**kw)
    def test_insufficient_quantity(self):
        x=self.plan(raw=self.setup_xml(6));self.assertFalse(x['complete']);self.assertEqual(len(x['unknown']),6)
    def test_no_changes(self):
        root=ET.fromstring(self.setup_xml());root.find('./Items/Item[@id="1"]').text=RAW
        x=self.plan(raw=ET.tostring(root,encoding='unicode'));self.assertTrue(x['complete']);self.assertEqual(x['rows'],[])
    def test_no_median(self):
        d=fixture();d['offers'].pop();x=self.plan(snapshot=mc.parse_snapshot(d,'PoE 2','Test',NOW));self.assertIsNone(x['within']);self.assertEqual(x['rows'],[])
