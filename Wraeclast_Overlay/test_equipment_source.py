import tempfile, unittest, zipfile, json, os
from pathlib import Path
from unittest.mock import patch
import equipment_source as es, craft_intelligence as ci, datahub as dh
from test_craft_pool import mod

class EquipmentSourceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name);self.path=self.d/'pair.zip';self.cache=dh.Cache(self.d/'cache');self.rev='a'*40
        self.data={'bases':{'B':dict(name='Iron Ring',item_class='Ring',domain='item',release_state='released',tags=['ring'],implicits=[])},'mods':{'x':mod('prefix','x'),'y':mod('suffix','y'),'special':{'domain':'monster'}}}
    def create(self,**kwargs):return es.create(**(dict(path=self.path,game='PoE 2',patch='0_4',revision=self.rev,data=self.data,origin='local-declared',confirmed=True)|kwargs))
    def test_roundtrip(self):
        m=self.create();self.assertEqual(es.inspect(self.path,'PoE 2','0_4')[1],self.data);self.assertEqual(m['counts'],dict(ordinary_bases=1,ordinary_mods=2));self.assertIn('/poe2/'+self.rev+'/data/',m['catalogs']['mods']['url'])
    def test_select_isolation(self):
        self.create();es.select(self.cache,self.path,'PoE 2',True);d,m=ci.catalogs(self.cache,'PoE 2','0_4');self.assertEqual(d,self.data);self.assertIn('0_4',ci.catalog_label(m));self.assertFalse(self.cache.folder.exists())
        with self.assertRaises(ValueError):ci.catalogs(self.cache,'PoE 1')
        with self.assertRaises(ValueError):ci.catalogs(self.cache,'PoE 2','0_5')
        es.clear(self.cache,'PoE 2');self.assertEqual(self.cache.equipment_revision,2)
        with self.assertRaises(ValueError):ci.catalogs(self.cache,'PoE 2')
    def test_no_fallback_changed(self):
        self.create();es.select(self.cache,self.path,'PoE 2',True);self.path.unlink();self.create(revision='b'*40)
        with self.assertRaisesRegex(ValueError,'alterado'):ci.catalogs(self.cache,'PoE 2')
    def test_corrupt(self):
        self.create();with_zip=zipfile.ZipFile(self.path);records={n:with_zip.read(n) for n in with_zip.namelist()};with_zip.close();records['mods.json']=b'{}'
        with zipfile.ZipFile(self.path,'w') as z:
            for k,v in records.items():z.writestr(k,v)
        with self.assertRaises(ValueError):es.inspect(self.path)
    def test_missing_implicit(self):
        self.data['bases']['B']['implicits']=['missing']
        with self.assertRaisesRegex(ValueError,'Implicit'):self.create()
        self.assertFalse(self.path.exists())
    def test_malformed_weight(self):
        self.data['mods']['y']['spawn_weights'].append({'tag':'default','weight':-1})
        with self.assertRaises(ValueError):self.create()
    def test_special_preserved(self):
        self.data['mods']['ess']=mod('suffix','ess',essence=True);self.create();self.assertEqual(es.inspect(self.path)[1],self.data)
    def test_fetch_same_commit_and_no_partial(self):
        calls=[]
        def transport(url):
            calls.append(url);return (self.data['bases' if 'base_items' in url else 'mods'],{})
        with patch.dict(os.environ,{'WRAECLAST_OFFLINE':'0'}):
            m=es.fetch(self.path,'PoE 1','3_28',self.rev,True,transport);self.assertEqual(set(calls),set(es.urls('PoE 1',self.rev).values()));self.assertEqual(m['origin'],'download')
            def fail(url):
                if 'mods' in url:raise OSError('fixture')
                return self.data['bases'],{}
            path=self.d/'partial.zip'
            with self.assertRaises(OSError):es.fetch(path,'PoE 1','3_28',self.rev,True,fail)
            self.assertFalse(path.exists())
    def test_confirmation_and_offline(self):
        with self.assertRaises(ValueError):self.create(confirmed=False)
        with patch.dict(os.environ,{'WRAECLAST_OFFLINE':'1'}):
            with self.assertRaises(ValueError):es.fetch(self.path,'PoE 2','0_4',self.rev,True,lambda u:self.fail())
        with self.assertRaises(ValueError):es.urls('PoE 2','main')
    def test_wrong_game_selection(self):
        self.create()
        with self.assertRaises(ValueError):es.select(self.cache,self.path,'PoE 1',True)
        self.assertFalse(hasattr(self.cache,'equipment_selection'))
    def test_legacy_export_refused(self):
        import catalog_bundle as cb
        self.create();es.select(self.cache,self.path,'PoE 2',True)
        with self.assertRaises(ValueError):cb.export_bundle(self.cache,'PoE 2',self.d/'other.zip')
    def test_confirmation_identity(self):
        self.create()
        with self.assertRaisesRegex(ValueError,'durante a confirmação'):es.select(self.cache,self.path,'PoE 2',True,'f'*64)
        self.assertFalse(hasattr(self.cache,'equipment_selection'))
