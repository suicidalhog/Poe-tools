import unittest
from types import SimpleNamespace as NS
from craft_inventory import coverage,report,BENCH


def candidate(materials=(),prep=(),base='Bow'):
    return NS(base=base,ilvl=80,policy=NS(maximum_materials=materials),preparation=prep)


def item(i,name,qty,category='Currency'):
    return dict(id=str(i),kind='exchange',name=name,quantity=qty,category=category)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.doc=dict(schema_version=1,game='PoE 2',league='Test',source='Fixture',items=[item(1,'Exalted Orb',1),item(2,'Exalted Orb',2),item(3,'Omen of Sinistral Exaltation',1,'Ritual'),item(4,'Greater Essence of Test',1,'Essences')])
    def run_coverage(self,rows,doc=None,confirmed=True):
        return coverage(rows,self.doc if doc is None else doc,'PoE 2','Test',confirmed)
    def test_aggregate_and_shortage(self):
        r=self.run_coverage([candidate((('Exalted Orb',4),))])['candidates'][0]
        self.assertEqual(r['materials'][0]['available'],3)
        self.assertEqual(r['materials'][0]['missing'],1)
        self.assertFalse(r['covered'])
    def test_essence_and_omen(self):
        r=self.run_coverage([candidate((('Exalted Orb',1),('Omen of Sinistral Exaltation',1)),('Greater Essence of Test','x',1))])['candidates'][0]
        self.assertTrue(r['covered']);self.assertEqual(len(r['materials']),3)
    def test_bench_unknown(self):
        r=self.run_coverage([candidate(((BENCH,1),))])['candidates'][0]
        self.assertIsNone(r['materials'][0]['missing']);self.assertFalse(r['covered'])
    def test_no_cross_candidate_reservation(self):
        r=self.run_coverage([candidate((('Exalted Orb',3),))]*2)
        self.assertTrue(all(c['covered'] for c in r['candidates']));self.assertIn('Alternativas independentes',report(r))
    def test_exact_name_and_category(self):
        self.doc['items']=[item(1,'Exalted Orb',50,'Ritual'),item(2,'exalted orb',50)]
        r=self.run_coverage([candidate((('Exalted Orb',1),))])['candidates'][0]
        self.assertEqual(r['materials'][0]['available'],0)
    def test_confirmation_scope_duplicate(self):
        for doc,confirmed in [(self.doc,False),(self.doc|{'league':'Other'},True),(self.doc|{'items':[self.doc['items'][0]]*2},True)]:
            with self.assertRaises(ValueError):self.run_coverage([],doc,confirmed)
    def test_no_actions(self):
        r=self.run_coverage([candidate()]);self.assertTrue(r['candidates'][0]['covered']);self.assertIn('Não reduz',report(r))
    def test_invalid_max(self):
        with self.assertRaises(ValueError):self.run_coverage([candidate((('Exalted Orb',0),))])
