"""All Steam SDL mutations execute only against isolated synthetic roots."""
import json, tempfile, unittest, os, subprocess
from pathlib import Path
from vader5qt import steam_sdl_fix as m

class SteamFixture:
    def __init__(self, base):
        self.base=Path(base);self.home=self.base/'home';self.home.mkdir()
        self.data=self.home/'.local/share';self.root=self.data/'Steam';self.rt=self.root/'steamrt64';self.rt.mkdir(parents=True)
        self.stock=self.rt/'libSDL3.so.0';self.stock_before=b'\x7fELF\x02\0'+m.AFFECTED.encode()+b'\0';self.stock.write_bytes(self.stock_before)
        (self.rt/'steam').write_text('fixture')
        self.exe=self.base/'steam';self.exe.write_text('#!/bin/sh\nprintf "%s" "${VADER5_PRIVATE_SDL-}"\n');self.exe.chmod(0o755)
        self.proc=self.base/'proc';self.proc.mkdir()
        self.defaults=self.base/'defaults';(self.defaults/'applications').mkdir(parents=True)
        self.default=self.defaults/'applications/steam.desktop';self.desktop_raw=('[Desktop Entry]\nName=Steam\nExec=env LD_PRELOAD=/test/extest.so '+str(self.exe)+' %U\n[Desktop Action Store]\nExec=steam steam://store\n[Desktop Action Custom]\nExec=/usr/bin/other steam\n').encode();self.default.write_bytes(self.desktop_raw)
        self.artifacts=self.base/'artifacts';self.artifacts.mkdir();raws={'libSDL3.so.0':b'\x7fELF\x02\0'+m.PATCHED_REVISION.encode()+b'\0','steam-sdl-loader.so':b'\x7fELF\x02fixture','SDL-LICENSE.txt':b'license','BUILD-SOURCE.txt':b'provenance','steam-sdl-loader.c':b'source'}
        self.pins={k:m.sha(v) for k,v in raws.items()}
        for k,v in raws.items():(self.artifacts/k).write_bytes(v)
        manifest=json.dumps({'schema':1,'source':m.SOURCE,'patches':list(m.PATCHES),'revision':m.PATCHED_REVISION,'platform':'linux-x86_64','glibc_max':'2.27','files':self.pins}).encode();(self.artifacts/'manifest.json').write_bytes(manifest)
        self.fix=m.SteamFix(home=self.home,data_home=self.data,data_dirs=[self.defaults],exe_candidates=[self.exe],proc=self.proc,artifact_dir=self.artifacts,pins=self.pins,manifest_sha=m.sha(manifest))
    def legacy(self,which):
        variants=m.legacy_wrappers(self.home,self.root);raw=next(k for k,v in variants.items() if v==which and (which=='modern' or b'Installed by Vader5' in k));self.fix.launcher.parent.mkdir(parents=True);self.fix.launcher.write_bytes(raw);self.fix.launcher.chmod(0o755)
        self.fix.desktop.parent.mkdir(parents=True);self.fix.desktop.write_bytes(m.route_desktop(self.desktop_raw,self.fix.launcher,self.exe));return raw

class SteamFixTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.f=SteamFixture(self.tmp.name)
    def test_readonly_check_install_restore_preserves_stock_and_other_exec(self):
        f=self.f;self.assertEqual(f.fix.inspect()['state'],'available');self.assertFalse(f.fix.state.exists());self.assertFalse(f.fix.launcher.exists())
        self.assertEqual(f.fix.apply('install')['state'],'installed');w=f.fix.launcher.read_bytes();self.assertIn(b'VADER5_STEAM_RUNTIME=steamrt64',w);self.assertIn(b'check_hash',w);self.assertIn(b'${actual%% *}',w)
        desktop=f.fix.desktop.read_bytes();self.assertIn(b'LD_PRELOAD=/test/extest.so',desktop);self.assertIn(b'Exec=/usr/bin/other steam',desktop);self.assertIn(str(f.fix.launcher).encode(),desktop);self.assertEqual(f.stock.read_bytes(),f.stock_before)
        self.assertEqual(f.fix.apply('restore')['state'],'available');self.assertFalse(f.fix.launcher.exists());self.assertFalse(f.fix.desktop.exists());self.assertEqual(f.default.read_bytes(),f.desktop_raw);self.assertEqual(f.stock.read_bytes(),f.stock_before)
    def test_portable_source_disappears_after_persistent_install(self):
        import shutil
        f=self.f
        f.fix.apply('install')
        launcher=f.fix.launcher.read_bytes()
        self.assertNotIn(str(f.artifacts).encode(),launcher)
        self.assertIn(str(f.fix.state).encode(),launcher)
        shutil.rmtree(f.artifacts)
        self.assertEqual(f.fix.launcher.read_bytes(),launcher)
        self.assertTrue(f.fix.inspect()['restore'])
        f.fix.apply('restore')
        self.assertFalse(f.fix.launcher.exists())
        self.assertFalse(f.fix.desktop.exists())
        self.assertEqual(f.stock.read_bytes(),f.stock_before)
    def test_steam_update_bypasses_override_without_running_library(self):
        f=self.f;f.fix.apply('install');f.stock.write_bytes(b'\x7fELF\x02\0SDL-release-3.5.0-1-gabcdef12\0');self.assertEqual(f.fix.inspect()['state'],'changed');self.assertFalse(f.fix.inspect()['install']);env={k:v for k,v in os.environ.items() if k!='LD_PRELOAD' and not k.startswith('VADER5_')};p=subprocess.run([str(f.fix.launcher)],env=env,check=True,capture_output=True);self.assertEqual(p.stdout,b'');f.fix.apply('restore');self.assertFalse(f.fix.launcher.exists())
    def test_wrapper_stock_identity_exact_and_surrounds_hash(self):
        f=self.f;f.fix.apply('install');wrapper=f.fix.launcher.read_text()
        self.assertNotIn('VADER5_STEAM_STOCK_ID',wrapper)
        self.assertLess(wrapper.index('stock_before=$(stock_identity'),wrapper.index('&& check_hash'))
        self.assertGreater(wrapper.index('stock_after=$(stock_identity'),wrapper.index('&& check_hash'))
        function=wrapper[wrapper.index('stock_identity()'):wrapper.index('stock_before=$(stock_identity')]
        got=subprocess.check_output(['/usr/bin/bash','-c',function+'\nstock_identity "$1"','fixture',str(f.stock)],text=True)
        st=f.stock.stat();ms,mn=divmod(st.st_mtime_ns,10**9);cs,cn=divmod(st.st_ctime_ns,10**9)
        self.assertEqual(got,':'.join(map(str,(st.st_dev,st.st_ino,st.st_size,ms,mn,cs,cn))))

    def test_unknown_custom_and_running_refused(self):
        f=self.f;f.stock.write_bytes(b'\0SDL-release-3.4.0-999-gunknown\0');self.assertEqual(f.fix.inspect()['state'],'unknown');self.assertFalse(f.fix.inspect()['install']);f.stock.write_bytes(f.stock_before);pid=f.proc/'1';pid.mkdir();(pid/'comm').write_text('steamwebhelper\n');self.assertTrue(f.fix.inspect()['running']);self.assertRaises(m.FixError,f.fix.apply,'install');(pid/'comm').unlink();f.fix.launcher.parent.mkdir(parents=True);f.fix.launcher.write_bytes(b'custom');self.assertRaises(m.FixError,f.fix.apply,'install');self.assertEqual(f.fix.launcher.read_bytes(),b'custom')
    def test_legacy_migration_and_direct_restore_neutral(self):
        for which in ('legacy','modern'):
            with tempfile.TemporaryDirectory() as root:
                f=SteamFixture(root);old=f.legacy(which);desk=f.fix.desktop.read_bytes();self.assertEqual(f.fix.inspect()['state'],'legacy');f.fix.apply('install');f.fix.apply('restore');self.assertEqual(f.fix.launcher.read_bytes(),m.neutral_wrapper(f.exe));self.assertEqual(f.fix.desktop.read_bytes(),desk);self.assertNotEqual(f.fix.launcher.read_bytes(),old);self.assertNotIn(b'LD_PRELOAD',f.fix.launcher.read_bytes())
        f=self.f;f.legacy('modern');f.fix.apply('restore');self.assertEqual(f.fix.launcher.read_bytes(),m.neutral_wrapper(f.exe));self.assertEqual(len(list(f.fix.state.glob('legacy-before-restore-*.json'))),1)
    def test_modified_desktop_refuses_restore_and_symlink_refused(self):
        f=self.f;f.fix.apply('install');f.fix.desktop.write_bytes(b'custom after install');self.assertRaises(m.FixError,f.fix.apply,'restore');self.assertEqual(f.fix.desktop.read_bytes(),b'custom after install')
        with tempfile.TemporaryDirectory() as root:
            q=SteamFixture(root);q.fix.launcher.parent.mkdir(parents=True);q.fix.launcher.symlink_to(q.exe);self.assertRaises(m.FixError,q.fix.apply,'install');self.assertTrue(q.fix.launcher.is_symlink())
    def test_missing_steam_restore_and_corrupt_bundle(self):
        f=self.f;(f.artifacts/'libSDL3.so.0').write_bytes(b'bad');self.assertFalse(f.fix.inspect()['install']);self.assertRaises(m.FixError,f.fix.apply,'install');self.assertFalse(f.fix.launcher.exists())
        with tempfile.TemporaryDirectory() as root:
            q=SteamFixture(root);q.fix.apply('install');q.stock.unlink();self.assertTrue(q.fix.inspect()['restore']);q.fix.apply('restore');self.assertFalse(q.fix.launcher.exists())
    def test_real_revision_marker_without_loading_library(self):
        self.assertEqual(m.revision(b'junk\0'+m.AFFECTED.encode()+b'\0junk'),m.AFFECTED);self.assertEqual(m.revision(b'\0'+m.AFFECTED.encode()+b'\0'+m.PATCHED_REVISION.encode()+b'\0'),'')
    def test_flatpak_and_multiple_native_roots_are_not_guessed(self):
        f=self.f;f.exe.unlink();(f.home/'.var/app/com.valvesoftware.Steam').mkdir(parents=True);self.assertIn('Flatpak',f.fix.inspect()['message']);f.exe.write_text('fixture');f.exe.chmod(0o755);other=f.home/'.steam/root/steamrt64';other.mkdir(parents=True);(other/'steam').write_text('fixture');(other/'libSDL3.so.0').write_bytes(f.stock_before);self.assertFalse(f.fix.inspect()['install'])
