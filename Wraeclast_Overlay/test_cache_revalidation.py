"""Disk-light HTTP revalidation and recovery, no network."""
import json, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
import datahub as dh

URL='https://example.test/tree'
TREE={'nodes':{'1':{'name':'Vida','stats':['+10 maximum Life']}}}

class Revalidation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.cache=dh.Cache(self.tmp.name,self.fetch)
        self.original={'url':URL,'kind':'tree','schema_version':1,'checked':1,'fetched':1,'etag':'"fixture"','data':TREE}
        self.cache.write(URL,self.original)
        self.path=self.cache.path(URL);self.side=self.cache._sidecar(self.path)
    def fetch(self,url,h):
        self.assertEqual(h.get('If-None-Match'),'"fixture"')
        raise HTTPError(url,304,'not modified',{},None)
    def refresh(self):return self.cache.get(URL,'tree',0)
    def test_no_payload_rewrite_and_persistent_checked(self):
        old=self.path.read_bytes();stat=self.path.stat()
        with patch.object(self.cache,'write',side_effect=AssertionError('payload rewrite')):
            row,status=self.refresh()
        self.assertEqual(status,'revalidado (304)');self.assertEqual(row['fetched'],1)
        self.assertEqual(self.path.read_bytes(),old);self.assertEqual(self.path.stat().st_mtime_ns,stat.st_mtime_ns)
        self.assertLess(self.side.stat().st_size,1024)
        self.assertEqual(dh.Cache(self.tmp.name).read(URL)['checked'],row['checked'])
        self.assertEqual(dh.Cache(self.tmp.name,lambda *a:self.fail('network')).get(URL,'tree',60)[1],'cache; origem antiga')
    def test_payload_replacement_invalidates_sidecar(self):
        self.refresh();saved=self.side.read_bytes()
        replacement={**self.original,'data':{'nodes':{'2':{'name':'Mana'}}},'checked':2,'fetched':2}
        self.cache.write(URL,replacement);self.assertFalse(self.side.exists())
        self.side.write_bytes(saved)
        self.assertEqual(self.cache.read(URL),replacement)
    def test_corrupt_and_oversized_sidecar(self):
        self.refresh();good=json.loads(self.side.read_text(encoding='utf-8'))
        for raw in (b'not json',b'0'*1025,json.dumps({**good,'checked':True}).encode(),json.dumps({**good,'checked':time.time()+3600}).encode(),json.dumps({**good,'checked':0}).encode()):
            self.side.write_bytes(raw);self.assertEqual(self.cache.read(URL),self.original)
    def test_metadata_failure_keeps_original_and_backoff(self):
        with patch('datahub.storage.atomic_bytes',side_effect=OSError('disk full')):
            row,status=self.refresh()
        self.assertEqual(row,self.original);self.assertIn('falha',status);self.assertEqual(self.cache.read(URL),self.original)
        self.assertIn('pausa',self.refresh()[1]);self.assertFalse(self.side.exists())
    def test_304_without_validator_is_not_fresh(self):
        self.cache.write(URL,{**self.original,'etag':''})
        self.cache.fetch=lambda u,h: (_ for _ in ()).throw(HTTPError(u,304,'invalid',{},None))
        row,status=self.refresh();self.assertEqual(row['checked'],1);self.assertIn('cache antigo',status);self.assertFalse(self.side.exists())
    def test_external_replacement_during_fetch(self):
        replacement={**self.original,'checked':2,'fetched':2,'data':{'nodes':{'2':{'name':'Mana'}}}}
        def fetch(u,h):
            dh.Cache(self.tmp.name).write(u,replacement)
            raise HTTPError(u,304,'not modified',{},None)
        self.cache.fetch=fetch;row,status=self.refresh()
        self.assertEqual(row['checked'],1);self.assertIn('falha',status);self.assertEqual(self.cache.read(URL),replacement)
    def test_orphan_sidecar_cleanup(self):
        self.refresh();self.path.unlink()
        u='https://example.test/other';self.cache.write(u,{**self.original,'url':u})
        self.assertFalse(self.side.exists())
    def test_prune_failure_does_not_hide_committed_payload(self):
        with patch.object(Path,'glob',side_effect=PermissionError('maintenance denied')):
            self.cache.write(URL,{**self.original,'checked':2})
        self.assertEqual(self.cache.read(URL)['checked'],2)

if __name__=='__main__':unittest.main()
