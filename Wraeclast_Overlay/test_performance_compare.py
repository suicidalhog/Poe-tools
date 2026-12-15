import unittest, tempfile
from pathlib import Path
import performance_compare as pc
import frametime as ft

class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.a=Path(tmp.name)/'before.csv';self.b=Path(tmp.name)/'after.csv'
        self.a.write_text('frametime_ms\n'+'20\n'*100,encoding='utf-8');self.b.write_text('frametime_ms\n'+'10\n'*100,encoding='utf-8')
    def test_known_delta(self):
        r=pc.analyze_pair(self.a,self.b,'generic',60);self.assertEqual(r['changes']['interval_fps']['percent'],100);self.assertEqual(r['changes']['p99_ms']['percent'],-50);self.assertEqual(r['changes']['over_budget']['pp'],-100);self.assertFalse(r['warnings']);self.assertIn('não provam causalidade',pc.report(r))
    def test_same_file(self):
        with self.assertRaisesRegex(ValueError,'distintos'):pc.analyze_pair(self.a,self.a,'generic')
    def test_mismatch(self):
        a=ft.analyze(self.a,'generic',60);b=ft.analyze(self.b,'generic',30)
        with self.assertRaisesRegex(ValueError,'mesma métrica'):pc.compare(a,b)
    def test_ambiguous(self):
        a=ft.analyze(self.a,'generic');b=ft.analyze(self.b,'generic');b['streams'].append(dict(b['streams'][0]))
        with self.assertRaisesRegex(ValueError,'exatamente um'):pc.compare(a,b)
    def test_different_application(self):
        a=ft.analyze(self.a,'generic');b=ft.analyze(self.b,'generic');b['streams'][0]['application']='other'
        with self.assertRaisesRegex(ValueError,'executável'):pc.compare(a,b)
    def test_quality(self):
        self.b.write_text('frametime_ms\n10\nNA\n',encoding='utf-8');r=pc.analyze_pair(self.a,self.b,'generic');self.assertEqual(len(r['warnings']),3)
    def test_cancel(self):
        with self.assertRaisesRegex(ValueError,'cancelada'):pc.analyze_pair(self.a,self.b,'generic',cancel=lambda:True)
    def test_zero_change(self):
        self.b.write_bytes(self.a.read_bytes());r=pc.analyze_pair(self.a,self.b,'generic');self.assertTrue(all(v.get('percent',v.get('pp'))==0 for v in r['changes'].values()))
