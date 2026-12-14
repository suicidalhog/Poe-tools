import tempfile,time,unittest
from pathlib import Path
from resource_monitor import snapshot,delta,report
from bounded_cache import BranchCache
from demand_poll import DemandPoll
class FakeWidget:
    def __init__(self):self.jobs={};self.counter=0
    def bind(self,*args,**kwargs):pass
    def after(self,ms,fn):self.counter+=1;self.jobs[self.counter]=fn;return self.counter
    def after_cancel(self,key):del self.jobs[key]
    def tick(self):_,fn=self.jobs.popitem();fn()
class ResourceTests(unittest.TestCase):
    def test_live_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            a=snapshot(d)
            # Windows/Python 3.11 may report identical monotonic timestamps for back-to-back snapshots.
            time.sleep(0.05)
            b=snapshot(d)
            self.assertGreater(b['wall'],a['wall'])
            self.assertGreater(a['total'],0)
            self.assertGreaterEqual(delta(a,b)['cpu_percent'],0)
    def test_missing(self):
        a={'wall':1,'cpu':2,'rss':None,'io':None,'free':None,'total':None,'platform':'other'};b=a|{'wall':3,'cpu':3}
        x=delta(a,b);self.assertEqual(x['cpu_percent'],50);self.assertIsNone(x['io']);self.assertIn('indisponível',report(x));self.assertIn('GPU',report(x))
    def test_io(self):
        a={'wall':1,'cpu':2,'rss':1,'io':(10,20),'free':1,'total':2,'platform':'linux'};b=a|{'wall':2,'cpu':2,'io':(20,25)}
        self.assertEqual(delta(a,b)['io'],(10,5));self.assertIsNone(delta(a,b|{'io':(0,0)})['io'])
        with self.assertRaises(ValueError):delta(a,a)
    def test_cache_lru(self):
        c=BranchCache(2,4);c.put('a',(1,2));c.put('b',(3,));self.assertEqual(c.get('a'),(1,2));c.put('c',(4,5));self.assertIsNone(c.get('b'));self.assertEqual(c.weight,4);c.clear();self.assertEqual(c.weight,0)
    def test_cache_oversized(self):
        c=BranchCache(2,3);c.put('a',());self.assertEqual(c.get('a'),());c.put('a',(1,2,3,4));self.assertIsNone(c.get('a'));self.assertEqual(c.weight,0)
    def test_demand_poll(self):
        w=FakeWidget();active=[False];calls=[]
        def cb():calls.append(1);active[0]=False
        p=DemandPoll(w,cb,lambda:active[0]);p.start();self.assertFalse(w.jobs);active[0]=True;p.start();p.start();self.assertEqual(len(w.jobs),1);w.tick();self.assertEqual(calls,[1]);self.assertFalse(w.jobs)
        active[0]=True;p.start();p.close();p.start();self.assertFalse(w.jobs)
    def test_poll_active(self):
        w=FakeWidget();p=DemandPoll(w,lambda:None,lambda:True);p.start();w.tick();self.assertEqual(len(w.jobs),1);p.close();self.assertFalse(w.jobs)
