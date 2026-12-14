import os, unittest, sys
from unittest.mock import patch
from types import SimpleNamespace
import coletar_validacao as cv

class ValidationRunner(unittest.TestCase):
    def test_no_private_stdout(self):
        with patch('coletar_validacao.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=b'Ran 42 tests in 1s\nC:/secret/private')):
            row=cv.check([],{},kind='unit');self.assertEqual(row['tests'],42);self.assertEqual(row['status'],'passed');self.assertNotIn('secret',str(row))
    def test_nonzero(self):
        with patch('coletar_validacao.subprocess.run',return_value=SimpleNamespace(returncode=1,stdout=b'private')):
            row=cv.check([],{});self.assertEqual(row['status'],'failed');self.assertNotIn('private',str(row))
    def test_timeout(self):
        import subprocess
        with patch('coletar_validacao.subprocess.run',side_effect=subprocess.TimeoutExpired('private',3)):
            self.assertEqual(cv.check([],{} )['status'],'timeout')
    def test_invalid_bench(self):
        with patch('coletar_validacao.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=b'{}')):
            self.assertEqual(cv.check([],{},kind='benchmark')['status'],'invalid_output')

    def test_isolated_profile_per_check(self):
        from pathlib import Path
        seen=[]
        def fake(args,env,*rest):
            p=Path(env['WRAECLAST_DATA_DIR']);self.assertEqual(str(p),env['LOCALAPPDATA']);self.assertTrue(p.is_dir());self.assertEqual(list(p.iterdir()),[]);self.assertEqual(env['WRAECLAST_OFFLINE'],'1');seen.append(p);(p/'fixture').write_text('test');return {'status':'passed'}
        with patch.dict(os.environ,{'WRAECLAST_DATA_DIR':'never-touch-this'}),patch.object(cv,'SMOKES',('one.py','two.py')),patch.object(cv,'check',side_effect=fake):cv.run_checks(True,True)
        self.assertEqual(len(seen),6);self.assertEqual(len(set(seen)),6);self.assertTrue(all(not p.exists() for p in seen))
