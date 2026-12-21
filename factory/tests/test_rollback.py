import tempfile
import unittest
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vader5_factory_updater import rollback, planner, protocol


class Rollback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.image = Path(temp.name) / "main.bin"
        self.image.write_bytes(b"fixture")
        self.binary = Path(temp.name) / "flasher"
        self.binary.touch()
        self.info = protocol.DeviceInfo(130, 0, 0x7228, 0, 0x3605, 0, 0, 0, 0x1048, 10, False, 39, True)
        self.calls = []

    @contextmanager
    def open_controller(self):
        yield SimpleNamespace(info=self.info)

    def wait_controller_info(self, timeout, predicate):
        final = protocol.DeviceInfo(130, 1, 0x7154, 0, 0x3605, 0, 0, 0, 0x1048, 5, False, 0, False)
        self.assertTrue(predicate(final))
        return final

    def execute(self, dry):
        with patch.object(rollback, "DIGEST", sha256(b"fixture").hexdigest()):
            return rollback.run(self, self.binary, self.image, dry_run=dry,
                                runner=lambda args, check: self.calls.append(args[1:-1]))

    def test_preview(self):
        self.execute(True)
        self.assertEqual(self.calls, [["verify","main"],["flash","--dry-run","main"]])

    def test_main_only(self):
        self.assertEqual(self.execute(False).main, 0x7154)
        self.assertEqual(self.calls[-1], ["flash", "main"])

    def test_gate(self):
        from dataclasses import replace
        for changes in (dict(model=131),dict(connection=1),dict(si=0x3518),dict(rf=0x1026)):
            with patch.object(self,"info",replace(self.info,**changes)):
                with self.assertRaises(planner.PlanError):
                    self.execute(False)
        self.image.write_bytes(b"unknown")
        with self.assertRaises(ValueError):
            self.execute(False)
        self.assertFalse(self.calls)
