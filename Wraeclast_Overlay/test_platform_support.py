import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import platform_support as ps
import brain_bridge as bb

class Platform(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.home=Path(d.name)
    def test_existing_linux_data_preserved(self):
        old=self.home/'WraeclastOverlay';old.mkdir()
        self.assertEqual(ps.data_dir({'XDG_DATA_HOME':str(self.home/'xdg')},self.home,'linux'),old)
    def test_new_linux_data(self):
        self.assertEqual(ps.data_dir({},self.home,'linux'),self.home/'.local/share/WraeclastOverlay')
        self.assertEqual(ps.data_dir({'XDG_DATA_HOME':'relative'},self.home,'linux'),self.home/'.local/share/WraeclastOverlay')
        self.assertEqual(ps.data_dir({'XDG_DATA_HOME':str(self.home/'xdg')},self.home,'linux'),self.home/'xdg/WraeclastOverlay')
    def test_override(self):
        self.assertEqual(ps.data_dir({'LOCALAPPDATA':str(self.home)},self.home,'win32'),self.home/'WraeclastOverlay')
        self.assertEqual(ps.data_dir({'LOCALAPPDATA':str(self.home),'WRAECLAST_DATA_DIR':str(self.home/'chosen')},self.home,'linux'),self.home/'chosen')
        with self.assertRaises(ValueError):ps.data_dir({'WRAECLAST_DATA_DIR':'relative'},self.home,'linux')
    def test_display(self):
        self.assertEqual(ps.desktop_info({'WAYLAND_DISPLAY':'wayland-0','DISPLAY':':1'},'linux')['session'],'wayland')
        self.assertEqual(ps.desktop_info({'DISPLAY':':1'},'linux')['session'],'x11')
        self.assertFalse(ps.desktop_info({},'linux')['global_shortcuts_supported'])
        self.assertTrue(ps.desktop_info({},'win32')['global_shortcuts_supported'])
    def log(self,path):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture');return path
    def test_steam_library_manifest_isolation(self):
        root=self.home/'Steam';other=self.home/'Other Library';sa=root/'steamapps';sa.mkdir(parents=True)
        (sa/'libraryfolders.vdf').write_text(f'"libraryfolders"\n{{\n "1"\n {{\n "path" "{other}"\n }}\n}}')
        a=self.log(other/'steamapps/common/Custom install/logs/Client.txt');b=self.log(root/'steamapps/common/Path of Exile/logs/Client.txt')
        (other/'steamapps/appmanifest_2694490.acf').write_text('"AppState"\n{\n "installdir" "Custom install"\n}')
        self.assertEqual(ps.client_logs('PoE 2',roots=[root],system='linux'),[a]);self.assertEqual(ps.client_logs('PoE 1',roots=[root],system='linux'),[b])
    def test_proton_prefix_and_duplicates(self):
        root=self.home/'Steam';a=self.log(root/'steamapps/compatdata/2694490/pfx/drive_c/Program Files/Grinding Gear Games/Path of Exile 2/logs/Client.txt')
        self.assertEqual(ps.client_logs('PoE 2',roots=[root,root],system='linux'),[a]);self.assertEqual(ps.client_logs('PoE 1',roots=[root],system='linux'),[])
    def test_manifest_traversal_rejected(self):
        root=self.home/'Steam';sa=root/'steamapps';sa.mkdir(parents=True);(sa/'appmanifest_2694490.acf').write_text('"installdir" "../bad"');self.log(sa/'bad/logs/Client.txt')
        self.assertEqual(ps.client_logs('PoE 2',roots=[root],system='linux'),[])
    def test_no_unbounded_scan_and_manual_extra(self):
        a=self.log(self.home/'Elsewhere/logs/Client.txt');self.assertEqual(ps.client_logs('PoE 2',roots=[],system='linux'),[])
        self.assertEqual(ps.client_logs('PoE 2',roots=[],system='linux',extra=[a]),[a])
    def test_standalone_windows(self):
        a=self.log(self.home/'Grinding Gear Games/Path of Exile 2/logs/Client.txt');self.assertEqual(ps.client_logs('PoE 2',{'ProgramFiles':str(self.home)},self.home,'win32',roots=[]),[a])
    @unittest.skipIf(os.name=='nt','native POSIX executable fixture')
    def test_native_engine_only(self):
        root=self.home/'Brain';p=root/'.venv/bin/poe2';p.parent.mkdir(parents=True);p.write_text('#!/bin/sh\n');p.chmod(0o755)
        self.assertEqual(bb.discover(root),str(p.resolve()));p.chmod(0o644)
        with patch('brain_bridge.shutil.which',return_value=None),self.assertRaises(ValueError):bb.discover(root)
