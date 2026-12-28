import hashlib
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from vader5qt.steam_sdl_windows import WindowsSteamFix, FixError

class WindowsFixture:
    def __init__(self, path):
        self.p = Path(path)
        self.artifacts = self.p/'artifacts'
        self.artifacts.mkdir()
        self.root = self.p/'Steam'
        self.root.mkdir()
        self.calls = []
        self.current = 'stock'
        self.qualified = True
        self.running = False
        self.fail = False
        self.roots = [self.root]
        pins = {}
        for name in ('steam-sdl-fix.exe','SDL3-experimental.dll','SDL3-merged.dll'):
            data=name.encode()
            (self.artifacts/name).write_bytes(data)
            pins[name]=hashlib.sha256(data).hexdigest()
        self.fix = WindowsSteamFix(artifact_dir=self.artifacts, roots=lambda:self.roots,
                                    running=lambda:self.running, runner=self.run, pins=pins)

    def run(self, args):
        self.calls.append(args)
        if args[0]=='inspect':
            return SimpleNamespace(returncode=0 if self.qualified else 1, stderr='unknown' if not self.qualified else '',
                stdout=f'Revision: test\nState: {self.current}\nWin64 SDL export ABI qualified: {str(self.qualified).lower()}\n')
        if self.fail:
            return SimpleNamespace(returncode=1, stderr='replace failed', stdout='')
        if args[0]=='apply':
            assert args[1:]==['-steam-root',str(self.root),'-variant','experimental','-confirm','APPLY-STEAM-SDL']
            self.current='experimental'
        elif args[0]=='restore':
            assert args[1:]==['-steam-root',str(self.root),'-confirm','RESTORE-STEAM-SDL']
            self.current='stock'
        return SimpleNamespace(returncode=0,stderr='',stdout='verified')

class WindowsSteamFixTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.f=WindowsFixture(self.tmp.name)

    def test_check_install_restore(self):
        f=self.f
        self.assertTrue(f.fix.inspect()['install'])
        self.assertTrue(f.fix.apply('install')['restore'])
        self.assertTrue(f.fix.apply('restore')['install'])
        self.assertEqual(f.current,'stock')

    def test_unknown_steam_and_running_refused(self):
        f=self.f
        f.qualified=False
        self.assertFalse(f.fix.inspect()['install'])
        with self.assertRaises(FixError): f.fix.apply('install')
        f.qualified=True;f.running=True
        self.assertTrue(f.fix.inspect()['running'])
        with self.assertRaises(FixError): f.fix.apply('install')
        self.assertTrue(all(c[0]=='inspect' for c in f.calls))

    def test_previous_patch_restore_only(self):
        f=self.f
        for state in ('experimental-v1','merged'):
            f.current=state
            self.assertFalse(f.fix.inspect()['install'])
            self.assertTrue(f.fix.inspect()['restore'])
            self.assertTrue(f.fix.apply('restore')['install'])

    def test_corrupted_payload_multiple_roots(self):
        f=self.f
        f.roots=[f.root,f.p/'other']
        self.assertFalse(f.fix.inspect()['install'])
        self.assertFalse(f.calls)
        f.roots=[f.root]
        (f.artifacts/'steam-sdl-fix.exe').write_bytes(b'wrong')
        self.assertFalse(f.fix.inspect()['install'])
        self.assertFalse(f.calls)

    def test_compatible_new_stock(self):
        self.f.current="stock-compatible"
        self.assertTrue(self.f.fix.inspect()["install"])
        self.assertTrue(self.f.fix.apply("install")["restore"])

    def test_guard_error_retained(self):
        f=self.f;f.fail=True
        result=f.fix.apply('install')
        self.assertEqual(result['detail'],'replace failed')
        self.assertIn('Не удалось',result['message'])
        self.assertEqual(f.current,'stock')
