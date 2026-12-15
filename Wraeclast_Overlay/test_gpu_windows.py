import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import gpu_monitor as gm

NAME = 'luid_0x00000000_0x00012345_phys_0'

def fixture(**kw):
    return dict(name=NAME, dedicated='1048576', shared='2097152', **kw)

class WindowsGPU(unittest.TestCase):
    def test_memory(self):
        rows = gm.parse_windows_memory(json.dumps([fixture()]))
        self.assertEqual(rows[0]['used_bytes'], 1048576)
        self.assertEqual(rows[0]['shared_used_bytes'], 2097152)
        self.assertIsNone(rows[0]['total_bytes'])
        self.assertIsNone(rows[0]['utilization'])
        report = gm.report(dict(devices=rows, notes=[]))
        self.assertIn('Memória compartilhada em uso: 2.0 MiB', report)
        self.assertIn('Memória dedicada em uso: 1.0 MiB', report)
    def test_unknown_and_zero(self):
        row = gm.parse_windows_memory(json.dumps([dict(name=NAME, dedicated='0', shared='')]))[0]
        self.assertEqual(row['used_bytes'], 0)
        self.assertIsNone(row['shared_used_bytes'])
        row = gm.parse_windows_memory(json.dumps([dict(name=NAME, dedicated='-1', shared='9223372036854775808')]))[0]
        self.assertIsNone(row['used_bytes']); self.assertIsNone(row['shared_used_bytes'])
    def test_total_not_counted(self):
        self.assertEqual(len(gm.parse_windows_memory(json.dumps([{'name':'_Total'},fixture()]))),1)
    def test_no_guess_or_duplicate(self):
        for data in [dict(name=NAME), [fixture(),fixture()], [{'name':'unknown'}], [1], [fixture()]*33]:
            with self.subTest(data=str(data)[:100]),self.assertRaises(ValueError):
                gm.parse_windows_memory(json.dumps(data))
        with self.assertRaises(ValueError): gm.parse_windows_memory('x'*65537)
    def test_no_relative_executable(self):
        with patch.dict(os.environ,{'SystemRoot':'relative'}),patch.object(gm.subprocess,'run',side_effect=AssertionError):
            self.assertEqual(gm.windows_memory()[0],[])
    def test_query(self):
        with tempfile.TemporaryDirectory() as d:
            binary=Path(d)/'System32/WindowsPowerShell/v1.0/powershell.exe';binary.parent.mkdir(parents=True);binary.touch()
            with patch.dict(os.environ,{'SystemRoot':d}),patch.object(gm.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps([fixture()]).encode())) as run:
                self.assertEqual(len(gm.windows_memory()[0]),1)
                args=run.call_args.args[0];self.assertEqual(args[0],str(binary));self.assertIn('-NoProfile',args);self.assertEqual(run.call_args.kwargs['timeout'],8);self.assertNotIn('shell',run.call_args.kwargs)
            with patch.dict(os.environ,{'SystemRoot':d}),patch.object(gm.subprocess,'run',side_effect=subprocess.TimeoutExpired('powershell',8)):
                self.assertIn('timeout',gm.windows_memory()[1])
    def test_dispatch(self):
        rows=gm.parse_windows_memory(json.dumps([fixture()]))
        with patch.object(gm.sys,'platform','win32'),patch.object(gm,'windows_memory',return_value=(rows,'')),patch.object(gm,'nvidia',side_effect=AssertionError):
            self.assertEqual(gm.snapshot()['devices'],rows)
        with patch.object(gm.sys,'platform','linux'),patch.object(gm,'linux_amd',return_value=[]),patch.object(gm,'windows_memory',side_effect=AssertionError):
            self.assertEqual(gm.snapshot()['devices'],[])
