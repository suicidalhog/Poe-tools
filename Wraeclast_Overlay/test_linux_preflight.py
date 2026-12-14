import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import linux_preflight as lp

class LinuxPreflightTests(unittest.TestCase):
    def test_headless_does_not_create_data(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'new'
            r=lp.inspect(True,{'WRAECLAST_DATA_DIR':str(target)})
            self.assertTrue(r['ok']); self.assertIsNone(r['tk_window']); self.assertFalse(target.exists())
    def test_missing_display(self):
        r=lp.inspect(False,{})
        self.assertFalse(r['ok']);self.assertFalse(r['display_configured'])
    def test_relative_data(self):
        self.assertFalse(lp.inspect(True,{'WRAECLAST_DATA_DIR':'relative'})['ok'])
    def test_existing_file_is_not_data_directory(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'file';p.touch()
            self.assertFalse(lp.inspect(True,{'WRAECLAST_DATA_DIR':str(p)})['ok'])
    def test_wayland_warning(self):
        desktop_info=lp.platform_support.desktop_info
        with patch.object(lp.platform_support,'desktop_info',side_effect=lambda env:desktop_info(env,system='linux')):
            r=lp.inspect(True,{'XDG_SESSION_TYPE':'wayland'})
        self.assertEqual(r['session'],'wayland');self.assertTrue(any('Wayland' in x for x in r['warnings']))
    def test_windows_session_ignores_wayland_variable(self):
        self.assertEqual(lp.platform_support.desktop_info({'XDG_SESSION_TYPE':'wayland'},system='win32')['session'],'windows')
