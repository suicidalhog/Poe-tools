import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import gpu_monitor as gm

class GPU(unittest.TestCase):
    def test_amd(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); dev=root/'card0'/'device'; dev.mkdir(parents=True); (dev/'driver'/'amdgpu').mkdir(parents=True)
            # mock a real sysfs driver symlink using resolve result (portable to Windows CI)
            for name,value in {'vendor':'0x1002','gpu_busy_percent':'42','mem_info_vram_used':'1048576','mem_info_vram_total':'2097152'}.items():
                (dev/name).write_text(value,encoding='ascii')
            with patch.object(Path,'resolve',return_value=Path('amdgpu')):
                rows=gm.linux_amd(root)
                self.assertEqual(rows[0]['utilization'],42); self.assertEqual(rows[0]['used_bytes'],1048576)
                (dev/'gpu_busy_percent').unlink(); self.assertIsNone(gm.linux_amd(root)[0]['utilization'])
                (dev/'vendor').write_text('0x8086',encoding='ascii'); self.assertEqual(gm.linux_amd(root),[])
    def test_missing_root(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(gm.linux_amd(Path(d)/'missing'),[])
    def test_nvidia_csv(self):
        rows=gm.parse_nvidia('0, "GPU A", 35, 100, 1000\n1,GPU B, N/A, N/A, 2048\n')
        self.assertEqual(rows[0]['used_bytes'],100*1048576); self.assertIsNone(rows[1]['utilization']); self.assertIsNone(rows[1]['used_bytes'])
    def test_invalid_numbers(self):
        d=gm.parse_nvidia('0,GPU,101,5,2\n')[0]; self.assertIsNone(d['used_bytes']); self.assertIsNone(d['utilization'])
        self.assertEqual(gm.number('0',100),0); self.assertIsNone(gm.number('-1',100))
    def test_limits(self):
        for s in ['0,a,1','0,a,1,1,2\n'*33,'x'*65537,'x,a,1,1,2']:
            with self.assertRaises(ValueError):gm.parse_nvidia(s)
    def test_no_automatic_nvidia(self):
        with patch.object(gm.sys,'platform','win32'),patch.object(gm,'nvidia',side_effect=AssertionError),patch.object(gm,'windows_memory',return_value=([],'')):
            r=gm.snapshot(); self.assertEqual(r['devices'],[]); self.assertIn('AMD/Intel',gm.report(r)); self.assertIn('Não significa GPU ociosa',gm.report(r))
    def test_nvidia_timeout(self):
        with patch.object(gm.os,'get_exec_path',return_value=[str(Path.cwd())]),patch.object(gm.shutil,'which',return_value=str(Path.cwd()/'nvidia-smi.exe')),patch.object(gm.subprocess,'run',side_effect=subprocess.TimeoutExpired('nvidia-smi',5)):
            self.assertIn('timeout',gm.nvidia()[1])
    def test_nvidia_command(self):
        with patch.object(gm.os,'get_exec_path',return_value=[str(Path.cwd())]),patch.object(gm.shutil,'which',return_value=str(Path.cwd()/'nvidia-smi.exe')),patch.object(gm.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'0,GPU,1,2,3\n')) as run:
            self.assertEqual(gm.nvidia()[0][0]['utilization'],1); self.assertEqual(run.call_args.kwargs['timeout'],5); self.assertNotIn('shell',run.call_args.kwargs)
    def test_report_distinguishes_zero(self):
        s=gm.report({'devices':[gm.row('GPU','fixture',0,None,1048576)],'notes':[]}); self.assertIn('Utilização: 0%',s);self.assertIn('indisponível / 1.0 MiB',s)
    def test_reject_implicit_cwd(self):
        with patch.object(gm.os,'get_exec_path',return_value=[str(Path.cwd()/'other')]),patch.object(gm.shutil,'which',return_value=str(Path.cwd()/'nvidia-smi.exe')),patch.object(gm.subprocess,'run',side_effect=AssertionError):
            self.assertEqual(gm.nvidia()[0],[])
