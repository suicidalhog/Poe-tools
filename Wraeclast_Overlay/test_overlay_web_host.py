import io,json,unittest
from unittest.mock import Mock,patch
from test_leveling_loadout import XML
from web_profile import summary
from overlay_web_host import encode_snapshot,render,read_snapshot,run,MAX_BYTES
from compact_overlay_ui import summary_text

class OverlayHost(unittest.TestCase):
    def doc(self):return summary(XML,'PoE 2','Test',15)
    def test_roundtrip(self):self.assertEqual(read_snapshot(io.BytesIO(encode_snapshot(self.doc()))),self.doc())
    def test_empty(self):self.assertIsNone(read_snapshot(io.BytesIO(b'null')));self.assertIn('Nenhum PoB',summary_text(None))
    def test_invalid(self):
        for v in [b'{}',b'[]',b'not json',b' '* (MAX_BYTES+1)]:
            with self.subTest(v=v[:10]),self.assertRaises(ValueError):read_snapshot(io.BytesIO(v))
    def test_large(self):
        with self.assertRaises(ValueError):encode_snapshot({'s':'x'*MAX_BYTES})
    def test_html_escaping(self):
        d=self.doc();d['league']='</script><script>alert(1)</script>'
        p=render(d);self.assertNotIn(d['league'],p);self.assertIn('\\u003c/script\\u003e',p);self.assertIn("connect-src 'none'",p);self.assertIn('overlaySnapshot',p)
    def test_window_contract(self):
        for platform,gui in [('win32','edgechromium'),('linux','gtk')]:
            fake=Mock()
            with patch('overlay_web_host.sys.platform',platform):run(self.doc(),fake)
            kw=fake.create_window.call_args.kwargs;self.assertTrue(kw['on_top']);self.assertNotIn('js_api',kw);self.assertNotIn('url',kw)
            fake.start.assert_called_once_with(gui=gui,debug=False,http_server=False,private_mode=True)
    def test_summary_text(self):
        t=summary_text(self.doc());self.assertIn('Upgrade Wand',t);self.assertIn('Fireball',t);self.assertIn('não recalculadas',t)
