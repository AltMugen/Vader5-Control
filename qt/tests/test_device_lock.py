"""Shared lock tests with private temporary directories, no real device."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from vader5qt import device_lock, terminal_worker


@unittest.skipUnless(sys.platform.startswith("linux"),"Linux shared vendor lock")
class SharedLockTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        env=patch.dict(os.environ,{"XDG_RUNTIME_DIR":str(self.root)})
        env.start();self.addCleanup(env.stop)

    def test_exact_session_lock_contention_and_release(self):
        fd=device_lock.acquire_rgb_lock()
        try:
            self.assertTrue((self.root/("vader5-rgb-%d.lock"%os.getuid())).is_file())
            with self.assertRaises(device_lock.SharedDeviceLockError):
                device_lock.acquire_rgb_lock()
        finally:
            device_lock.release_rgb_lock(fd)
        fresh=device_lock.acquire_rgb_lock()
        device_lock.release_rgb_lock(fresh)

    def _marker(self,name):
        directory=self.root/name;directory.mkdir()
        (directory/"active.json").write_text(json.dumps({"token":"test"}))
        return directory

    def test_terminal_owns_lock_for_child_lifetime_and_releases(self):
        directory=self._marker("active")
        def child(argv, directory_arg):
            self.assertEqual(directory_arg,directory)
            self.assertEqual(argv,["fake-cli","flash"])
            with self.assertRaises(device_lock.SharedDeviceLockError):
                device_lock.acquire_rgb_lock()
            return 0
        with patch.object(terminal_worker,"run_visible",side_effect=child) as invoke:
            self.assertEqual(terminal_worker.main([str(directory),"test","fake-cli","flash"]),0)
            invoke.assert_called_once()
        self.assertEqual(json.loads((directory/"done.json").read_text())["exit_code"],0)
        fresh=device_lock.acquire_rgb_lock()
        device_lock.release_rgb_lock(fresh)

    def test_terminal_refuses_busy_before_child(self):
        directory=self._marker("active")
        fd=device_lock.acquire_rgb_lock()
        try:
            with patch.object(terminal_worker,"run_visible") as invoke:
                self.assertEqual(terminal_worker.main([str(directory),"test","fake-cli","flash"]),75)
                invoke.assert_not_called()
            self.assertEqual(json.loads((directory/"done.json").read_text())["exit_code"],75)
            with self.assertRaises(device_lock.SharedDeviceLockError):
                device_lock.acquire_rgb_lock()
        finally:
            device_lock.release_rgb_lock(fd)
