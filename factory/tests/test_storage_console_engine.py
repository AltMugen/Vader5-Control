import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5_factory_updater import constants, console, linux_storage, planner, platforms, protocol, updater
from vader5_factory_updater.kit import KitError


@unittest.skipUnless(sys.platform.startswith("linux"),"Linux sysfs USB storage repair")
class LinuxStorageTests(unittest.TestCase):
    def build_tree(self, root):
        usb = root / 'sys/bus/usb/devices'
        real = root / 'sys/devices/usb1/4-1'
        real.mkdir(parents=True)
        (real / 'idVendor').write_text('4c4a\n')
        (real / 'idProduct').write_text('2342\n')
        usb.mkdir(parents=True)
        (usb / '4-1').symlink_to(real, target_is_directory=True)
        iface = real / '4-1:1.0'
        iface.mkdir()
        (iface / 'bInterfaceClass').write_text('08\n')
        (usb / '4-1:1.0').symlink_to(iface, target_is_directory=True)
        drivers = root / 'sys/bus/usb/drivers'
        wrong = drivers / 'wrong'
        wrong.mkdir(parents=True)
        (wrong / 'unbind').write_text('')
        (wrong / '4-1:1.0').symlink_to(iface, target_is_directory=True)
        storage = drivers / 'usb-storage'
        storage.mkdir(parents=True)
        (storage / 'bind').write_text('')
        # Two SCSI hosts: only host0 belongs to the target USB port.
        target_host = real / '4-1:1.0/host0'
        target_host.mkdir(parents=True)
        (target_host / 'scan').write_text('')
        cls_host = root / 'sys/class/scsi_host'
        cls_host.mkdir(parents=True)
        (cls_host / 'host0').symlink_to(target_host, target_is_directory=True)
        other_host = root / 'sys/devices/usb1/8-1/host1'
        other_host.mkdir(parents=True)
        (other_host / 'scan').write_text('ORIGINAL')
        (cls_host / 'host1').symlink_to(other_host, target_is_directory=True)
        return root

    def test_scoped_repair_only_touches_target_mass_storage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.build_tree(Path(tmp))
            kwargs = dict(sysfs_usb_root=root / 'sys/bus/usb/devices',
                          sysfs_bus_usb_drivers=root / 'sys/bus/usb/drivers',
                          sysfs_class=root / 'sys/class')
            actions = linux_storage.repair_br23_storage(**kwargs, execute=False)
            self.assertEqual(actions[0][0], 'unbind')
            self.assertIn(('bind', 'usb-storage', '4-1:1.0'), actions)
            self.assertIn(('rescan', 'host0', '- - -'), actions)
            self.assertNotIn('host1', [a[1] for a in actions])
            # Dry run wrote nothing.
            self.assertEqual((root / 'sys/class/scsi_host/host1/scan').read_text(), 'ORIGINAL')
            done = linux_storage.repair_br23_storage(**kwargs, execute=True)
            self.assertEqual((root / 'sys/bus/usb/drivers/wrong/unbind').read_text(), '4-1:1.0')
            self.assertEqual((root / 'sys/bus/usb/drivers/usb-storage/bind').read_text(), '4-1:1.0')
            self.assertEqual((root / 'sys/class/scsi_host/host0/scan').read_text(), '- - -')
            self.assertEqual((root / 'sys/class/scsi_host/host1/scan').read_text(), 'ORIGINAL')
            self.assertTrue(done)

    def test_missing_or_ambiguous_br23_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(linux_storage.StorageRepairError, 'not found'):
                linux_storage.repair_br23_storage(
                    sysfs_usb_root=root / 'nope', sysfs_class=root / 'class')
        with tempfile.TemporaryDirectory() as tmp:
            root = self.build_tree(Path(tmp))
            second = root / 'sys/devices/usb1/9-1'
            second.mkdir(parents=True)
            (second / 'idVendor').write_text('4c4a\n')
            (second / 'idProduct').write_text('2342\n')
            (root / 'sys/bus/usb/devices/9-1').symlink_to(second, target_is_directory=True)
            with self.assertRaisesRegex(linux_storage.StorageRepairError, 'more than one'):
                linux_storage.repair_br23_storage(
                    sysfs_usb_root=root / 'sys/bus/usb/devices',
                    sysfs_bus_usb_drivers=root / 'sys/bus/usb/drivers',
                    sysfs_class=root / 'sys/class')


class ConsoleTests(unittest.TestCase):
    def test_firmware_console_arguments_match_official(self):
        for phase, module, chip in ((constants.PHASES[0], '2', '9'),
                                    (constants.PHASES[1], '1', '2'),
                                    (constants.PHASES[2], '0', '5'),
                                    (constants.RECEIVER_PHASE, '6', '2')):
            args = console.console_arguments(phase, '/tmp/image.bin')
            self.assertEqual(args[:4], ['--device_id', 'f5', '--chip_module', module])
            self.assertEqual(args[4], '--chip_type')
            self.assertEqual(args[5], chip)
            self.assertEqual(args[6:8], ['--url', '/tmp/image.bin'])
            self.assertEqual(args[8:], ['--vendor_id', '37d7', '--product_id', '2401'])

    def test_native_console_uses_resolved_local_path_without_wine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);exe=root/'FirmwareConsole.exe';exe.write_bytes(b'fake');asset=root/'F5 Main image.bin';asset.write_bytes(b'fake')
            kit=SimpleNamespace(firmware_console=exe);seen={}
            def runner(cmd,cwd=None,env=None,timeout=None):
                seen.update(cmd=cmd,cwd=cwd,env=env,timeout=timeout)
                return SimpleNamespace(returncode=0,stdout='Upgrade Completed Successfully!',stderr='')
            result=console.run_native_console(kit,constants.PHASES[0],asset,runner=runner)
            self.assertTrue(result.success)
            self.assertEqual(seen['cmd'],[str(exe),*console.console_arguments(constants.PHASES[0],str(asset.resolve()))])
            self.assertEqual(seen['cwd'],str(exe.parent));self.assertNotIn('wine',seen['cmd'])

    def test_console_output_and_flags_fail_closed(self):
        ok = console.check_console_output(0, 'Progress: 50%\nProgress: 100%\nUpgrade Completed Successfully!\n', '')
        self.assertTrue(ok.success)
        self.assertEqual(ok.progress, (50, 100))
        for rc, out, err in ((1, 'Upgrade Completed Successfully!', ''),
                             (0, 'Upgrade failed', ''),
                             (0, 'Progress: 100%', ''),
                             (0, 'success', 'warning'),
                             (0, 'success failed', '')):
            self.assertFalse(console.check_console_output(rc, out, err).success)
        fake = SimpleNamespace(returncode=0, stdout='Upgrade Completed Successfully!', stderr='')
        seen = {}
        def runner(cmd, cwd=None, env=None, timeout=None):
            seen.update(cmd=cmd, cwd=cwd, env=env, timeout=timeout)
            return fake
        result = console.run_console_command(['FirmwareConsole.exe'], cwd='/tmp',
                                             env={'A': '1'}, timeout=12, runner=runner)
        self.assertTrue(result.success)
        self.assertEqual(seen['cmd'], ['FirmwareConsole.exe'])
        def timeout_runner(*a, **k):
            raise subprocess.TimeoutExpired(a[0], k.get('timeout'))
        with self.assertRaisesRegex(console.ConsoleError, 'timed out'):
            console.run_console_command(['x'], timeout=3, runner=timeout_runner)

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux Wine Z: mapping")
    def test_wine_command_env_proxy_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            kit_root = tmp / 'kit'
            kit_root.mkdir()
            (kit_root / 'FirmwareConsole.exe').write_bytes(b'exe')
            (kit_root / 'jl_firmware_upgrade_x64.dll').write_bytes(b'official')
            proxy = tmp / 'proxy.dll'
            proxy.write_bytes(b'proxy')
            def copy_tree(d):
                Path(d).mkdir(parents=True, exist_ok=True)
                Path(d, 'FirmwareConsole.exe').write_bytes(b'exe')
                Path(d, 'jl_firmware_upgrade_x64.dll').write_bytes(b'official')
                return Path(d)
            fake_kit = SimpleNamespace(root=kit_root, firmware_tree_copy=copy_tree,
                                       firmware_console=kit_root / 'FirmwareConsole.exe')
            work = tmp / 'work'
            with patch.object(console, 'verify_file', return_value='x'):
                args, env, cwd = console.wine_command(
                    fake_kit, constants.PHASES[0], tmp / 'asset.ufw', work, proxy,
                    bridge={'port': 12345, 'token': 'ab' * 16, 'drive': 'E'},
                    wine='wine64', prefix=tmp / 'prefix')
            self.assertEqual(args[0], 'wine64')
            self.assertEqual(args[1], str(work / 'FirmwareConsole.exe'))
            self.assertEqual(args[2:9], ['--device_id', 'f5', '--chip_module', '2',
                                         '--chip_type', '9', '--url'])
            self.assertTrue(args[9].startswith('Z:\\'))
            self.assertEqual(env['DOTNET_SYSTEM_GLOBALIZATION_INVARIANT'], '1')
            self.assertEqual(env['WINEDEBUG'], '-all')
            self.assertEqual(env['VADER5_BRIDGE_PORT'], '12345')
            self.assertEqual(env['VADER5_BRIDGE_TOKEN'], 'ab' * 16)
            self.assertEqual(env['VADER5_BRIDGE_DRIVE'], 'E')
            self.assertEqual(env['WINEPREFIX'], str(tmp / 'prefix'))
            self.assertTrue((work / 'jl_firmware_upgrade_x64.orig.dll').is_file())
            self.assertEqual((work / 'jl_firmware_upgrade_x64.dll').read_bytes(), b'proxy')


class FakeSession:
    def __init__(self, info, switches):
        self.info = info
        self.switches = switches

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def send_switch(self, module):
        self.switches.append(module)


class FakeKit:
    def __init__(self, assets_dir, fail_asset=None):
        self.assets_dir = Path(assets_dir)
        self.fail_asset = fail_asset
        self.assets = []

    def asset_path(self, phase):
        self.assets.append(phase['asset'])
        if self.fail_asset and phase['asset'] == self.fail_asset:
            raise KitError('bad asset')
        path = self.assets_dir / Path(phase['asset']).name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(phase['name'].encode())
        return path


class FakePlatform:
    needs_bridge = True

    def __init__(self, states, *, console_fail=None, bridge_used=True,
                 after_states=None, repair_actions=None, fail_postcheck=False):
        self.states = list(states)
        self.after_states = list(after_states or [])
        self.switches = []
        self.consoles = []
        self.sleeps = []
        self.bridge_started = []
        self.bridge_stopped = 0
        self.repair_calls = []
        self.console_fail = console_fail
        self.fail_postcheck = fail_postcheck
        self.repair_actions = repair_actions or []
        self.console_infos = []

    def close(self):
        pass

    def open_controller(self):
        state = self.states.pop(0) if self.states else self.last_state
        self.last_state = state
        return FakeSession(state, self.switches)

    def read_info(self):
        with self.open_controller() as ctrl:
            return ctrl.info

    def wait_br23_transition(self, timeout=None):
        return {'port': '4-1', 'saw_intermediate': True}

    def ensure_br23_storage(self, port=None):
        self.repair_calls.append(port)
        return self.repair_actions

    def start_bridge(self, *, write=True, port=None):
        platform = self
        class Bridge:
            def __enter__(self):
                info = {'port': 43210, 'token': 'cd' * 16, 'drive': 'D', 'write': write}
                platform.bridge_started.append((write, port, info))
                return info
            def __exit__(self, *args):
                platform.bridge_stopped += 1
        return Bridge()

    def sleep(self, seconds):
        self.sleeps.append(seconds)

    def run_console(self, phase, asset, bridge=None):
        self.consoles.append((phase['name'], asset, bridge))
        if self.console_fail == phase['name']:
            raise console.ConsoleError('mock failure')
        self.console_infos.append(self.last_state)

    def wait_controller_info(self, timeout=45, predicate=None):
        if self.fail_postcheck:
            return self.last_state
        state = self.after_states.pop(0)
        if predicate is not None and not predicate(state):
            raise platforms.TransitionError('mock target versions missing')
        self.last_state = state
        return state


def legacy_info(main=0x7154, si=0x3605, rf=0x1048, dongle=0x0485,
                connection=1, gpa6=False, features=None):
    return protocol.DeviceInfo(130, connection, main, dongle, si, 0, 0, 0, rf,
                               5, False, 0x27 if gpa6 and features is None else (features or 0),
                               gpa6)


class EngineTests(unittest.TestCase):
    def test_full_order_si_rf_main_bridge_only_for_si(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = FakeKit(tmp)
            si = legacy_info(si=0x3517, rf=0x1024, main=0x7154,
                             dongle=0x0467)
            post_si = legacy_info(si=0x3605, rf=0x1024, main=0x7154, dongle=0x0467)
            post_rf = legacy_info(si=0x3605, rf=0x1048, main=0x7154, dongle=0x0467)
            target = legacy_info(si=0x3605, rf=0x1048, main=0x7228, dongle=0x0485,
                                 gpa6=True, connection=0)
            # open_controller calls: initial read, live-before-switch x3; wait
            # after each phase returns supplied states.
            platform = FakePlatform([si, si, post_si, post_rf],
                                    after_states=[post_si, post_rf, target],
                                    repair_actions=['rescan'])
            events = []
            engine = updater.UpdaterEngine(kit, platform, console_delay=2,
                                           progress=events.append)
            final, phases = engine.run_controller()
            self.assertEqual([p['name'] for p in phases], ['si', 'rf', 'main'])
            self.assertEqual(platform.switches, [2, 1, 0])
            self.assertEqual([c[0] for c in platform.consoles], ['si', 'rf', 'main'])
            self.assertTrue(platform.bridge_started[0][0])
            self.assertEqual(platform.bridge_started[0][1], '4-1')
            self.assertIsNotNone(platform.consoles[0][2])
            self.assertIsNone(platform.consoles[1][2])
            self.assertIsNone(platform.consoles[2][2])
            self.assertEqual(platform.bridge_stopped, 1)
            self.assertEqual(platform.repair_calls, ['4-1'])
            self.assertEqual(platform.sleeps, [2, 2, 2])
            self.assertEqual(final, target)
            self.assertEqual(kit.assets, [p['asset'] for p in constants.PHASES])

    def test_console_failure_stops_without_later_phases(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = FakeKit(tmp)
            si = legacy_info(si=0x3518, rf=0x1024)
            platform = FakePlatform([si, si], console_fail='si')
            engine = updater.UpdaterEngine(kit, platform, console_delay=0)
            with self.assertRaises(console.ConsoleError):
                engine.run_controller()
            self.assertEqual(platform.switches, [2])
            self.assertEqual([c[0] for c in platform.consoles], ['si'])
            self.assertEqual(platform.bridge_stopped, 1)

    def test_wrong_postcheck_and_new_main_old_si_refused_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = FakeKit(tmp)
            si = legacy_info(si=0x3517, rf=0x1024)
            platform = FakePlatform([si, si], fail_postcheck=True)
            engine = updater.UpdaterEngine(kit, platform, console_delay=0)
            with self.assertRaises(updater.UpdateError):
                engine.run_controller()
            self.assertEqual(platform.switches, [2])
            self.assertEqual(len(platform.consoles), 1)
            dangerous = legacy_info(main=0x7228, si=0x3517, rf=0x1048,
                                    gpa6=True, connection=0)
            platform = FakePlatform([dangerous])
            engine = updater.UpdaterEngine(kit, platform, console_delay=0)
            before_assets = list(kit.assets)
            with self.assertRaisesRegex(planner.PlanError, 'SI'):
                engine.run_controller()
            self.assertEqual(platform.switches, [])
            self.assertEqual(platform.consoles, [])
            self.assertEqual(kit.assets, before_assets)

    def test_receiver_separate_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = FakeKit(tmp)
            old = legacy_info(main=0x7154, dongle=0x0467, connection=2)
            new = legacy_info(main=0x7154, dongle=0x0485, connection=2)
            platform = FakePlatform([old, old], after_states=[new])
            engine = updater.UpdaterEngine(kit, platform, console_delay=0)
            final, phases = engine.run_receiver()
            self.assertEqual([p['name'] for p in phases], ['receiver'])
            self.assertEqual(platform.switches, [6])
            self.assertEqual([c[0] for c in platform.consoles], ['receiver'])
            self.assertEqual(final.dongle, 0x0485)
            self.assertEqual(kit.assets, [constants.RECEIVER_PHASE['asset']])
            # dry run never switches or calls console
            platform = FakePlatform([old])
            engine = updater.UpdaterEngine(kit, platform)
            _, phases = engine.run_receiver(dry_run=True)
            self.assertEqual(len(phases), 1)
            self.assertEqual(platform.switches, [])
            # target receiver is complete
            platform = FakePlatform([new])
            engine = updater.UpdaterEngine(kit, platform)
            _, phases = engine.run_receiver()
            self.assertEqual(phases, [])
            self.assertEqual(platform.switches, [])


if __name__ == '__main__':
    unittest.main()
