import tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from urllib.error import HTTPError
import datahub as dh
from catalog_search_cache import SearchMemo

URL='https://example.test/mods'
DATA={'1':{'name':'Vida','stats':['+10 Life']},'2':{'name':'Mana','stats':['+10 Mana']}}

class CatalogSearchTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.c=dh.Cache(d.name,lambda *args:self.fail('no network'))
        self.row={'schema_version':1,'kind':'mods','url':URL,'checked':1,'fetched':1,'etag':'tag','data':DATA}
        self.c.write(URL,self.row)
    def search(self,q='life',kind='mods',limit=35):return self.c.search_local(URL,kind,q,limit)
    def test_repeat_avoids_decompress_and_matches_original(self):
        result=self.search();self.assertEqual(result,(1,tuple(dh.search_records('mods',DATA,'life'))))
        with patch.object(self.c,'_read_entry',side_effect=AssertionError('decompress')):
            self.assertEqual(self.search(' LIFE '),result)
    def test_empty_results_cached(self):
        self.assertEqual(self.search('unknown'),(1,()))
        with patch.object(self.c,'_read_entry',side_effect=AssertionError('decompress')):self.assertEqual(self.search('unknown'),(1,()))
    def test_new_query_and_limit_are_distinct(self):
        self.assertNotEqual(self.search('mana'),self.search('life'))
        self.assertEqual(len(self.search('10',limit=1)[1]),1);self.assertEqual(len(self.search('10',limit=2)[1]),2)
    def test_external_replacement(self):
        self.search();dh.Cache(self.c.folder).write(URL,{**self.row,'fetched':2,'data':{'3':{'name':'Life new'}}})
        self.assertEqual(self.search()[0],2);self.assertEqual(self.search()[1][0][0],'3')
    def test_deletion_and_corruption(self):
        self.search();p=self.c.path(URL);p.unlink();self.assertIsNone(self.search());self.assertFalse(self.c.search_memo.entries)
        self.c.write(URL,self.row);self.search();p.write_bytes(b'bad gzip');self.assertIsNone(self.search())
    def test_internal_write_invalidates(self):
        self.search();self.c.write(URL,self.row);self.assertFalse(self.c.search_memo.entries)
    def test_304_does_not_invalidate_origin(self):
        original=self.search();self.c.fetch=lambda u,h:(_ for _ in ()).throw(HTTPError(u,304,'not modified',{},None))
        self.assertEqual(self.c.get(URL,'mods',0)[1],'revalidado (304)')
        with patch.object(self.c,'_read_entry',side_effect=AssertionError('decompress')):self.assertEqual(self.search(),original)
    def test_wrong_kind_schema_and_limits(self):
        self.assertIsNone(self.search(kind='gems'))
        self.c.write(URL,{**self.row,'schema_version':2});self.assertIsNone(self.search())
        for q,limit in [('x'*513,35),(' ',35),('x',36),('x',True)]:
            with self.assertRaises(ValueError):self.search(q,limit=limit)
    def test_changed_during_lookup(self):
        self.search();p=self.c.path(URL);real=dh.storage.file_signature;calls=0
        def change(path):
            nonlocal calls
            calls+=1
            if calls==2:p.unlink()
            return real(path)
        with patch('datahub.storage.file_signature',side_effect=change):self.assertIsNone(self.search())
    def test_lru_and_budget(self):
        m=SearchMemo(max_entries=2,max_bytes=4096);sig=(1,2,3,4,5)
        for q in ('a','b'):m.put((URL,'mods',q,1),sig,(1,(('x','n','v'),)))
        self.assertIsNotNone(m.get((URL,'mods','a',1),sig))
        m.put((URL,'mods','c',1),sig,(1,()))
        self.assertIsNone(m.get((URL,'mods','b',1),sig));self.assertLessEqual(m.bytes,4096)
        m.put((URL,'mods','huge',1),sig,(1,(('x','n','z'*10000),)));self.assertEqual(len(m.entries),2)
        m.invalidate(URL);self.assertEqual(m.bytes,0)

if __name__=='__main__':unittest.main()
