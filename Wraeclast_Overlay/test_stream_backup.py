import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import storage

class StreamingBackup(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)/'profiles.json';self.b=self.p.with_suffix('.bak')
        self.db={'profiles':{json.dumps(['PoE 2','Standard','A']):{'notes':'é'*100000}}}
        storage.save(self.p,self.db)
    def test_changed_save_never_reads_whole_backup(self):
        old=self.p.read_bytes();writer=storage.ProfileWriter(self.p,self.db,storage.file_signature(self.p));self.db['char']='B'
        with patch.object(Path,'read_bytes',side_effect=AssertionError('whole-file copy')):
            writer.save(self.db)
        self.assertEqual(self.b.read_bytes(),old);self.assertEqual(storage.read_db(self.p),self.db)
    def test_failed_copy_preserves_previous_backup(self):
        self.b.write_bytes(b'previous backup')
        with patch('storage.os.replace',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):storage.atomic_copy(self.p,self.b,storage.file_signature(self.p))
        self.assertEqual(self.b.read_bytes(),b'previous backup');self.assertEqual(len(list(self.p.parent.iterdir())),2)
    def test_size_limit_preserves_previous_backup(self):
        self.b.write_bytes(b'previous backup')
        with patch('storage.LIMIT',64):
            with self.assertRaises(ValueError):storage.atomic_copy(self.p,self.b,storage.file_signature(self.p))
        self.assertEqual(self.b.read_bytes(),b'previous backup')
    def test_external_change_refused(self):
        self.b.write_bytes(b'previous backup');signature=storage.file_signature(self.p);self.p.write_bytes(b'new external version')
        with self.assertRaises(ValueError):storage.atomic_copy(self.p,self.b,signature)
        self.assertEqual(self.b.read_bytes(),b'previous backup')
