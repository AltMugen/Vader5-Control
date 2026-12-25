"""Atomic private backup allocation even with a repeated Windows clock tick."""
import tempfile,unittest,os,json
from pathlib import Path
from unittest.mock import patch
from vader5qt import compat
from backup_files import open_backup

class BackupAllocationTests(unittest.TestCase):
    def test_exclusive_collision_keeps_existing_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            requested=Path(d)/'backup-123.json';requested.write_bytes(b'old')
            paths=[]
            for i in range(3):
                path,stream=open_backup(requested,binary=True)
                with stream:stream.write(str(i).encode())
                paths.append(path)
                if os.name=='posix':self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertEqual(len(set(paths)),3);self.assertEqual(requested.read_bytes(),b'old')
            self.assertEqual([x.read_bytes() for x in paths],[b'0',b'1',b'2'])

    def test_exhausted_collisions_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            requested=Path(d)/'backup.json';requested.write_bytes(b'first');collision=Path(d)/'backup-fixed.json';collision.write_bytes(b'other')
            with patch('backup_files.secrets.token_hex',return_value='fixed'):
                with self.assertRaises(FileExistsError):open_backup(requested,binary=True)
            self.assertEqual(requested.read_bytes(),b'first');self.assertEqual(collision.read_bytes(),b'other')

    def test_permission_failure_not_retried(self):
        with tempfile.TemporaryDirectory() as d,patch('backup_files.os.open',side_effect=PermissionError('denied')) as fail:
            with self.assertRaises(PermissionError):open_backup(Path(d)/'failure.bin',binary=True)
            fail.assert_called_once()
