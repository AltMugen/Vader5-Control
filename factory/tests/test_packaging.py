import socket
import struct
import sys
import tarfile
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import package
from vader5_factory_updater import constants
if sys.platform.startswith("linux"):
    from vader5_factory_updater.linux_bridge import server as bridge_server
else:
    bridge_server=None


class PackagingTests(unittest.TestCase):
    def test_linux_and_windows_archives_contain_sources_not_proprietary_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            proxy = tmp / 'proxy.dll'
            proxy.write_bytes(b'our-proxy')
            linux, digest = package.build('linux', tmp / 'out', proxy)
            self.assertTrue((tmp / 'out' / (linux.name + '.sha256')).read_text().startswith(digest))
            with tarfile.open(linux) as tar:
                names = tar.getnames()
            self.assertIn('vader5-factory-updater/vader5-factory-updater', names)
            self.assertIn('vader5-factory-updater/descriptions/ru.md', names)
            self.assertIn('vader5-factory-updater/descriptions/en.md', names)
            self.assertIn('vader5-factory-updater/vader5_factory_updater/linux_bridge/jl_firmware_upgrade_x64.dll', names)
            for name in names:
                self.assertFalse(name.endswith(('.ufw', '.bin')) or name.endswith('/FirmwareConsole.exe'))
                self.assertNotIn('jl_firmware_upgrade_x64.orig.dll', name)
            windows = tmp / 'out' / 'vader5-factory-updater-windows-x64.zip'
            package.build('windows', tmp / 'out')
            with zipfile.ZipFile(windows) as zf:
                names = zf.namelist()
            self.assertIn('vader5-factory-updater/vader5-factory-updater.cmd', names)
            self.assertIn('vader5-factory-updater/vader5_factory_updater/cli.py', names)
            self.assertNotIn('vader5-factory-updater/vader5_factory_updater/linux_bridge/jl_firmware_upgrade_x64.dll', names)
            self.assertFalse(any(n.endswith(('.ufw', '.bin')) or n.endswith('/FirmwareConsole.exe') for n in names))


@unittest.skipUnless(sys.platform.startswith("linux"),"Linux sysfs/SCSI bridge")
class BridgeSocketTests(unittest.TestCase):
    def test_socket_token_guard_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / 'sys/devices/usb1/4-1'
            real.mkdir(parents=True)
            (real / 'idVendor').write_text('4c4a\n')
            (real / 'idProduct').write_text('2342\n')
            (real / 'devnum').write_text('3\n')
            bus = root / 'sys/bus/usb/devices'
            bus.mkdir(parents=True)
            (bus / '4-1').symlink_to(real, target_is_directory=True)
            scsi_dev = real / '4-1:1.0/host0/t0/0:0:0:0'
            scsi_dev.mkdir(parents=True)
            (scsi_dev / 'vendor').write_text('BR23\n')
            (scsi_dev / 'model').write_text('UBOOT1.00\n')
            sg = root / 'sys/class/scsi_generic/sg0'
            sg.mkdir(parents=True)
            (sg / 'device').symlink_to(scsi_dev, target_is_directory=True)
            dev = root / 'dev'
            dev.mkdir()
            (dev / 'sg0').write_bytes(b'')
            token = b'0123456789abcdef'
            ready = root / 'ready.json'
            server = bridge_server.start_server(
                write=False, port=0, token=token, ready_file=ready,
                sysfs_usb_root=bus, sysfs_scsi=root / 'sys/class/scsi_generic',
                dev_root=dev, serve_forever=False)
            import json
            info = json.loads(ready.read_text())
            self.assertEqual(info['token'], token.hex())
            self.assertEqual(info['sg'], 'sg0')
            self.assertFalse(info['write'])
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def exchange(token_value, direction, cdb, size, payload=b''):
                    header = bridge_server.HEADER.pack(
                        bridge_server.MAGIC, token_value, direction, len(cdb), size,
                        3000, cdb.ljust(16, b'\0'))
                    with socket.create_connection(('127.0.0.1', info['port']), timeout=2) as sock:
                        sock.sendall(header + (payload if direction == 0 else b''))
                        raw = sock.recv(20)
                        magic, error, status, rsize, sense_size = bridge_server.REPLY.unpack(raw)
                        rest = b''
                        need = sense_size + (rsize if direction == 1 else 0)
                        while len(rest) < need:
                            chunk = sock.recv(need - len(rest))
                            if not chunk:
                                break
                            rest += chunk
                        return magic, error, status, rsize, sense_size, rest
                # Wrong token is denied before reading payload.
                self.assertEqual(exchange(bytes(16), 1, b'\x12\x00\x00\x00\x24\x00', 36)[1], 13)
                # Non-vendor write at a raw disk opcode is denied.
                self.assertEqual(exchange(token, 0, b'\x2a\x00\x00\x00\x00\x00\x00\x00', 16,
                                          bytes(16))[1], 13)
                # Flash-changing vendor opcode denied on read-only bridge.
                self.assertEqual(exchange(token, 0, b'\xfb\x01\x00\x00', 16,
                                          bytes(16))[1], 13)
                # Allowed read reaches SG_IO on regular fixture file (ioctl
                # fails -> protocol error 5, not guard denial 13).
                result = exchange(token, 1, b'\x12\x00\x00\x00\x24\x00', 36)
                self.assertEqual(result[1], 5)
            finally:
                server.shutdown()
                server.server_close()
                server.bridge.close()
                thread.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
