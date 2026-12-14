import unittest,copy,tempfile,os
from pathlib import Path
from unittest.mock import patch
import tree_source as ts,passive_expansion as pe
from test_tree_budget_037 import tree_fixture
REV='a'*40

def data():
    def n(k,links,**kw):return dict(skill=k,name=f'Node {k}',stats=['Example'],**{'in':[],'out':links},**kw)
    return {'nodes':{'root':{},'r':n(9,['a'],classStartIndex=1),'a':n(10,['b','special','other']),'b':n(11,['c']),'c':n(12,['d']),'d':n(13,[]),'special':n(99,['d'],isMastery=True),'other':n(88,['d'],classStartIndex=2)}}

def package(d=None,game='PoE 2',patch='0_5'):
    return ts.envelope(game,REV,patch,data() if d is None else d,'local-declared',True)

class TreeSource(unittest.TestCase):
    def test_graph_and_generation(self):
        d=ts.draft(tree_fixture(),package(),'PoE 2','Test','9',True);self.assertEqual(d['nodes'],['9','10','11','12','13']);self.assertNotIn(['10','13'],d['edges']);d.update(targets=['13'],additional_points=2);rows,m=pe.generate(tree_fixture(),d,'PoE 2','Test',True);self.assertEqual(m['shown'],1);self.assertIn('10,11,12,13',rows[1]['raw_pob']);self.assertIn(REV,d['source'])
    def test_special_reference_rejected(self):
        raw=tree_fixture().replace('nodes="10,11"','nodes="10,99"');self.assertRaises(ValueError,ts.draft,raw,package(),'PoE 2','Test','9',True)
    def test_wrong_root(self):self.assertRaises(ValueError,ts.draft,tree_fixture(),package(),'PoE 2','Test','88',True)
    def test_scope(self):
        for p in (package(game='PoE 1'),package(patch='0_6')):self.assertRaises(ValueError,ts.draft,tree_fixture(),p,'PoE 2','Test','9',True)
    def test_hash(self):
        p=package();p['data']['nodes']['a']['name']='tampered';self.assertRaises(ValueError,ts.validate,p,'PoE 2','0_5')
    def test_url(self):
        for r in ('main','a'*39,'../foo','A'*40):self.assertRaises(ValueError,ts.source_url,'PoE 1',r)
        self.assertIn('/skilltree-export/'+REV,ts.source_url('PoE 1',REV));self.assertIn('/poe2-skilltree-export/'+REV,ts.source_url('PoE 2',REV))
    def test_duplicate_hash(self):
        d=data();d['nodes']['new']=dict(d['nodes']['a']);self.assertRaises(ValueError,ts.graph,d)
    def test_unknown_edge(self):
        d=data();d['nodes']['a']['out']=[{'id':'b'}];self.assertRaises(ValueError,ts.graph,d)
    def test_disconnected(self):
        d=data();d['nodes']['r']['out']=[];self.assertRaises(ValueError,ts.draft,tree_fixture(),package(d),'PoE 2','Test','9',True)
    def test_transport_and_offline(self):
        calls=[]
        def fake(url):calls.append(url);return data(),{}
        with patch.dict(os.environ,{'WRAECLAST_OFFLINE':'1'}):self.assertRaises(ValueError,ts.fetch,'PoE 2',REV,'0_5',True,fake)
        with patch.dict(os.environ,{'WRAECLAST_OFFLINE':'0'}):
            self.assertRaises(ValueError,ts.fetch,'PoE 2',REV,'0_5',False,fake);d=ts.fetch('PoE 2',REV,'0_5',True,fake)
        self.assertEqual(calls,[ts.source_url('PoE 2',REV)]);self.assertEqual(d['origin'],'download')
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.json';p.write_text('{"a":1,"a":2}');self.assertRaises(ValueError,ts.read,p)
