import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
import datahub as dh
import validar_ambiente as va
from check_release_gates import REQUIRED
class Validation(unittest.TestCase):
    def test_no_cache_no_fake_results(self):
        with tempfile.TemporaryDirectory() as d,patch('brain_bridge.discover',side_effect=ValueError('private local path')):
            r=va.report(dh.Cache(d));self.assertEqual(r['release_blockers'],list(REQUIRED));self.assertIsNone(r['games']['PoE 2']['scenario']);self.assertNotIn(d,json.dumps(r));self.assertNotIn('private local path',json.dumps(r))
    def test_only_public_sources(self):
        with tempfile.TemporaryDirectory() as d,patch('brain_bridge.discover',side_effect=ValueError()):
            cache=dh.Cache(d);r=va.report(cache);self.assertEqual(r['games']['PoE 1']['catalogs']['bases']['source'],dh.catalog('PoE 1')['bases']);self.assertEqual(r['games']['PoE 2']['catalogs']['bases']['status'],'sem cache')
