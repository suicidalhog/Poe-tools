import unittest,json,threading,time,sys,tempfile
from pathlib import Path
from test_build_variants import generate
import batch_engine as b

class Batch(unittest.TestCase):
    def fake(self,fail=False):
        calls=[]
        def run(args,timeout):
            calls.append(args)
            if args==['--version']:return 'test engine 1'
            if '--help' in args:return '--offline --json --slot --target'
            if 'load' in args:return '{"ok":true}'
            if fail and sum('stats' in x and '--help' not in x for x in calls)>1:return '{}'
            return json.dumps({'FullDPS':len(calls)*10,'TotalEHP':100})
        return run,calls
    def test_batch(self):
        run,calls=self.fake();r=b.evaluate('PoE 2',generate(),run,True);self.assertTrue(r['complete']);self.assertEqual([x['pareto'] for x in r['results']],[False,False,True]);slots=[a[a.index('--slot')+1] for a in calls if 'load' in a and '--slot' in a];self.assertEqual(len(set(slots)),3)
    def test_partial(self):
        run,_=self.fake(True);r=b.evaluate('PoE 2',generate(),run,True);self.assertFalse(r['complete']);self.assertIsNone(r['results'][0]['pareto']);self.assertEqual(r['pending'],2)
    def test_poe1(self):
        run,_=self.fake();self.assertTrue(b.evaluate('PoE 1',generate(),run,True)['complete'])
    def test_mutated(self):
        rows=generate();rows[0]['raw_pob']+=' ';run,calls=self.fake();rows[0]['hash']='bad';self.assertRaises(ValueError,b.evaluate,'PoE 2',rows,run,True);self.assertFalse(calls)
    def test_duplicate(self):
        rows=generate();run,_=self.fake();self.assertRaises(ValueError,b.evaluate,'PoE 2',[rows[0],rows[0]],run,True)
    def test_confirm(self):self.assertRaises(ValueError,b.evaluate,'PoE 2',generate(),self.fake()[0])
    def test_runner(self):
        with tempfile.TemporaryDirectory() as d:
            c=threading.Event();s=threading.Event();run=b.runner([sys.executable,'-c','print("ok")'],d,c,s,time.monotonic()+10);self.assertEqual(run([]).strip(),'ok');c.set();self.assertRaises(ValueError,run,[])
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            run=b.runner([sys.executable,'-c','import time;time.sleep(20)'],d,threading.Event(),threading.Event(),time.monotonic()+2);self.assertRaises(ValueError,run,[],.1)
