"""Reproduce the asynchronous DBCF digest/page race on real client entry points."""
from pathlib import Path
import tempfile
import unittest

from test_gpa6_debounce import setup, record
from vader5qt import gpa6_debounce as db, compat


class ReadbackRaceTests(unittest.TestCase):
    def assert_one_write(self, tr):
        self.assertEqual(tr.commits, 1)
        self.assertEqual(tr.writes, [(13, record(False))])
        self.assertFalse(tr.saves)
        self.assertEqual([p[0] for c, p in tr.commands if c == 0xa4], [0, 1, 2])

    def test_settles_between_digest_and_page(self):
        tr, fac, snap = setup()
        handle = tr._handle
        pages = []
        sleeps = []
        def race(command, payload):
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                if not pages:
                    # Inner digest has already returned the pending CRC.
                    tr.finish(None)
                pages.append(1)
            handle(command,payload)
        tr._handle = race
        with tempfile.TemporaryDirectory() as root:
            fresh = db.apply(snap, False, root, fac, sleep=sleeps.append)
            self.assertEqual(fresh.dbcf.raw, record(False))
            self.assertEqual(len(list(Path(root).glob('dbcf-before-*.json'))),1)
        self.assertEqual(sleeps,[0.1])
        self.assertGreaterEqual(len(pages),2)
        self.assert_one_write(tr)

    def test_same_digest_true_bad_page_no_retry(self):
        tr, fac, snap = setup()
        handle = tr._handle
        pages = []
        sleeps = []
        def corrupt(command,payload):
            handle(command,payload)
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                reply=bytearray(tr.queue.pop())
                reply[16] ^= 1
                reply[31] = sum(reply[2:31]) & 255
                tr._push(bytes(reply))
                pages.append(1)
        tr._handle=corrupt
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError) as err:
            db.apply(snap, False, root, fac, sleep=sleeps.append)
        self.assertEqual(err.exception.key,'rgb_checksum')
        self.assertEqual(len(pages),1)
        self.assertFalse(sleeps)
        self.assert_one_write(tr)

    def test_repeated_digest_changes_bounded_read_retry(self):
        tr, fac, snap = setup()
        handle=tr._handle
        pages=[]
        sleeps=[]
        def race(command,payload):
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                tr.blocks[13] = record(not bool(tr.blocks[13][5]), db.PENDING)
                pages.append(1)
            handle(command,payload)
        tr._handle=race
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError) as err:
            db.apply(snap, False, root, fac, sleep=sleeps.append)
        self.assertEqual(err.exception.key,'rgb_verify')
        self.assertEqual(len(pages),10)
        self.assertEqual(sleeps,[0.1]*9)
        self.assert_one_write(tr)

    def test_slot_change_after_corrupt_page_never_reclassified(self):
        tr, fac, snap = setup()
        handle=tr._handle
        pages=[]
        sleeps=[]
        def race(command,payload):
            handle(command,payload)
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                reply=bytearray(tr.queue.pop())
                reply[16] ^= 1
                reply[31] = sum(reply[2:31]) & 255
                tr._push(bytes(reply))
                tr.blocks[13] = record(False)
                tr.slot = 1
                pages.append(1)
        tr._handle=race
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError) as err:
            db.apply(snap, False, root, fac, sleep=sleeps.append)
        self.assertEqual(err.exception.key,'rgb_checksum')
        self.assertEqual(len(pages),1)
        self.assertFalse(sleeps)
        self.assert_one_write(tr)

    def test_slot_change_seen_by_retry_scope_guard(self):
        tr, fac, snap = setup()
        handle=tr._handle
        pages=[]
        sleeps=[]
        racing=[False]
        def race(command,payload):
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                tr.finish(None)
                racing[0] = True
                pages.append(1)
            handle(command,payload)
            if racing[0] and command == 0xa3 and payload[:2] == bytes((1,13)):
                # Latest query proves same slot, then slot changes before scope.
                tr.slot = 1
                racing[0] = False
        tr._handle=race
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError) as err:
            db.apply(snap, False, root, fac, sleep=sleeps.append)
        self.assertEqual(err.exception.key,'rgb_stale')
        self.assertEqual(len(pages),1)
        self.assertFalse(sleeps)
        self.assert_one_write(tr)

    def test_async_failed_readback_status(self):
        tr, fac, snap = setup()
        tr.failure=True
        handle=tr._handle
        pages=[]
        sleeps=[]
        def race(command,payload):
            if tr.commits and command == 0xa3 and payload[:2] == bytes((0,13)):
                if not pages: tr.finish(None)
                pages.append(1)
            handle(command,payload)
        tr._handle=race
        with tempfile.TemporaryDirectory() as root, self.assertRaises(compat.protocol.DeviceError) as err:
            db.apply(snap, False, root, fac, sleep=sleeps.append)
        self.assertEqual(err.exception.key,'rgb_verify')
        self.assertEqual(tr.blocks[13],record(True,db.FAILED))
        self.assertEqual(sleeps,[0.1])
        self.assert_one_write(tr)
