"""Native tester release access refresh tests, no HID or SDL hardware."""
from pathlib import Path
import tempfile,time,unittest
from unittest import mock
from dataclasses import replace
import synthetic
from test_gpa6_rebound import RbcfTransport
from test_tester_settings import FakeReader
from vader5qt import service,compat,gpa6_debounce,gpa6_rebound

class ClaimTransport(RbcfTransport):
    def __init__(self):
        super().__init__()
        self.claimed=False
        self.disabled=False
    def _handle(self,command,payload):
        if command==0x10:
            self._push(synthetic.normal_reply(0x10, bytes((int(self.claimed),0,0,0,int(not self.disabled)))))
        else:
            super()._handle(command,payload)

def setup(claimed=False):
    t=ClaimTransport()
    t.claimed=claimed
    f=synthetic.session_factory(t)
    s=service.read_device_snapshot(receiver_factory=f)
    t.commands.clear()
    return t,f,s

class RefreshTests(unittest.TestCase):
    def test_refresh_only_live_access_preserves_other_scope(self):
        t,f,s=setup(True);self.assertTrue(s.info['access'].owner)
        t.claimed=False
        out=service.refresh_volatile_access(s,f,sleep=lambda _:None)
        self.assertFalse(out.info['access'].owner)
        self.assertEqual(replace(out,info=s.info),s)
        self.assertFalse(t.writes);self.assertFalse(t.saves)
        self.assertFalse(any(c in (0x1c,0xa0,0xa4,0xa7) for c,_ in t.commands))

    def test_foreign_claim_never_released_and_scope_change_refused(self):
        t,f,s=setup(True)
        out=service.refresh_volatile_access(s,f,sleep=lambda _:None)
        self.assertTrue(out.info['access'].owner)
        self.assertFalse(any(c==0x1c for c,_ in t.commands))
        t.slot=1
        with self.assertRaises(compat.protocol.DeviceError):
            service.refresh_volatile_access(s,f,sleep=lambda _:None)

    def test_readonly_poll_waits_for_queued_close(self):
        t,f,s=setup(True)
        count=[]
        def finish(_):
            count.append(True);t.claimed=False
        out=service.refresh_volatile_access(s,f,sleep=finish)
        self.assertEqual(len(count),1)
        self.assertFalse(out.info['access'].owner)

    def test_bridge_exit_rebinds_drafts_and_unlocks_settings(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        app=QCoreApplication.instance() or QCoreApplication([])
        t,f,s=setup()
        with tempfile.TemporaryDirectory() as root:
            b=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
            self.addCleanup(b.shutdown)
            b._on_read_finished({'ok':True,'snapshot':s})
            b.setGpa6Debounce(False);b.setGpa6Rebound(False)
            self.assertTrue(b.gpa6Debounce['changed']);self.assertTrue(b.gpa6Rebound['changed'])
            b.setPage(4);b.startTester();t.claimed=True
            self.assertFalse(b.gpa6Debounce['writable'])
            actual=service.refresh_volatile_access
            def queued_close(snapshot):
                return actual(snapshot,f,sleep=lambda _:setattr(t,'claimed',False))
            with mock.patch.object(service,'refresh_volatile_access',side_effect=queued_close):
                b.setPage(5)
                self.assertFalse(b.testerRunning)
                self.assertTrue(b.busy)
                self.assertFalse(b.gpa6Debounce['writable'])
                end=time.monotonic()+5
                while b.busy and time.monotonic()<end:
                    app.processEvents();time.sleep(.005)
            self.assertFalse(b.busy)
            self.assertTrue(b.gpa6Debounce['writable'] and b.gpa6Rebound['writable'])
            self.assertTrue(b.gpa6Debounce['changed'] and b.gpa6Rebound['changed'])
            self.assertIsNot(b.state.snapshot,s)
            self.assertFalse(t.writes)
            actual_apply=gpa6_rebound.apply
            with mock.patch.object(gpa6_rebound,'apply',side_effect=lambda s,v,d:actual_apply(s,v,d,f,sleep=t.finish)):
                b.applyGpa6Rebound()
                end=time.monotonic()+5
                while b.busy and time.monotonic()<end:
                    app.processEvents();time.sleep(.005)
            self.assertFalse(b.busy)
            self.assertEqual(len(t.writes),1)

    def test_bridge_old_busy_snapshot_enables_after_close_or_invalidates_on_scope_change(self):
        from PySide6.QtCore import QCoreApplication
        from vader5qt.bridge import Bridge
        app=QCoreApplication.instance() or QCoreApplication([])
        for changed in (False,True):
            t,f,s=setup(True)
            with tempfile.TemporaryDirectory() as root:
                b=Bridge(prefs_path=Path(root)/'prefs.json',backup_dir=Path(root)/'backup',reader=FakeReader())
                self.addCleanup(b.shutdown);b._on_read_finished({'ok':True,'snapshot':s})
                self.assertFalse(b.gpa6Debounce['writable'])
                b.setPage(4);b.startTester();t.claimed=False
                if changed:t.slot=1
                actual=service.refresh_volatile_access
                with mock.patch.object(service,'refresh_volatile_access',side_effect=lambda s:actual(s,f,sleep=lambda _:None)):
                    b.stopTester()
                    end=time.monotonic()+5
                    while b.busy and time.monotonic()<end:
                        app.processEvents();time.sleep(.005)
                self.assertEqual(b.snapshotFresh,not changed)
                self.assertEqual(bool(b.gpa6Debounce.get('writable')),not changed)
                self.assertFalse(t.writes)

    def test_private_library_priority_and_integrity(self):
        from vader5qt.compat import backend
        import hashlib
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            for win in (False,True):
                name='tester.dll' if win else 'tester.so';data=b'fixture-'+name.encode()
                (root/name).write_bytes(data)
                with mock.patch.object(backend,'WINDOWS',win),mock.patch.dict(backend.PRIVATE_TESTER_LIBRARIES,{win:(name,hashlib.sha256(data).hexdigest())}):
                    self.assertEqual(backend.tester_library(native=True,directory=root),(str(root/name),True))
                    self.assertFalse(backend.tester_library(native=False,directory=root)[1])
                    (root/name).write_bytes(b'changed')
                    with self.assertRaises(RuntimeError):backend.tester_library(native=True,directory=root)
