import unittest
from fractions import Fraction
from craft_pool import pool, odds, resolve_base


def mod(side,group,weight=100,level=1,spawn=None,gen=None,adds=None,essence=False,domain='item'):
    return dict(name=group,domain=domain,generation_type=side,groups=[group],required_level=level,
                is_essence_only=essence,spawn_weights=spawn if spawn is not None else [{'tag':'ring','weight':weight}],
                generation_weights=gen or [],adds_tags=adds or [],stats=[{'id':group,'min':1,'max':2}])

class TestPool(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={'life':mod('prefix','life',100),'life2':mod('prefix','life',200,level=40),'mana':mod('prefix','mana',100),'res':mod('suffix','res',200),'no':mod('suffix','blocked',spawn=[{'tag':'ring','weight':0},{'tag':'default','weight':1000}]),'rare':mod('prefix','rare',100,level=90),'ess':mod('suffix','ess',essence=True),'other':mod('suffix','other',domain='monster')}
    def rows(self,existing=(),**kw):return pool(self.b,self.m,'Iron Ring',50,existing,**kw)
    def test_probability(self):self.assertEqual(odds(self.rows(),['life','life2']),Fraction(1,2))
    def test_group_exclusion(self):self.assertEqual({x.id for x in self.rows(['life'])},{'mana','res'})
    def test_zero_first_match(self):self.assertNotIn('no',{x.id for x in self.rows()})
    def test_slot_cap(self):
        self.m['x']=mod('prefix','x');self.m['y']=mod('prefix','y')
        self.assertEqual({x.id for x in self.rows(['life','x','y'])},{'res'})
    def test_floor(self):self.assertEqual([x.id for x in self.rows(min_level=35)],['life2'])
    def test_multiplier_and_dynamic_tag(self):
        self.m['life']['adds_tags']=['flag'];self.m['res']['generation_weights']=[{'tag':'flag','weight':50}]
        self.assertEqual(odds(self.rows(['life']),['res']),Fraction(1,2))
    def test_unknown_id(self):
        with self.assertRaises(ValueError):self.rows(['unknown'])
    def test_conflicting_groups(self):
        with self.assertRaises(ValueError):self.rows(['life','life2'])
    def test_invalid_target(self):
        with self.assertRaises(ValueError):odds(self.rows(),['rare'])
    def test_ambiguous_base(self):
        self.b['C']=self.b['B'].copy()
        with self.assertRaises(ValueError):resolve_base(self.b,'Iron Ring')
    def test_nonordinary_base(self):
        self.b['B']['item_class']='Jewel'
        with self.assertRaises(ValueError):self.rows()
    def test_implicit_tags(self):
        self.b['B']['implicits']=['imp'];self.m['imp']=mod('implicit','imp',adds=['flag']);self.m['res']['generation_weights']=[{'tag':'flag','weight':0}]
        self.assertNotIn('res',{x.id for x in self.rows()})
    def test_unknown_essence_zero_spawn_ignored(self):
        del self.m['no']['is_essence_only']
        self.assertNotIn('no',{x.id for x in self.rows()})
    def test_unknown_essence_zero_generation_ignored(self):
        del self.m['res']['is_essence_only'];self.m['res']['generation_weights']=[{'tag':'ring','weight':0}]
        self.assertNotIn('res',{x.id for x in self.rows()})
    def test_unknown_essence_positive_weight_rejected(self):
        del self.m['res']['is_essence_only']
        with self.assertRaisesRegex(ValueError,'afixo elegível: res'):self.rows()
    def test_unknown_essence_blocked_group_ignored(self):
        del self.m['life2']['is_essence_only']
        self.assertEqual({x.id for x in self.rows(['life'])},{'mana','res'})
    def test_malformed(self):
        self.m['res']['spawn_weights']=[{'tag':'ring','weight':-1}]
        with self.assertRaises(ValueError):self.rows()

if __name__=='__main__':unittest.main()
