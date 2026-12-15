import tempfile, unittest, math, csv, os
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
import frametime as ft

class FrameTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/'capture.csv'
    def load(self,s,**kw):
        self.p.write_text(s,encoding='utf-8');return ft.analyze(self.p,**kw)
    def test_exact_intervals(self):
        r=self.load('frametime_ms\n'+ '10\n'*98+'20\n100\n',metric='generic',target=60)['streams'][0]
        self.assertAlmostEqual(r['interval_fps'],100000/1100);self.assertEqual(r['p95_ms'],10);self.assertEqual(r['p99_ms'],20);self.assertEqual(r['slowest_1pct_fps'],10);self.assertEqual(r['over_budget'],2);self.assertEqual(r['over_double_budget'],1)
    def test_separate_streams(self):
        s='Application,ProcessID,SwapChainAddress,MsBetweenPresents,MsBetweenDisplayChange\npoe.exe,1,0xa,10,20\npoe.exe,1,0xb,25,40\npoe.exe,2,0xa,50,60\nother.exe,1,0xa,5,5\n'
        r=self.load(s,metric='display',application='POE.EXE');self.assertEqual(r['filtered_out'],1);self.assertEqual([x['interval_fps'] for x in r['streams']],[50,25,1000/60]);self.assertIn('não equivale',ft.report(r))
    def test_case_bom(self):
        r=self.load('\ufeffApplication,ProcessID,SwapChainAddress,msBetweenPresents\na,1,0x1,10\n');self.assertEqual(r['streams'][0]['valid'],1)
    def test_missing_invalid(self):
        r=self.load('frametime_ms\n0\nNA\nNaN\ninf\n-1\n1e-320\n600001\n16\n',metric='generic')['streams'][0];self.assertEqual(r['valid'],1);self.assertEqual(r['invalid'],7)
    def test_invalid_only(self):
        with self.assertRaisesRegex(ValueError,'Nenhum'):self.load('frametime_ms\n0\n',metric='generic')
    def test_bad_header(self):
        for s in ('frametime_ms,FRAMETIME_MS\n10,10\n','fps\n60\n','frametime_ms,Application\n10,foo\n'):
            with self.subTest(s=s),self.assertRaises(ValueError):self.load(s,metric='generic')
    def test_missing_identity(self):
        with self.assertRaisesRegex(ValueError,'SwapChainAddress'):self.load('Application,MsBetweenPresents\na,16\n')
    def test_irregular(self):
        with self.assertRaises(ValueError):self.load('frametime_ms\n10,20\n',metric='generic')
        with self.assertRaises(csv.Error):self.load('frametime_ms\n"10\n20"\n',metric='generic')
    def test_limits(self):
        for field,limit in [('MAX_BYTES',12),('MAX_LINE',12),('MAX_ROWS',1)]:
            with self.subTest(field=field),patch.object(ft,field,limit),self.assertRaises(ValueError):self.load('frametime_ms\n10\n20\n',metric='generic')
        with patch.object(ft,'MAX_STREAMS',1),self.assertRaisesRegex(ValueError,'fluxos'):self.load('Application,ProcessID,SwapChainAddress,MsBetweenPresents\na,1,1,10\na,1,2,20\n')
    def test_cancel(self):
        with self.assertRaisesRegex(ValueError,'cancelada'):self.load('frametime_ms\n10\n',metric='generic',cancel=lambda:True)
    def test_mutated(self):
        self.p.write_text('frametime_ms\n10\n',encoding='utf-8');calls=[0]
        def mutate():
            calls[0]+=1
            if calls[0]==2:
                with self.p.open('a',encoding='utf-8') as f:f.write('20\n')
            return False
        with self.assertRaisesRegex(ValueError,'mudou'):ft.analyze(self.p,metric='generic',cancel=mutate)
    def test_invalid_target(self):
        for target in (0,math.inf,math.nan,True,1001):
            with self.subTest(target=target),self.assertRaises(ValueError):self.load('frametime_ms\n10\n',metric='generic',target=target)
    def test_budget_strict(self):
        r=self.load('frametime_ms\n20\n40\n41\n',metric='generic',target=50)['streams'][0];self.assertEqual(r['over_budget'],2);self.assertEqual(r['over_double_budget'],1)

    def test_descriptor_ids_differ_from_path_ids(self):
        original=os.fstat
        def different(fd):
            r=original(fd)
            return SimpleNamespace(st_dev=r.st_dev+100,st_ino=r.st_ino+100,st_size=r.st_size,st_mtime_ns=r.st_mtime_ns,st_ctime_ns=r.st_ctime_ns,st_mode=r.st_mode)
        with patch.object(ft.os,'fstat',side_effect=different):
            self.assertEqual(self.load('frametime_ms\n10\n',metric='generic')['streams'][0]['valid'],1)
    @unittest.skipIf(os.name=='nt','POSIX permits replacement of open files')
    def test_replaced_path(self):
        self.p.write_text('frametime_ms\n10\n',encoding='utf-8'); other=self.p.with_name('other.csv');other.write_text('frametime_ms\n20\n',encoding='utf-8');calls=[0]
        def replace():
            calls[0]+=1
            if calls[0]==2:other.replace(self.p)
            return False
        with self.assertRaisesRegex(ValueError,'mudou'):ft.analyze(self.p,metric='generic',cancel=replace)
