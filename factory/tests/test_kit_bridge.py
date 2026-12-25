import hashlib
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5_factory_updater import constants, kit
if sys.platform.startswith("linux"):
    from vader5_factory_updater.linux_bridge import server as bridge_server
else:
    bridge_server=None


def sha(data):
    return hashlib.sha256(data).hexdigest()


class KitTests(unittest.TestCase):
    def test_verify_kit_detects_missing_and_wrong_hash_and_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {
                'FirmwareConsole.exe': b'console',
                'jl_firmware_upgrade_x64.dll': b'dll',
                'hidapi.dll': b'hid',
                'bin/controller/f5/5.0/si_chip_V3605.ufw': b'si',
                'bin/controller/f5/4.0/si_chip_V3518.ufw': b'si-old',
            }
            images = {
                'main': ('bin/controller/f5/5.0/main_chip_V7228.bin', b'main'),
                'rf': ('bin/controller/f5/5.0/rf_chip_V1048.bin', b'rf'),
                'dongle': ('bin/controller/f5/5.0/dongle_chip_V0485.bin', b'dongle'),
            }
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            for _, (name, content) in images.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)

            map1 = {name: {'sha256': sha(content), 'source': 'app/firmware/' + name}
                    for name, content in files.items()}
            map2 = {key: {'kit_path': name, 'sha256': sha(content), 'size': len(content),
                          'url': 'https://example.invalid/' + key}
                    for key, (name, content) in images.items()}
            with patch.object(constants, 'OFFICIAL_FILES', map1), \
                    patch.object(constants, 'OFFICIAL_IMAGES', map2):
                names = [item.name for item in kit.Kit(root).verify()]
                self.assertIn('FirmwareConsole.exe', names)
                self.assertIn('bin/controller/f5/5.0/main_chip_V7228.bin', names)
                self.assertEqual(len(kit.Kit(root).verify(include_legacy=False)),
                                 len(files) + len(images) - 1)
                (root / 'FirmwareConsole.exe').write_bytes(b'tampered')
                with self.assertRaisesRegex(kit.KitError, 'SHA256'):
                    kit.Kit(root).verify()
                with self.assertRaisesRegex(kit.KitError, 'escapes'):
                    kit.Kit(root).path('../outside')
                (root / 'FirmwareConsole.exe').unlink()
                with self.assertRaisesRegex(kit.KitError, 'missing'):
                    kit.Kit(root).verify()
                self.assertEqual(kit.Kit(root).asset_path(
                    {'asset': 'bin/controller/f5/5.0/rf_chip_V1048.bin'}),
                    (root / 'bin/controller/f5/5.0/rf_chip_V1048.bin').resolve())

    def test_innoextract_v113_pinned_and_verified(self):
        url, expected = constants.INNOEXTRACT_ASSETS['linux']
        self.assertIn('v1.13.0', url)
        self.assertEqual(expected,
                         'c898db2ecc282ff8d943e9868d03dd6f1fc6069ddd40430341b211f93826b360')
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            def downloader(u, dest, expected_sha, timeout=120):
                calls.append((u, expected_sha))
                Path(dest).write_bytes(b'ELF' + b'x' * 10)
                return Path(dest)
            fake_sha = sha(b'ELF' + b'x' * 10)
            with patch.dict(constants.INNOEXTRACT_ASSETS,
                            {'linux': (url, fake_sha)}):
                tool = kit.get_innoextract(tmp, 'linux', downloader=downloader)
            self.assertEqual(calls, [(url, fake_sha)])
            if os.name=="posix":self.assertTrue(tool.stat().st_mode & stat.S_IXUSR)
            def bad_downloader(u, d, s, timeout=120):
                Path(d).write_bytes(b'bad')
                return Path(d)
            with self.assertRaisesRegex(kit.KitError, 'mismatch'):
                kit.get_innoextract(str(Path(tmp) / 'other'), 'linux',
                                    downloader=bad_downloader)

    def test_windows_innoextract_asset_pin_and_exe_suffix(self):
        url,pinned=constants.INNOEXTRACT_ASSETS['windows']
        self.assertIn('v1.13.0',url);self.assertEqual(pinned,'5700fb1e82e6812bb341b964470537161e07a127d29eecfe176f5198cf215a59')
        data=b'MZ synthetic windows extractor';digest=sha(data);calls=[]
        def downloader(u,dest,expected_sha,timeout=120):
            calls.append((u,expected_sha));Path(dest).write_bytes(data);return Path(dest)
        with tempfile.TemporaryDirectory() as tmp,patch.dict(constants.INNOEXTRACT_ASSETS,{'windows':(url,digest)}):
            path=kit.get_innoextract(tmp,'windows',downloader=downloader)
            self.assertTrue(path.name.endswith('innoextract.exe'));self.assertEqual(path.read_bytes(),data);self.assertEqual(calls,[(url,digest)])

    def test_assemble_kit_copies_verified_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            installer = tmp / 'ss.exe'
            installer.write_bytes(b'installer-bytes')
            image_files = {}
            for key in ('main', 'rf', 'dongle'):
                path = tmp / (key + '.bin')
                path.write_bytes((key + '-image').encode())
                image_files[key] = path
            official_files = {
                'FirmwareConsole.exe': (b'console-bytes', 'app/firmware/FirmwareConsole.exe'),
                'jl_firmware_upgrade_x64.dll': (b'dll-bytes', 'app/firmware/jl_firmware_upgrade_x64.dll'),
                'hidapi.dll': (b'hid-bytes', 'app/firmware/hidapi.dll'),
                'bin/controller/f5/5.0/si_chip_V3605.ufw': (b'si-bytes', 'app/firmware/bin/controller/f5/5.0/si_chip_V3605.ufw'),
                'bin/controller/f5/4.0/si_chip_V3518.ufw': (b'old-si', 'app/firmware/bin/controller/f5/4.0/si_chip_V3518.ufw'),
            }
            maps = {name: {'sha256': sha(content), 'source': source}
                    for name, (content, source) in official_files.items()}
            images = {key: {'kit_path': 'bin/controller/f5/5.0/%s_chip.bin' % key,
                            'sha256': sha((key + '-image').encode()),
                            'size': len(key + '-image'),
                            'url': 'https://example.invalid/' + key}
                      for key in ('main', 'rf', 'dongle')}
            tool = tmp / 'innoextract'

            def fake_runner(command, capture_output=True, text=True, timeout=300):
                self.assertEqual(command[0], str(tool))
                out = Path(command[command.index('--output-dir') + 1])
                for name, (content, source) in official_files.items():
                    target = out / source
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(content)
                mhtool = out / 'app/firmware/tool/mhtool'
                mhtool.mkdir(parents=True)
                (mhtool / 'hid_boot_command.exe').write_bytes(b'helper')
                return SimpleNamespace(returncode=0, stdout='', stderr='')

            with patch.object(constants, 'SPACE_STATION_SHA256', sha(b'installer-bytes')), \
                    patch.object(constants, 'OFFICIAL_FILES', maps), \
                    patch.object(constants, 'OFFICIAL_IMAGES', images), \
                    patch.object(kit, 'get_innoextract', return_value=tool):
                result = kit.assemble_kit(tmp / 'kit', tmp / 'cache',
                                          installer=installer, image_files=image_files,
                                          platform='linux', runner=fake_runner)
                for item in result.verify():
                    self.assertTrue(item.path.is_file())
            self.assertTrue((tmp / 'kit/tool/mhtool/hid_boot_command.exe').is_file())
            manifest = (tmp / 'kit/manifest.json').read_text()
            self.assertIn('space_station_sha256', manifest)
            self.assertIn('official-installer', manifest)
            with self.assertRaisesRegex(kit.KitError, 'SHA256'):
                kit.assemble_kit(tmp / 'kit2', tmp / 'cache', installer=installer,
                                 image_files={'main': tmp / 'bad'},
                                 platform='linux', runner=fake_runner)


@unittest.skipUnless(sys.platform.startswith("linux"),"Linux sysfs/SCSI bridge")
class BridgeGuardTests(unittest.TestCase):
    def make_target(self, root, *, sg_vendor='BR23', sg_model='UBOOT1.00',
                    add_other=False):
        real = root / 'sys/devices/usb1/4-1'
        real.mkdir(parents=True)
        (real / 'idVendor').write_text('4c4a\n')
        (real / 'idProduct').write_text('2342\n')
        (real / 'devnum').write_text('7\n')
        bus = root / 'sys/bus/usb/devices'
        bus.mkdir(parents=True)
        (bus / '4-1').symlink_to(real, target_is_directory=True)
        scsi_dev = real / '4-1:1.0/host0/target0:0:0/0:0:0:0'
        scsi_dev.mkdir(parents=True)
        (scsi_dev / 'vendor').write_text(sg_vendor + '\n')
        (scsi_dev / 'model').write_text(sg_model + '\n')
        sg = root / 'sys/class/scsi_generic/sg3'
        sg.mkdir(parents=True)
        (sg / 'device').symlink_to(scsi_dev, target_is_directory=True)
        dev = root / 'dev'
        dev.mkdir()
        (dev / 'sg3').write_bytes(b'')
        if add_other:
            (dev / 'sg1').write_bytes(b'')
            other = root / 'sys/class/scsi_generic/sg1'
            other.mkdir(parents=True)
            other_dev = root / 'sys/devices/usb1/other/0:0:0:1'
            other_dev.mkdir(parents=True)
            (other_dev / 'vendor').write_text('BR23\n')
            (other_dev / 'model').write_text('UBOOT1.00\n')
            (other / 'device').symlink_to(other_dev, target_is_directory=True)
        return root

    def test_find_target_dynamic_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_target(Path(tmp), add_other=True)
            target = bridge_server.find_target(root / 'sys/bus/usb/devices',
                                               root / 'sys/class/scsi_generic',
                                               root / 'dev')
            self.assertEqual((target['port'], target['sg'], target['devnum']),
                             ('4-1', 'sg3', '7'))
            with self.assertRaisesRegex(bridge_server.TargetError, 'no BR23'):
                bridge_server.find_target(root / 'sys/bus/usb/devices',
                                          root / 'sys/class/scsi_generic',
                                          root / 'dev', requested_sg='sg9')
            with self.assertRaisesRegex(bridge_server.TargetError, 'not found'):
                bridge_server.find_target(root / 'sys/bus/usb/devices',
                                          root / 'sys/class/scsi_generic',
                                          root / 'dev', requested_port='9-9')
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_target(Path(tmp), sg_vendor='BR24')
            with self.assertRaisesRegex(bridge_server.TargetError, 'no BR23'):
                bridge_server.find_target(root / 'sys/bus/usb/devices',
                                          root / 'sys/class/scsi_generic',
                                          root / 'dev')

    def test_allowed_request_guard(self):
        allow = bridge_server.allowed_request
        self.assertTrue(allow(b'\x12\x00\x00\x00\x24\x00', 1, 36, False)[0])
        self.assertTrue(allow(b'\xfc\x03', 1, 128, False)[0])
        self.assertTrue(allow(b'\xfd\x07', 1, 512, False)[0])
        self.assertTrue(allow(b'\xfc\x00' + bytes(14), 0, 256, False)[0])
        self.assertTrue(allow(b'\xfb\x06' + (0x12000).to_bytes(4, 'big') +
                              (16).to_bytes(2, 'big') + bytes(2), 0, 16, False)[0])
        self.assertTrue(allow(b'\xfb\x08' + (0x12000).to_bytes(4, 'big') + bytes(2),
                              1, 0, False)[0])
        # Flash-changing vendor opcode denied on the read-only bridge.
        self.assertFalse(allow(b'\xfb\x01\x00\x00', 0, 16, False)[0])
        self.assertFalse(allow(b'\xfd\x01\x00\x00', 0, 16, False)[0])
        self.assertTrue(allow(b'\xfb\x01\x00\x00', 0, 16, True)[0])
        # Generic disk commands are rejected even in write mode.
        for cdb in (b'\x2a\x00\x00\x00\x00\x00\x00\x00', b'\x28\x00\x00\x00\x00\x00\x00\x00',
                    b'\x08\x00\x00\x00\x00\x00', b'\x00\x00\x00\x00\x00\x00'):
            self.assertFalse(allow(cdb, 1, 512, True)[0])
        self.assertFalse(allow(b'\xfb\x06' + (0x11000).to_bytes(4, 'big') +
                               (16).to_bytes(2, 'big') + bytes(2), 0, 16, False)[0])
        self.assertFalse(allow(b'\x12', 1, 2000, True)[0])
        self.assertFalse(allow(b'\x12', 3, 32, True)[0])

    def test_header_token_and_bridge_handle_denial(self):
        token = bridge_server.normalize_token('11' * 16)
        self.assertEqual(token, bytes.fromhex('11' * 16))
        self.assertEqual(len(bridge_server.normalize_token(None)), 16)
        with self.assertRaises(ValueError):
            bridge_server.normalize_token('short')
        cdb = b'\x12\x00\x00\x00\x24\x00'
        header = bridge_server.HEADER.pack(bridge_server.MAGIC, token, 1, len(cdb), 36, 5000,
                                           cdb.ljust(16, b'\0'))
        tok, direction, cdb_len, size, timeout, parsed = bridge_server.parse_request_header(header)
        self.assertEqual((tok, direction, cdb_len, size, timeout, parsed),
                         (token, 1, 6, 36, 5000, cdb))
        with self.assertRaises(ValueError):
            bridge_server.parse_request_header(header[:10])
        with self.assertRaises(ValueError):
            bridge_server.parse_request_header(
                bridge_server.HEADER.pack(bridge_server.MAGIC, token, 1, 17, 36, 1, bytes(16)))

        fake = object.__new__(bridge_server.Bridge)
        fake.write = False
        fake.server_token = token
        calls = []
        fake.execute = lambda *a: calls.append(a) or (0, 0, 4, b'sense', b'data')
        # denied write -> error 13, no execute
        deny = bridge_server.HEADER.pack(bridge_server.MAGIC, token, 0, 8, 16, 5000,
                                         b'\xfb\x01\x00\x00'.ljust(16, b'\0'))
        reply, log = fake.handle(deny, lambda n: bytes(n), None)
        magic, error, status, size, sense_size = bridge_server.REPLY.unpack_from(reply)
        self.assertEqual((magic, error), (bridge_server.MAGIC, 13))
        self.assertEqual(calls, [])
        self.assertIn('FLASH GUARD DENIED', log)
        # wrong token denied
        bad = bridge_server.HEADER.pack(bridge_server.MAGIC, bytes(16), 1, 6, 36, 5000,
                                        cdb.ljust(16, b'\0'))
        reply, log = fake.handle(bad, lambda n: b'', None)
        self.assertEqual(bridge_server.REPLY.unpack_from(reply)[1], 13)
        # allowed inquiry reaches execute, reply carries data and sense
        good = bridge_server.HEADER.pack(bridge_server.MAGIC, token, 1, 6, 36, 5000,
                                         cdb.ljust(16, b'\0'))
        reply, log = fake.handle(good, lambda n: b'', None)
        magic, error, status, size, sense_size = bridge_server.REPLY.unpack_from(reply)
        self.assertEqual((magic, error, status, size, sense_size),
                         (bridge_server.MAGIC, 0, 0, 4, 5))
        self.assertEqual(reply[20:25], b'sense')
        self.assertEqual(reply[25:], b'data')
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
