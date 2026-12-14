import unittest,time,tempfile,json
from pathlib import Path
from unittest.mock import Mock
from test_intelligence import xml
import experimental_builds as e, mechanics_scenarios as m, datahub as dh

def doc():return {'schema_version':1,'game':'PoE 2','league':'A','patch':'0_5','source':'fixture','skills':[{'class':'Witch','asc':'Test','skill':'A','supports':['B','C','D']}],'known':[{'class':'witch','asc':'test','skill':'a','supports':['c','b']}]}
def feed():return dict(doc(),fetched=1000,builds=[{'name':'A','raw_pob':xml()},{'name':'B','raw_pob':xml()}])
class Experimental(unittest.TestCase):
    def gen(self,d,**kw):return e.generate(d,'PoE 2','A','0_5',**kw)
    def test_new_combinations(self):
        r=self.gen(doc())['candidates'];self.assertEqual(len(r),2);self.assertTrue(all(x['dps'] is None and x['status']=='EXPERIMENTAL_UNVALIDATED' for x in r))
    def test_scope(self):self.assertRaises(ValueError,self.gen,dict(doc(),league='B'))
    def test_limit(self):self.assertEqual(len(self.gen(doc(),limit=1)['candidates']),1)
    def test_duplicates(self):
        d=doc();d['skills'][0]['supports']=['a','A'];self.assertRaises(ValueError,self.gen,d)
    def test_feed(self):self.assertEqual(len(e.import_feed(feed(),'PoE 2','A','0_5',1000)),1)
    def test_stale(self):self.assertRaises(ValueError,e.import_feed,feed(),'PoE 2','A','0_5',100000)
    def test_future(self):self.assertRaises(ValueError,e.import_feed,feed(),'PoE 2','A','0_5',999)
    def test_patch(self):
        d=feed();d['builds'][0]['raw_pob']=xml().replace('0_5','bad');self.assertRaises(ValueError,e.import_feed,d,'PoE 2','A','0_5',1000)
    def test_library_no_overwrite(self):
        r=e.import_feed(feed(),'PoE 2','A','0_5',1000);new=e.library_additions({},r,'PoE 2','A');self.assertEqual(len(new),1);self.assertEqual(e.library_additions(new,r,'PoE 2','A'),{});self.assertNotIn('planner_cost',next(iter(new.values())))
    def test_authorization(self):self.assertRaises(ValueError,e.sync_feed,'https://example.test',None,'PoE 2','A','0_5')
    def test_local_sync(self):
        with tempfile.TemporaryDirectory() as d:
            f=feed();f['fetched']=time.time()-1;fetch=Mock(return_value=(f,{}));cache=dh.Cache(Path(d),fetch);r,status=e.sync_feed('http://localhost:8000/feed',cache,'PoE 2','A','0_5',True);self.assertEqual(len(r),1);e.sync_feed('http://localhost:8000/feed',cache,'PoE 2','A','0_5',True);self.assertEqual(fetch.call_count,1)
class Mechanics(unittest.TestCase):
    def test_groups(self):
        rows=[dict(name=n,group=g,points=p,fee=f,value=v) for n,g,p,f,v in [('A','x',2,0,10),('B','x',1,0,9),('C','',1,1,6)]]
        self.assertEqual(set(m.plan(rows,3,1)['selected']),{'A','C'});self.assertEqual(m.plan(rows,2,1)['selected'],['B','C'])
    def test_no_purchase(self):self.assertEqual(m.plan([dict(name='A',points=0,fee=3,value=1)],5,5)['selected'],[])
    def test_invalid(self):self.assertRaises(ValueError,m.plan,[dict(name='A',points=-1,fee=3,value=1)],5,5)
