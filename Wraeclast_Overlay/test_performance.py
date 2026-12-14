import json,tempfile,unittest,socket,time
from pathlib import Path
from unittest.mock import patch,Mock
from urllib.error import URLError,HTTPError
import storage,performance as perf,datahub

class Preferences(unittest.TestCase):
    def test_invalid_values(self):
        self.assertEqual(perf.preferences({'mode':[], 'palette':{}, 'font':True,'pin':'false','motion':0}),perf.DEFAULT)
    def test_policy(self):
        self.assertFalse(perf.animate({'mode':'Econômico','motion':True}))
        self.assertFalse(perf.animate({'mode':'Responsivo','motion':False}))
        self.assertGreater(perf.policy({'mode':'Econômico'}).idle_poll,perf.policy({'mode':'Responsivo'}).idle_poll)

class Writer(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)/'profiles.json';self.db={'profiles':{json.dumps(['PoE 2','Standard','A']):{'notes':'abc'}}}
    def writer(self):return storage.ProfileWriter(self.p,self.db,storage.file_signature(self.p))
    def test_no_reparse_or_write_unchanged(self):
        storage.save(self.p,self.db);w=self.writer()
        with patch('storage.read_db',side_effect=AssertionError('reparse')),patch('storage.atomic_bytes',side_effect=AssertionError('write')),patch.object(w,'encode',side_effect=AssertionError('serialize')):
            self.assertFalse(w.save(self.db));self.assertEqual(w.skips,1)
    def test_first_save_and_backup(self):
        w=self.writer();self.assertTrue(w.save(self.db));old=self.p.read_bytes();self.db['appearance']=perf.DEFAULT
        self.assertTrue(w.save(self.db));self.assertEqual(self.p.with_suffix('.bak').read_bytes(),old);self.assertEqual(storage.read_db(self.p),self.db);self.assertEqual(w.writes,2)
    def test_external_changes(self):
        storage.save(self.p,self.db);w=self.writer();self.p.write_text('external')
        with self.assertRaises(ValueError):w.save(self.db)
        self.assertEqual(self.p.read_text(),'external')
    def test_external_creation(self):
        w=self.writer();self.p.write_text('external')
        with self.assertRaises(ValueError):w.save(self.db)
    def test_failed_save_retry(self):
        w=self.writer()
        with patch('storage.atomic_bytes',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):w.save(self.db)
        self.assertTrue(w.save(self.db));self.assertFalse(w.save(self.db))
    def test_nested_mutation_detected(self):
        w=self.writer();w.save(self.db);next(iter(self.db['profiles'].values()))['notes']='changed';self.assertTrue(w.save(self.db));self.assertEqual(storage.read_db(self.p),self.db)

class DnsCircuit(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.fetch=Mock(side_effect=URLError(socket.gaierror('offline')));self.c=datahub.Cache(d.name,self.fetch)
    def test_host_scope(self):
        self.assertIn('DNS',self.c.get('https://a.example/1','bases',0)[1]);self.assertIn('pausa DNS',self.c.get('https://a.example/2','mods',0)[1]);self.assertEqual(self.fetch.call_count,1)
        self.c.get('https://b.example/1','bases',0);self.assertEqual(self.fetch.call_count,2)
    def test_cache_preserved_and_retry(self):
        u='https://a.example/2';self.fetch.side_effect=None;self.fetch.return_value=({'X':{}},{})
        self.c.get(u,'mods',0);self.fetch.side_effect=URLError(socket.gaierror('offline'));self.c.get('https://a.example/1','bases',0)
        v,s=self.c.get(u,'mods',0);self.assertEqual(v['data'],{'X':{}});self.assertIn('pausa DNS',s)
        self.c.dns_pause['a.example']=time.time()-1;self.fetch.side_effect=None;self.assertIsNotNone(self.c.get(u,'mods',0)[0]);self.assertNotIn('a.example',self.c.dns_pause)
    def test_explicit_dns_retry_preserves_http_backoff(self):
        self.c.get('https://a.example/1','bases',0);self.c.fail['https://b.example/1']=time.time()+200
        self.c.reset_dns();self.assertFalse(self.c.dns_pause);self.assertIn('https://b.example/1',self.c.fail)
        self.c.get('https://a.example/1','bases',0);self.assertEqual(self.fetch.call_count,2)
    def test_http_not_host_circuit(self):
        self.fetch.side_effect=HTTPError('https://a.example/1',429,'rate',{},None);self.c.get('https://a.example/1','bases',0);self.c.get('https://a.example/2','mods',0);self.assertEqual(self.fetch.call_count,2)

if __name__=='__main__':unittest.main()
