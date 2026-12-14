import unittest,copy,json,tempfile,subprocess,sys
from pathlib import Path
import gem_source as gs
import build_data as bd
import build_requirements as rq
from test_build_mix import fixture


def raw():
    return fixture().replace('treeVersion="0_5"','treeVersion="3_27"').replace('nameSpec="Fireball"','nameSpec="Fireball" gemId="Metadata/Items/Gems/Fixture" skillId="FixtureEffect" level="1" quality="0"')


def data():
    return {'FixtureEffect':{'base_item':{'id':'Metadata/Items/Gems/Fixture','release_state':'released'},'is_support':False,'static':{'stat_requirements':{'str':0,'dex':0}},'per_level':{'1':{'required_level':1,'stat_requirements':{'int':15}},'2':{'required_level':2,'stat_requirements':{'int':20}}}}}

class GemSource(unittest.TestCase):
    def setUp(self):self.raw=raw();self.doc=rq.draft(self.raw,'PoE 1','Test');self.cat=gs.normalize(data(),'3_27','fixture',True)[0]
    def merge(self,raw=None,cat=None):
        r=raw or self.raw;return bd.merge_any(r,rq.draft(r,'PoE 1','Test'),cat or self.cat,'PoE 1','Test',True)
    def test_exact(self):
        d,m=self.merge();self.assertEqual(d['requirements']['gem:1:1'],dict(Level=1,Str=0,Dex=0,Int=15));self.assertEqual(m['filled'],4);self.assertIsNone(d['requirements']['item:Weapon 1']['Level'])
    def test_level(self):self.assertEqual(self.merge(self.raw.replace('level="1" quality','level="2" quality'))[0]['requirements']['gem:1:1']['Int'],20)
    def test_mismatch(self):
        for a,b in [('FixtureEffect','Other'),('Gems/Fixture','Gems/Other'),('quality="0"','quality="20"'),('quality="0"','quality="0" qualityId="Alt"'),('level="1" quality','level="3" quality')]:self.assertEqual(self.merge(self.raw.replace(a,b))[1]['filled'],0)
    def test_missing_is_unknown(self):
        d=data();del d['FixtureEffect']['static']['stat_requirements']['str'];cat,_=gs.normalize(d,'3_27','fixture',True);self.assertIsNone(self.merge(cat=cat)[0]['requirements']['gem:1:1']['Str'])
    def test_ambiguity_and_special(self):
        for mode in ('duplicate','secondary','unreleased'):
            d=data()
            if mode=='duplicate':d['other']=copy.deepcopy(d['FixtureEffect'])
            elif mode=='secondary':d['FixtureEffect']['secondary_granted_effect']='other'
            else:d['FixtureEffect']['base_item']['release_state']='unreleased'
            self.assertRaises(ValueError,gs.normalize,d,'3_27','fixture',True)
    def test_conflicting_sources(self):
        d=data();d['FixtureEffect']['static']['required_level']=99;self.assertRaises(ValueError,gs.normalize,d,'3_27','fixture',True)
    def test_conflict_atomic(self):
        d=copy.deepcopy(self.doc);d['requirements']['gem:1:1']['Int']=99;self.assertRaises(ValueError,gs.merge,self.raw,d,self.cat,'PoE 1','Test',True);self.assertEqual(d['requirements']['gem:1:1']['Int'],99)
    def test_scope_hash_consent(self):
        for cat in (self.cat|{'patch':'3_26'},self.cat|{'records_sha256':'0'*64},self.cat|{'schema_version':True}):self.assertRaises(ValueError,self.merge,cat=cat)
        self.assertRaises(ValueError,gs.merge,self.raw,self.doc,self.cat,'PoE 2','Test',True);self.assertRaises(ValueError,gs.merge,self.raw,self.doc,self.cat,'PoE 1','Test',False)
    def test_invalid_numbers(self):
        for v in (True,-1,2.5):
            d=data();d['FixtureEffect']['per_level']['1']['required_level']=v;self.assertRaises(ValueError,gs.normalize,d,'3_27','fixture',True)
    def test_cli_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'input.json';p.write_text(json.dumps(data()));o=Path(d)/'out.json';args=[sys.executable,'-B','gem_source.py','--local',str(p),'--patch','3_27','--revision','fixture','--out',str(o),'--confirm'];r=subprocess.run(args,capture_output=True);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(gs.read(o),self.cat);self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)

class ItemHints(unittest.TestCase):
    def setUp(self):
        self.raw=raw().replace('Old Wand</Item>','Old Wand\nRequirements:\nLevel: 40\nInt: 90\n--------\n</Item>');self.doc=rq.draft(self.raw,'PoE 1','Test')
    def test_explicit_only(self):
        d,m=rq.merge_item_hints(self.raw,self.doc,'PoE 1','Test',True);self.assertEqual(m,dict(matched=1,filled=2));self.assertEqual(d['requirements']['item:Weapon 1'],dict(Level=40,Int=90,Str=None,Dex=None));self.assertIsNone(d['requirements']['gem:1:1']['Int'])
    def test_bad_block(self):
        r=self.raw.replace('Int: 90','Int: 90 (modified)');d,m=rq.merge_item_hints(r,rq.draft(r,'PoE 1','Test'),'PoE 1','Test',True);self.assertEqual(m['filled'],0)
    def test_conflict_and_confirmation(self):
        self.assertRaises(ValueError,rq.merge_item_hints,self.raw,self.doc,'PoE 1','Test',False);self.doc['requirements']['item:Weapon 1']['Int']=100;self.assertRaises(ValueError,rq.merge_item_hints,self.raw,self.doc,'PoE 1','Test',True);self.assertEqual(self.doc['requirements']['item:Weapon 1']['Int'],100)
