import io,json,threading,unittest
from contextlib import redirect_stdout,redirect_stderr
from copy import deepcopy
from unittest.mock import patch

from catalog_audit import flag_profile,matrix,representatives
from craft_pool import audit_pool,pool,NoEligibleAffixes
from test_craft_pool import mod
import diagnostico_crafting as cli


def base(cls='Ring',tags=None):
    return dict(name='Fixture '+cls,item_class=cls,domain='item',tags=tags or ['ring'],implicits=[],release_state='released')


class TestCatalogAudit(unittest.TestCase):
    def setUp(self):
        self.b={'B':base()}
        self.m={'known':mod('prefix','life',100),'res':mod('suffix','res',200)}
    def audit(self,existing=(),**kw):
        return audit_pool(self.b,self.m,'B',80,existing,**kw)
    def test_compatible_matches_strict_pool(self):
        r=self.audit(); rows=pool(self.b,self.m,'B',80,[])
        self.assertEqual(r['status'],'ordinary_pool_compatible')
        self.assertEqual(r['known_eligible'],len(rows))
        self.assertEqual(r['known_weight'],str(sum(a.weight for a in rows)))
        self.assertNotIn('chance',r)
    def test_block_all_unknown_flags_without_mutation(self):
        self.m['missing']=mod('prefix','missing',20);del self.m['missing']['is_essence_only']
        self.m['invalid']=mod('suffix','invalid',60,essence=0)
        before=deepcopy(self.m)
        r=self.audit()
        self.assertEqual((r['status'],r['unknown_essence'],r['known_weight']),('blocked',2,'300'))
        self.assertEqual([x['flag'] for x in r['unknown_samples']],['missing','not_boolean'])
        self.assertEqual(before,self.m)
        with self.assertRaises(ValueError):pool(self.b,self.m,'B',80,[])
    def test_zero_blocked_and_wrong_side_not_counted(self):
        self.m.update(zero=mod('suffix','z',0,essence=None),
                      factor=mod('suffix','f',100,essence=None,gen=[{'tag':'ring','weight':0}]),
                      group=mod('prefix','life',500,essence=None),
                      wrong=mod('suffix','x',100,essence=None))
        r=self.audit(['known'],side='prefix')
        self.assertEqual(r['unknown_essence'],0);self.assertEqual(r['status'],'empty');self.assertEqual(r['skipped'],6)
    def test_invalid_catalog_rows_counted_and_sample_bounded(self):
        self.m.update({str(i):mod('suffix','x'+str(i),essence=None) for i in range(20)})
        self.m['broken']=mod('prefix','broken');self.m['broken']['stats']=[{}]
        self.m['bad_weight']=mod('prefix','weight',-1)
        r=self.audit(sample_limit=2)
        self.assertEqual((r['unknown_essence'],r['invalid_rows']),(20,2))
        self.assertEqual(len(r['unknown_samples']),2)
        self.assertTrue(r['unknown_samples_truncated'])
        self.assertFalse(r['invalid_samples_truncated'])
        self.assertEqual(r['skipped']+r['unknown_essence']+r['invalid_rows']+r['known_eligible'],len(self.m))
    def test_invalid_existing_state_not_guessed(self):
        self.m['known']['is_essence_only']=None
        with self.assertRaises(ValueError):self.audit(['known'])
    def test_cancel_and_bad_limit(self):
        event=threading.Event();event.set()
        with self.assertRaisesRegex(ValueError,'cancelada'):self.audit(cancel=event)
        with self.assertRaises(ValueError):self.audit(sample_limit=51)
    def test_flag_profile_counts_strict_booleans(self):
        self.m.update(a={},b={'is_essence_only':False},c={'is_essence_only':True},d={'is_essence_only':1},e=None)
        self.assertEqual(flag_profile(self.m),{'true':1,'false':3,'missing':1,'not_boolean':2})
    def test_matrix_deterministic_and_bounded(self):
        self.b.update(A=base(),C=base('Bow',['bow']),D=base('Amulet'),E=base('Jewel'))
        self.b['D']['implicits']=['implicit']
        one,total=representatives(self.b,limit=1)
        self.assertEqual(one,[('Bow','C')]);self.assertEqual(total,2)
        r=matrix(self.b,self.m,limit=1);self.assertTrue(r['class_sample_truncated'])
        self.assertEqual(r['scenario_counts']['empty'],1)
        r=matrix(self.b,self.m);self.assertEqual(r['scenario_counts']['ordinary_pool_compatible'],1)
        self.assertEqual(r['scenarios'][1]['base_id'],'A')
    def test_matrix_records_state_error(self):
        self.b['B']['tags']=None
        r=matrix(self.b,self.m);self.assertEqual(r['scenario_counts']['blocked_state'],1)
    def test_cli_audit_modes_emit_json_without_odds(self):
        for args,key in ((['--audit','--base','B'],'audit'),(['--audit-matrix'],'audit_matrix')):
            with patch('sys.argv',['diagnostico_crafting.py']+args),patch.object(cli,'catalogs',return_value=({'bases':self.b,'mods':self.m},{})),redirect_stdout(io.StringIO()) as o:
                self.assertEqual(cli.main(),0);r=json.loads(o.getvalue());self.assertIn(key,r);self.assertIsNone(r['scenario'])
    def test_cli_rejects_misleading_options(self):
        for args in (['--audit','--target','known'],['--audit-matrix','--base','B'],['--audit-matrix','--side','prefix']):
            with patch('sys.argv',['diagnostico_crafting.py']+args),redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as e:cli.main()
                self.assertEqual(e.exception.code,2)

if __name__=='__main__':unittest.main()
