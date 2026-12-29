"""Signed catalog and independent patch lifecycle; never access real Steam."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from vader5qt import steam_sdl_channel as c
from vader5qt.steam_sdl_fix import FixError
from test_steam_sdl_fix import SteamFixture
from test_steam_sdl_windows import WindowsFixture


class Publisher:
    def __init__(self, path):
        self.key = Path(path)/'test-private.pem'
        # Deliberately isolated disposable key, never the owner's key.
        subprocess.run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072',
                        '-out',str(self.key)],check=True,capture_output=True)
        self.n = int(subprocess.check_output(['openssl','rsa','-in',str(self.key),'-noout','-modulus']).split(b'=')[1],16)
        self.assets = {}
        self.reads = []

    def sign(self, value):
        raw = json.dumps(value, sort_keys=True, separators=(',',':')).encode()
        sig = subprocess.run(['openssl','dgst','-sha256','-sign',str(self.key)],input=raw,check=True,capture_output=True).stdout
        return json.dumps({'payload':base64.b64encode(raw).decode(), 'signature':base64.b64encode(sig).decode()}).encode()

    def asset(self, platform, version, files, affected=None):
        def meta(raw):
            return {'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                z.writestr(name,data)
        raw = buf.getvalue()
        self.assets[c.bundle_url(platform,version)] = raw
        value = {'version':version,'status':'active','bundle':meta(raw),'files':{name:meta(data) for name,data in files.items()}}
        if affected is not None:
            value['affected'] = affected
        return value

    def send(self, sequence, linux=None, windows=None):
        self.assets[c.CATALOG_URL] = self.sign({'schema':1,'sequence':sequence,'platforms':{
            'linux-x86_64':linux or {'version':1,'status':'retired'},
            'windows-x64':windows or {'version':1,'status':'retired'}}})

    def read(self, url, limit):
        self.reads.append(url)
        if url not in self.assets:
            raise OSError('offline')
        return self.assets[url]


class ChannelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keytmp = tempfile.TemporaryDirectory()
        cls.publisher = Publisher(cls.keytmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.keytmp.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.p = self.publisher
        self.p.assets.clear(); self.p.reads.clear()
        self.catalog = c.Catalog(self.root/'channel', n=self.p.n, read=self.p.read)

    def test_authentication_strict_schema_and_no_downgrades(self):
        self.p.send(3)
        signed = self.p.assets[c.CATALOG_URL]
        self.assertEqual(c.parse_catalog(signed,self.p.n)['sequence'],3)
        # Alter the signed content, even with new internally matching metadata.
        env = json.loads(signed); env['payload']=base64.b64encode(b'{}').decode()
        with self.assertRaises(ValueError):
            c.parse_catalog(json.dumps(env).encode(),self.p.n)
        self.catalog.reload(network=True)
        self.assertEqual(self.catalog.records[-1]['sequence'],3)
        self.p.send(2)
        self.catalog.reload(network=True)
        self.assertEqual(self.catalog.records[-1]['sequence'],3)
        self.assertTrue(self.catalog.error)
        self.p.send(3,linux={'version':2,'status':'retired'})
        self.catalog.reload(network=True)
        self.assertEqual(self.catalog.records[-1]['platforms']['linux-x86_64']['version'],1)
        self.assertTrue(self.catalog.error)
        self.p.send(4,linux={'version':2,'status':'retired'})
        self.catalog.reload(network=True)
        self.p.send(5,linux={'version':1,'status':'retired'})
        self.catalog.reload(network=True)
        self.assertEqual(self.catalog.records[-1]['sequence'],4)
        self.assertTrue(self.catalog.error)

    def test_linux_real_bundle_install_restore_after_retirement_offline(self):
        f = SteamFixture(self.root)
        files = {path.name:path.read_bytes() for path in f.artifacts.iterdir()}
        # Change only provenance/SDL test fixture to simulate a new patch.
        newrev = 'Vader5-SDL-3.5.0-test-v2'
        files['libSDL3.so.0'] = b'\x7fELF\x02\0'+newrev.encode()+b'\0'
        manifest = json.loads(files['manifest.json'])
        manifest['revision']=newrev
        manifest['files']['libSDL3.so.0']=c.digest(files['libSDL3.so.0'])
        files['manifest.json']=json.dumps(manifest).encode()
        entry = self.p.asset('linux-x86_64',2,files,affected=c.steam_sdl_fix.AFFECTED)
        self.p.send(1,linux=entry)
        def factory(folder, value):
            pins={name:meta['sha256'] for name,meta in value['files'].items()}
            hash_manifest=pins.pop('manifest.json')
            return c.steam_sdl_fix.SteamFix(home=f.home,data_home=f.data,data_dirs=[f.defaults],
                exe_candidates=[f.exe],proc=f.proc,artifact_dir=folder,pins=pins,manifest_sha=hash_manifest,
                identity=json.loads((folder/'manifest.json').read_bytes()),affected=value['affected'])
        facade = c.ChannelSteamFix('linux-x86_64',self.catalog,bundled=f.fix,make=factory)
        status=facade.refresh(network=True)
        self.assertEqual(self.p.reads,[c.CATALOG_URL])
        self.assertFalse(status['install']); self.assertFalse(f.fix.launcher.exists())
        self.assertTrue(facade.refresh(network=True,download=True)['install'])
        self.assertTrue(facade.apply('install')['restore'])
        self.assertTrue(f.fix.launcher.exists()); self.assertTrue(newrev in facade.inspect()['activeRevision'])
        self.p.send(2,linux={'version':2,'status':'retired'})
        state=facade.refresh(network=True)
        self.assertTrue(state['restore']); self.assertTrue(state['visible']); self.assertFalse(state['install'])
        # Restart and no network at all. The retired policy survives.
        self.p.assets.clear()
        other=c.ChannelSteamFix('linux-x86_64',c.Catalog(self.root/'channel',n=self.p.n,read=self.p.read),bundled=f.fix,make=factory)
        state=other.refresh(network=False)
        self.assertTrue(state['restore']); self.assertTrue(state['visible'])
        state=other.apply('restore')
        self.assertFalse(state['visible']); self.assertFalse(state['restore'])
        self.assertFalse(f.fix.launcher.exists())
        self.assertEqual(f.stock.read_bytes(),f.stock_before)

    def test_windows_historical_guard_retained_offline(self):
        f=WindowsFixture(self.root)
        files={name:(f.artifacts/name).read_bytes() for name in c.FILES['windows-x64']}
        first=self.p.asset('windows-x64',2,files)
        self.p.send(1,windows=first)
        made=[]
        def factory(folder,entry):
            version=entry['version']
            made.append(version)
            # Guard's real inspect/apply logic, synthetic transport; only
            # version 2 knows the installed patch after version 3 is offered.
            def run(args):
                if version==3 and f.current=='experimental' and args[0]=='inspect':
                    from types import SimpleNamespace
                    return SimpleNamespace(returncode=1,stderr='unknown',stdout='State: unknown\nWin64 SDL export ABI qualified: false\n')
                return f.run(args)
            return c.steam_sdl_windows.WindowsSteamFix(artifact_dir=folder,roots=lambda:f.roots,
                running=lambda:f.running,runner=run,pins={name:meta['sha256'] for name,meta in entry['files'].items()})
        # Bundled guard specifically doesn't recognize version 2, forcing cache use.
        from types import SimpleNamespace
        def bundled_run(args):
            if f.current=='experimental':
                return SimpleNamespace(returncode=1,stderr='unknown',stdout='State: unknown\nWin64 SDL export ABI qualified: false\n')
            return f.run(args)
        f.fix.runner=bundled_run
        facade=c.ChannelSteamFix('windows-x64',self.catalog,bundled=f.fix,make=factory)
        state=facade.refresh(network=True,download=True)
        self.assertTrue(state['install']); self.assertTrue(facade.apply('install')['restore'])
        second=self.p.asset('windows-x64',3,{**files,'SDL3-experimental.dll':b'new'})
        self.p.send(2,windows=second)
        state=facade.refresh(network=True,download=True)
        self.assertTrue(state['restore']);self.assertFalse(state['install'])
        self.p.send(3,windows={'version':3,'status':'retired'})
        self.assertTrue(facade.refresh(network=True)['visible'])
        self.p.assets.clear()
        restarted=c.ChannelSteamFix('windows-x64',c.Catalog(self.root/'channel',n=self.p.n,read=self.p.read),bundled=f.fix,make=factory)
        self.assertTrue(restarted.refresh(network=False)['restore'])
        self.assertFalse(restarted.apply('restore')['visible'])
        self.assertEqual(f.current,'stock')

    def test_corrupt_download_and_untrusted_archive_refused(self):
        f=WindowsFixture(self.root)
        files={name:(f.artifacts/name).read_bytes() for name in c.FILES['windows-x64']}
        entry=self.p.asset('windows-x64',2,files)
        self.p.send(1,windows=entry)
        self.p.assets[c.bundle_url('windows-x64',2)]=b'wrong'
        factory=lambda folder,value: self.fail('unverified guard reached')
        facade=c.ChannelSteamFix('windows-x64',self.catalog,bundled=f.fix,make=factory)
        self.assertFalse(facade.refresh(network=True,download=True)['install'])
        with self.assertRaises(FixError):
            facade.apply('install')
        self.assertFalse(f.current=='experimental')
        # Signed archive inventory containing ../ path is rejected before use.
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as archive:
            for name,data in files.items():
                archive.writestr('../'+name,data)
        raw=buf.getvalue()
        entry['bundle']={'size':len(raw),'sha256':c.digest(raw)}
        self.p.send(2,windows={**entry,'version':3})
        self.p.assets[c.bundle_url('windows-x64',3)]=raw
        self.assertFalse(facade.refresh(network=True,download=True)['install'])
        self.assertFalse((self.root/'steam-sdl-fix.exe').exists())

    def test_offline_bundled_fallback_automatic_not_download(self):
        f=WindowsFixture(self.root)
        facade=c.ChannelSteamFix('windows-x64',self.catalog,bundled=f.fix)
        self.assertTrue(facade.refresh(network=False)['install'])
        self.assertEqual(self.p.reads,[])
        self.assertTrue(facade.refresh(network=True)['install'])
        self.assertTrue(facade.apply('install')['restore'])

    def test_author_retirement_policy(self):
        f=WindowsFixture(self.root)
        files={name:(f.artifacts/name).read_bytes() for name in c.FILES['windows-x64']}
        entry=self.p.asset('windows-x64',2,files)
        self.p.send(5,windows=entry)
        previous=c.parse_catalog(self.p.assets[c.CATALOG_URL],self.p.n)
        retired=c.retirement_policy(previous,'windows-x64')
        self.assertEqual(retired['sequence'],6)
        self.assertEqual(retired['platforms']['windows-x64'],{'version':2,'status':'retired'})
        self.assertEqual(retired['platforms']['linux-x86_64'],previous['platforms']['linux-x86_64'])
        self.assertEqual(c.retirement_policy(previous,'all'),retired)
        self.assertEqual(c.parse_catalog(self.p.sign(retired),self.p.n),retired)
        with self.assertRaises(ValueError):
            c.retirement_policy(retired,'all')

    def test_one_permanent_release_immutable_asset_names(self):
        expected = 'https://github.com/AltMugen/Vader5-Control/releases/download/steam-sdl-channel/'
        self.assertEqual(c.CATALOG_URL,expected+'catalog.json')
        self.assertEqual(c.bundle_filename('linux-x86_64',2),'steam-sdl-linux-x86_64-v2.zip')
        self.assertEqual(c.bundle_url('linux-x86_64',2),expected+'steam-sdl-linux-x86_64-v2.zip')
        self.assertEqual(c.bundle_url('windows-x64',3),expected+'steam-sdl-windows-x64-v3.zip')
        self.assertTrue(c._allowed_url(c.bundle_url('windows-x64',3)))
        self.assertFalse(c._allowed_url(expected+'../another.zip'))
        self.assertFalse(c._allowed_url(expected+'steam-sdl-windows-x64-v3.zip?x=1'))
        self.assertFalse(c._allowed_url(c.REPO+'steam-sdl-windows-v3/steam-sdl-windows-x64.zip'))
        with self.assertRaises(ValueError):
            c.bundle_filename('windows-x64',1)

    def test_redirect_policy(self):
        self.assertTrue(c._allowed_url(c.CATALOG_URL))
        self.assertTrue(c._allowed_url('https://release-assets.githubusercontent.com/releases/a?x=1'))
        self.assertFalse(c._allowed_url('https://github.com/other/project/releases/download/a/b'))
        self.assertFalse(c._allowed_url('http://release-assets.githubusercontent.com/file'))
        self.assertFalse(c._allowed_url('https://attacker.example/file'))
        self.assertFalse(c._allowed_url('https://release-assets.githubusercontent.com@attacker.example/file'))
