import json,tempfile,unittest
from pathlib import Path
from test_leveling_loadout import XML
import web_profile as w

class WebProfile(unittest.TestCase):
    def test_summary(self):
        d=w.summary(XML,'PoE 2','Test',15);self.assertEqual(d['level'],15);self.assertEqual(d['next_gems'],['Fireball (gem lvl 7) + Support']);self.assertNotIn('raw_pob',d);self.assertNotIn('character',d);self.assertIn('Upgrade Wand',d['next_gear'][0]['label'])
    def test_export(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'summary.json';d=w.summary(XML,'PoE 2','Test',15);w.export(p,d);self.assertEqual(json.loads(p.read_text(encoding='utf-8')),d);self.assertRaises(FileExistsError,w.export,p,d)
    def test_scope(self):self.assertRaises(ValueError,w.summary,XML,'Other','Test',15)
