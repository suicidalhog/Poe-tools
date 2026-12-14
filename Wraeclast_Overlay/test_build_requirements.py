import unittest,json,copy
import build_requirements as req
from test_build_mix import fixture

class Requirements(unittest.TestCase):
    def setUp(self):
        self.raw=fixture().replace('Old Wand','Old Wand\n--------\nRequirements:\nLevel: 40\nInt: 80\n--------');self.scope=json.dumps(['PoE 2','Test','Exile']);self.doc=req.draft(self.raw,'PoE 2','Test')
    def go(self,doc=None,confirmed=True):return req.audit(self.raw,doc or self.doc,'PoE 2','Test',confirmed)
    def complete(self):
        d=copy.deepcopy(self.doc);d['attributes']={a:100 for a in req.ATTR}
        for k in d['requirements']:d['requirements'][k]={a:0 for a in req.ATTR}
        d['requirements']['item:Weapon 1'].update(Level=40,Int=80)
        for r in d['resources'].values():r.update(capacity=100,minimum_free=10,groups={k:0 for k in r['groups']})
        return d
    def test_unknown_not_zero(self):
        r=self.go();self.assertEqual(r['status'],'UNKNOWN');self.assertEqual(len(r['unknown']),r['checked']);self.assertIn('desconhecido',req.report(r))
    def test_hints(self):
        rows,groups=req.components(self.raw);self.assertEqual(rows['item:Weapon 1']['hint'],{'Level':40,'Int':80});self.assertIn('gem:1:2',rows);self.assertEqual(len(groups),2);self.assertIsNone(req._hint('Requirements:\nLevel: 2\nOther: 1\n--------'))
    def test_pass_and_deficits(self):
        d=self.complete();self.assertEqual(self.go(d)['status'],'DECLARED_CHECKS_PASS');d['attributes']['Int']=60;d['resources']['Spirit']['groups']['1']=95;r=self.go(d);self.assertEqual(r['status'],'DEFICITS');self.assertEqual(sorted(v for _,v in r['deficits']),[5,20]);self.assertIn('não validação',req.report(r))
    def test_partial_reservation(self):
        d=self.complete();d['resources']['Spirit']['groups'].update({'1':95,'2':None});self.assertTrue(any(k.startswith('Spirit') and v==5 for k,v in self.go(d)['deficits']));d['resources']['Spirit']['groups']['1']=70;self.assertIn('Spirit / reserva final declarada',self.go(d)['unknown'])
    def test_below_hint_refused(self):
        d=self.complete();d['requirements']['item:Weapon 1']['Int']=0;self.assertRaises(ValueError,self.go,d)
    def test_invalid_or_unconfirmed(self):
        self.assertRaises(ValueError,self.go,confirmed=False)
        for key,val in [('fingerprint','wrong'),('schema_version',True),('resources',{}),('requirements',{})]:self.assertRaises(ValueError,self.go,self.doc|{key:val})
        d=self.complete();d['attributes']['Level']=True;self.assertRaises(ValueError,self.go,d)
    def test_poe1_resources(self):self.assertNotIn('Spirit',req.draft(self.raw,'PoE 1','Test')['resources'])
    def test_session_record(self):
        v=req.record(self.scope,self.raw,self.complete(),True,now=100);self.assertEqual(req.current(v,self.scope,self.raw,101)['status'],'DECLARED_CHECKS_PASS');self.assertIsNone(req.current(v,self.scope,self.raw,3701));self.assertIsNone(req.current(v,self.scope+'x',self.raw,101));self.assertIsNone(req.current(v,self.scope,self.raw.replace('Old Wand','Other'),101))
    def test_catalog_exact_merge(self):
        cat=req.catalog_draft(self.raw,'PoE 2');cat['source']='Fixture version 1';rows,_=req.components(self.raw);key=rows['item:Weapon 1']['identity'];cat['records'][key]['requirements'].update(Level=40,Int=80);gem=rows['gem:1:1']['identity'];cat['records'][gem]['requirements']['Level']=12;d,r=req.merge_catalog(self.raw,self.doc,cat,'PoE 2','Test',True);self.assertEqual(r['filled'],3);self.assertEqual(d['requirements']['gem:1:1']['Level'],12);self.assertIsNone(d['attributes']['Level']);self.assertIsNone(self.doc['requirements']['gem:1:1']['Level'])
    def test_catalog_scope_conflict(self):
        cat=req.catalog_draft(self.raw,'PoE 2');cat['source']='Fixture';rows,_=req.components(self.raw);cat['records'][rows['item:Weapon 1']['identity']]['requirements']['Level']=50
        for c,confirmed in [(cat|{'patch':'other'},True),(cat|{'game':'PoE 1'},True),(cat,False)]:self.assertRaises(ValueError,req.merge_catalog,self.raw,self.doc,c,'PoE 2','Test',confirmed)
        self.doc['requirements']['item:Weapon 1']['Level']=40;self.assertRaises(ValueError,req.merge_catalog,self.raw,self.doc,cat,'PoE 2','Test',True)
    def test_catalog_gem_level_identity(self):
        cat=req.catalog_draft(self.raw,'PoE 2');cat['source']='Fixture';rows,_=req.components(self.raw);cat['records'][rows['gem:1:1']['identity']]['requirements']['Level']=12;changed=self.raw.replace('nameSpec="Fireball"','nameSpec="Fireball" level="2"');d,r=req.merge_catalog(changed,req.draft(changed,'PoE 2','Test'),cat,'PoE 2','Test',True);self.assertEqual(r['filled'],0);self.assertIsNone(d['requirements']['gem:1:1']['Level'])
