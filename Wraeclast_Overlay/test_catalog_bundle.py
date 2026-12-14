import unittest, tempfile, time, zipfile, json
from pathlib import Path
import datahub as dh
import craft_intelligence as ci
import catalog_bundle as cb

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.cache=dh.Cache(self.root/'source');self.stamp=time.time()-12345;self.data={'bases':{'B':{'name':'Ring'}},'mods':{'M':{'name':'Life'}}}
        for k,v in self.data.items():
            u=dh.catalog('PoE 2')[k];self.cache.write(u,{'url':u,'checked':time.time(),'fetched':self.stamp,'kind':k,'data':v,'secret_extra':'do not copy'})
        self.path=self.root/'catalog.zip'
    def export(self):return cb.export_bundle(self.cache,'PoE 2',self.path)
    def test_roundtrip_preserves_age_and_scope(self):
        m=self.export();dst=self.root/'dest';cb.import_bundle(self.path,dst);data,meta=ci.catalogs(dh.Cache(dst),'PoE 2')
        self.assertEqual(data,self.data);self.assertEqual(meta['mods']['fetched'],self.stamp);self.assertEqual(m['catalogs']['mods']['sha256'],meta['mods']['sha256'])
        with self.assertRaises(ValueError):ci.catalogs(dh.Cache(dst),'PoE 1')
        with zipfile.ZipFile(self.path) as z:self.assertNotIn(b'do not copy',z.read('manifest.json'))
    def test_no_overwrite(self):
        self.export()
        with self.assertRaises(FileExistsError):self.export()
        with self.assertRaises(ValueError):cb.import_bundle(self.path,self.cache.folder)
    def test_corrupt_payload(self):
        self.export()
        with zipfile.ZipFile(self.path) as z:records={n:z.read(n) for n in z.namelist()}
        records['mods.json']=b'{}'
        with zipfile.ZipFile(self.path,'w') as z:
            for n,v in records.items():z.writestr(n,v)
        with self.assertRaises(ValueError):cb.import_bundle(self.path,self.root/'dest')
        self.assertFalse((self.root/'dest').exists())
    def test_extra_entries_rejected(self):
        self.export()
        with zipfile.ZipFile(self.path,'a') as z:z.writestr('../profile.json','{}')
        with self.assertRaises(ValueError):cb.inspect_bundle(self.path)
    def test_scope_mismatch(self):
        self.export()
        with zipfile.ZipFile(self.path) as z:records={n:z.read(n) for n in z.namelist()}
        m=json.loads(records['manifest.json']);m['game']='PoE 1';records['manifest.json']=json.dumps(m)
        with zipfile.ZipFile(self.path,'w') as z:
            for n,v in records.items():z.writestr(n,v)
        with self.assertRaises(ValueError):cb.inspect_bundle(self.path)

if __name__=='__main__':unittest.main()
