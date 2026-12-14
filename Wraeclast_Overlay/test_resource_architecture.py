import gzip, hashlib, json, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import datahub, json_stream, task_gate, performance

class Streaming(unittest.TestCase):
    def test_equivalent_formats(self):
        doc={'é':{'b':[{'z':'\\\n雪','a':1.25},False,None], 'a':{'x':-3}}, 'a':[{'zz':True,'aa':0.0}], 'empty':{}, 'large':'x'*90000}
        for sort in (False,True):
            expected=json.dumps(doc,ensure_ascii=False,sort_keys=sort,separators=(',',':'),allow_nan=False).encode()
            self.assertEqual(b''.join(json_stream.chunks(doc,sort_keys=sort)),expected)
        self.assertEqual(json_stream.digest(doc),(hashlib.sha256(expected).hexdigest(),len(expected)))
    def test_non_string_keys_fallback(self):
        value={'a':{1:'a',2:'b'}}
        self.assertEqual(b''.join(json_stream.chunks(value)),json.dumps(value,ensure_ascii=False,separators=(',',':')).encode())
    def test_invalid_and_limit(self):
        with self.assertRaises(ValueError):list(json_stream.chunks({'a':float('nan')}))
        with self.assertRaises(ValueError):json_stream.digest({'x':'1234'},limit=2)
    def test_stream_cache_compatible(self):
        with tempfile.TemporaryDirectory() as d:
            cache=datahub.Cache(d);url='https://example.test/data';obj={'url':url,'checked':1,'data':{'é':{'name':'a'*70000}}}
            cache.write(url,obj)
            self.assertEqual(cache.read(url),obj)
            self.assertEqual(gzip.decompress(cache.path(url).read_bytes()),json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode())
    def test_invalid_write_preserves_old(self):
        with tempfile.TemporaryDirectory() as d:
            cache=datahub.Cache(d);url='https://example.test/data';obj={'url':url,'checked':1,'data':{'x':1}}
            cache.write(url,obj);original=cache.path(url).read_bytes()
            with self.assertRaises(ValueError):cache.write(url,{**obj,'data':{'x':float('nan')}})
            self.assertEqual(cache.path(url).read_bytes(),original);self.assertEqual(len(list(Path(d).iterdir())),1)
    def test_disk_failure_preserves_old(self):
        with tempfile.TemporaryDirectory() as d:
            cache=datahub.Cache(d);url='https://example.test/data';obj={'url':url,'checked':1,'data':{'x':1}}
            cache.write(url,obj)
            with patch('datahub.os.replace',side_effect=OSError('full')):
                with self.assertRaises(OSError):cache.write(url,{**obj,'checked':2})
            self.assertEqual(cache.read(url),obj);self.assertEqual(len(list(Path(d).iterdir())),1)
    def test_old_gzip_read(self):
        with tempfile.TemporaryDirectory() as d:
            cache=datahub.Cache(d);url='https://example.test/data';obj={'url':url,'checked':1,'data':{'x':1}}
            cache.path(url).write_bytes(gzip.compress(json.dumps(obj).encode()))
            self.assertEqual(cache.read(url),obj)

class Workers(unittest.TestCase):
    def test_no_queue(self):
        gate=task_gate.TaskGate();release=threading.Event();t=gate.start('A',lambda:release.wait(3))
        try:
            self.assertFalse(gate.available());self.assertEqual(gate.snapshot()['active'],'A')
            with self.assertRaises(ValueError):gate.start('B',lambda:self.fail('must not run'))
            with self.assertRaises(ValueError):gate.require()
        finally:release.set();t.join(3)
        self.assertTrue(gate.available());self.assertEqual(gate.snapshot()['rejected'],2)
        gate.start('C',lambda:None).join(3);self.assertEqual(gate.snapshot()['started'],2)
    def test_worker_exception_releases(self):
        gate=task_gate.TaskGate()
        def fail():raise RuntimeError('fixture')
        with patch('threading.excepthook') as hook:
            gate.start('A',fail).join(3);hook.assert_called_once()
        self.assertTrue(gate.available())
    def test_thread_start_failure(self):
        gate=task_gate.TaskGate()
        with patch('threading.Thread.start',side_effect=RuntimeError('fixture')):
            with self.assertRaises(RuntimeError):gate.start('A',lambda:None)
        self.assertTrue(gate.available());self.assertEqual(gate.snapshot()['started'],0)
    def test_gaming_policy_not_persistent(self):
        self.assertFalse(performance.GAMING_POLICY.motion);self.assertGreater(performance.GAMING_POLICY.idle_poll,performance.POLICIES['Econômico'].idle_poll)
        self.assertEqual(performance.preferences({'mode':'Gaming'})['mode'],'Equilibrado')
