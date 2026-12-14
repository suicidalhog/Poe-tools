import unittest,json
from pathlib import Path
from check_release_gates import blockers,REQUIRED
class Gates(unittest.TestCase):
    def test_required_gates_are_preserved(self):
        d=json.loads(Path(__file__).with_name('RELEASE_GATES.json').read_text(encoding='utf-8'));self.assertEqual(d['target'],'1.0');self.assertTrue(all(k in d['gates'] and d['gates'][k]['acceptance'] for k in REQUIRED))
    def test_missing_or_empty_evidence_blocks(self):
        d={'schema_version':1,'target':'1.0','gates':{k:{'status':'VALIDATED','evidence':['real report']} for k in REQUIRED}}
        self.assertEqual(blockers(d),[]);d['gates'][REQUIRED[0]]['evidence']=[];del d['gates'][REQUIRED[1]];self.assertEqual(blockers(d),list(REQUIRED[:2]))
