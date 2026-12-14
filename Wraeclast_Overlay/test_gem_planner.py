import unittest,xml.etree.ElementTree as ET,itertools
import gem_planner as gp,build_variants as bv
from test_build_mix import fixture as base_fixture


def fixture():
    r=ET.fromstring(base_fixture());sets=r.findall('./Skills/SkillSet')
    for i,s in enumerate(sets):
        g=s.find('Skill');gems=g.findall('Gem');gems[0].set('gemId','ActiveA' if i==0 else 'ActiveB');gems[1].set('gemId','SupportA' if i==0 else 'SupportB');ET.SubElement(g,'Gem',gemId='SupportC' if i==0 else 'SupportD',nameSpec='C' if i==0 else 'D')
    return ET.tostring(r,encoding='unicode')


def rules(raw):
    doc=gp.draft(raw,1,'PoE 2','Test');doc['source']='Synthetic fixture';_,base,nodes,_=gp.discover(raw,1)
    for k,g in nodes.items():doc['records'][k]['role']='active' if g.get('gemId').startswith('Active') else 'support'
    doc['allowed_pairs']=[list(p) for p in itertools.combinations(nodes,2)]
    return doc

class GemPlannerTests(unittest.TestCase):
    def setUp(self):self.raw=fixture();self.doc=rules(self.raw)
    def generate(self,confirmed=True):return gp.generate(self.raw,self.doc,'PoE 2','Test',confirmed)
    def test_combinations(self):
        rows,meta=self.generate();self.assertEqual((len(rows),meta['eligible']),(4,3));self.assertEqual(rows[0]['fingerprint'],bv.fingerprint(self.raw));self.assertTrue(rows[0]['is_baseline'])
        for r in rows:
            root=ET.fromstring(r['raw_pob']);g=root.findall('./Skills/SkillSet')[0].find('Skill');self.assertEqual(g[0].get('gemId'),'ActiveA');self.assertEqual(len(g.findall('Gem')),3);self.assertIsNone(root.find('./Build/PlayerStat'))
    def test_missing_pair(self):
        _,_,nodes,_=gp.discover(self.raw,1);bad={k for k,g in nodes.items() if g.get('gemId') in ('SupportB','SupportD')};self.doc['allowed_pairs']=[p for p in self.doc['allowed_pairs'] if set(p)!=bad];self.assertEqual(self.generate()[1]['eligible'],2)
    def test_none_approved(self):
        self.doc['allowed_pairs']=[]
        with self.assertRaises(ValueError):self.generate()
    def test_role_unknown(self):
        _,base,_,_=gp.discover(self.raw,1);self.doc['records'][base[0]]['role']=None
        with self.assertRaises(ValueError):self.generate()
    def test_scope(self):
        self.doc['patch']='wrong'
        with self.assertRaises(ValueError):self.generate()
    def test_confirmation(self):
        with self.assertRaises(ValueError):self.generate(False)
    def test_pair_duplicate(self):
        self.doc['allowed_pairs'].append(self.doc['allowed_pairs'][0][::-1])
        with self.assertRaises(ValueError):self.generate()
    def test_donor_context(self):
        raw=self.raw.replace('<Skill slot="Weapon 1"><Gem nameSpec="Frostbolt"','<Skill slot="Gloves"><Gem nameSpec="Frostbolt"');doc=rules(raw)
        with self.assertRaises(ValueError):gp.generate(raw,doc,'PoE 2','Test',True)
    def test_missing_id(self):
        raw=self.raw.replace(' gemId="ActiveA"','')
        with self.assertRaises(ValueError):gp.draft(raw,1,'PoE 2','Test')
    def test_duplicate_id(self):
        raw=self.raw.replace('gemId="SupportD"','gemId="SupportB"');doc=rules(raw);rows,meta=gp.generate(raw,doc,'PoE 2','Test',True);self.assertEqual(meta['eligible'],2)
    def test_unapproved_reference_disclosed(self):
        _,base,_,_=gp.discover(self.raw,1);self.doc['allowed_pairs']=[p for p in self.doc['allowed_pairs'] if set(p)!=set(base[1:])];self.assertFalse(self.generate()[1]['reference_pairs_approved'])
