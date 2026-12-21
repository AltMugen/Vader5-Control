"""Windows-native and Linux-Wine platform adapters for the official updater."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

from . import constants, console, hid, linux_storage, usb


class PlatformError(RuntimeError):
    pass


class TransitionError(PlatformError):
    pass


class BridgeError(PlatformError):
    pass


def _find_unique_pair(devices, vendor, product):
    matches = [d for d in devices if d.vendor == vendor and d.product == product]
    if not matches:
        return None
    if len(matches) != 1:
        raise TransitionError(
            f'multiple {vendor:04x}:{product:04x} USB devices present')
    return matches[0]


class LinuxPlatform:
    needs_bridge = True
    name = 'linux'

    def __init__(self, kit, *, sysfs_root=Path('/sys'), dev_root=Path('/dev'),
                 proxy_dll=None, sleep=time.sleep, runner=subprocess.run,
                 wine='wine', wineprefix=None, hid_endpoint_factory=None,
                 work_parent=None, console_timeout=240, usb_timeout=45):
        self.kit = kit
        self.sysfs_root = Path(sysfs_root)
        self.dev_root = Path(dev_root)
        self.usb_root = self.sysfs_root / 'bus/usb/devices'
        self.hid_class = self.sysfs_root / 'class/hidraw'
        self.scsi_class = self.sysfs_root / 'class/scsi_generic'
        self.scsi_host_class = self.sysfs_root / 'class/scsi_host'
        self.usb_drivers = self.sysfs_root / 'bus/usb/drivers'
        self.proxy_dll = Path(proxy_dll) if proxy_dll else None
        self.sleep = sleep
        self.runner = runner
        self.wine = wine
        self.wineprefix = wineprefix
        self.console_timeout = console_timeout
        self.usb_timeout = usb_timeout
        self.work_parent = Path(work_parent) if work_parent else None
        self._hid_factory = hid_endpoint_factory

    def close(self):
        pass

    def _hid_endpoints(self):
        if self._hid_factory is not None:
            return self._hid_factory()
        return hid.discover_linux_hidraw(self.hid_class, self.dev_root)

    def open_controller(self):
        endpoints = self._hid_endpoints()
        if not endpoints:
            raise PlatformError('Vader 5 Pro vendor HID interface not found')
        if len(endpoints) != 1:
            raise PlatformError('multiple Flydigi vendor HID interfaces found; refusing to choose')
        device_path, hidraw_path = endpoints[0]
        endpoint = hid.LinuxHidEndpoint(device_path, hidraw_path)
        endpoint.open()
        session = hid.ControllerSession(endpoint)
        try:
            session.probe_info()
        except BaseException:
            session.close()
            raise
        return session

    def usb_devices(self):
        return usb.discover_linux(self.usb_root)

    def wait_br23_transition(self, *, timeout=None, poll=0.25):
        timeout = timeout if timeout is not None else self.usb_timeout
        deadline = time.monotonic() + timeout
        saw_intermediate = False
        last_error = None
        while time.monotonic() < deadline:
            try:
                devices = self.usb_devices()
            except Exception as exc:
                devices = []
                last_error = exc
            target = _find_unique_pair(devices, *constants.BOOTLOADER_VID_PID)
            if target is not None:
                return {'port': target.port, 'saw_intermediate': saw_intermediate}
            if _find_unique_pair(devices, *constants.SWITCH_VID_PID) is not None:
                saw_intermediate = True
            self.sleep(poll)
        raise TransitionError(
            'SI bootloader 4c4a:2342 BR23 UBOOT1.00 did not appear. '
            'If Linux reports xHCI descriptor read error -75, retry through a '
            'USB-C OTG hub; the updater can also rescan/rebind only this target '
            'USB Mass Storage interface to usb-storage.'
            + (f' ({last_error})' if last_error else ''))

    def ensure_br23_storage(self, port=None):
        try:
            self._bridge_target(port)
            return []
        except Exception as first_error:
            try:
                actions = linux_storage.repair_br23_storage(
                    sysfs_usb_root=self.usb_root,
                    sysfs_bus_usb_drivers=self.usb_drivers,
                    sysfs_class=self.sysfs_root / 'class',
                    port=port, execute=True)
            except Exception as repair_error:
                raise PlatformError(
                    f'BR23 storage node unavailable ({first_error}); repair refused: '
                    f'{repair_error}') from repair_error
            # Give udev a moment to create the sg node after bind/rescan.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    self._bridge_target(port)
                    return actions
                except Exception:
                    self.sleep(0.25)
            raise PlatformError('BR23 SCSI node still unavailable after scoped repair')
        raise AssertionError('unreachable')

    def _bridge_target(self, port=None):
        from .linux_bridge import server as bridge_server
        return bridge_server.find_target(self.usb_root, self.scsi_class,
                                         self.dev_root, requested_port=port)

    def start_bridge(self, *, write=True, port=None):
        if self.proxy_dll is None or not Path(self.proxy_dll).is_file():
            raise BridgeError('Linux Wine bridge proxy DLL is missing; run the local build first')
        return BridgeProcess(self, write=write, target_port=port)

    def wait_controller_info(self, timeout=45, poll=0.5, predicate=None):
        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            try:
                with self.open_controller() as ctrl:
                    if predicate is None or predicate(ctrl.info):
                        return ctrl.info
                    last_error = PlatformError('controller returned unexpected versions')
            except Exception as exc:
                last_error = exc
            self.sleep(poll)
        raise TransitionError(
            f'controller did not return as 37d7:2401 DeviceType 130 ({last_error})')

    def run_console(self, phase, asset, *, bridge=None, timeout=None):
        if self.proxy_dll is None:
            raise PlatformError('Linux Wine proxy DLL path is required')
        timeout = timeout or self.console_timeout
        parent = str(self.work_parent) if self.work_parent else None
        if parent:
            Path(parent).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='vader5-fw-', dir=parent) as workdir:
            return console.run_wine_console(
                self.kit, phase, asset, workdir, self.proxy_dll,
                bridge=bridge, timeout=timeout, runner=self.runner,
                wine=self.wine, prefix=self.wineprefix)


class WindowsPlatform:
    needs_bridge = False
    name = 'windows'

    def __init__(self, kit, *, api=None, api_factory=None, sleep=time.sleep,
                 runner=subprocess.run, usb_runner=subprocess.run,
                 console_timeout=240, usb_timeout=45):
        self.kit = kit
        self._api = api
        self._api_factory = api_factory
        self.sleep = sleep
        self.runner = runner
        self.usb_runner = usb_runner
        self.console_timeout = console_timeout
        self.usb_timeout = usb_timeout

    def close(self):
        pass

    def api(self):
        if self._api is None:
            if self._api_factory is not None:
                self._api = self._api_factory()
            else:
                self._api = hid.WindowsHidApi(self.kit.hidapi)
        return self._api

    def open_controller(self):
        endpoints = self.api().endpoints()
        if not endpoints:
            raise PlatformError('Vader 5 Pro vendor HID interface not found')
        if len(endpoints) != 1:
            raise PlatformError('multiple Flydigi vendor HID interfaces found; refusing to choose')
        endpoint = hid.WindowsHidEndpoint(self.api(), endpoints[0][1])
        endpoint.open()
        session = hid.ControllerSession(endpoint)
        try:
            session.probe_info()
        except BaseException:
            session.close()
            raise
        return session

    def usb_devices(self):
        return usb.discover_windows(runner=self.usb_runner)

    def wait_br23_transition(self, *, timeout=None, poll=0.25):
        timeout = timeout if timeout is not None else self.usb_timeout
        deadline = time.monotonic() + timeout
        saw_intermediate = False
        while time.monotonic() < deadline:
            devices = self.usb_devices()
            target = _find_unique_pair(devices, *constants.BOOTLOADER_VID_PID)
            if target is not None:
                return {'port': target.port, 'saw_intermediate': saw_intermediate}
            if _find_unique_pair(devices, *constants.SWITCH_VID_PID) is not None:
                saw_intermediate = True
            self.sleep(poll)
        raise TransitionError('SI bootloader 4c4a:2342 BR23 UBOOT1.00 did not appear')

    def ensure_br23_storage(self, port=None):
        return []

    def start_bridge(self, **kwargs):
        return None

    def wait_controller_info(self, timeout=45, poll=0.5, predicate=None):
        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            try:
                with self.open_controller() as ctrl:
                    if predicate is None or predicate(ctrl.info):
                        return ctrl.info
                    last_error = PlatformError('controller returned unexpected versions')
            except Exception as exc:
                last_error = exc
            self.sleep(poll)
        raise TransitionError(
            f'controller did not return as 37d7:2401 DeviceType 130 ({last_error})')

    def run_console(self, phase, asset, *, bridge=None, timeout=None):
        return console.run_native_console(
            self.kit, phase, asset, timeout=timeout or self.console_timeout,
            runner=self.runner)


class BridgeProcess:
    """Subprocess wrapper for the scoped Linux SG_IO bridge."""

    def __init__(self, platform, *, write=True, target_port=None, timeout=15,
                 poll=0.1):
        self.platform = platform
        self.write = write
        self.target_port = target_port
        self.timeout = timeout
        self.poll = poll
        self.process = None
        self.ready_path = None
        self.log_path = None
        self.log_file = None
        self.info = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()

    def start(self):
        token = secrets.token_bytes(16)
        self.ready_path = Path(tempfile.mkstemp(prefix='vader5-bridge-ready-')[1])
        self.ready_path.unlink()
        fd, log_name = tempfile.mkstemp(prefix='vader5-bridge-', suffix='.log')
        os.close(fd)
        self.log_path = Path(log_name)
        self.log_file = self.log_path.open('wb')
        package_root = Path(__file__).resolve().parents[1]
        env = dict(os.environ)
        env['PYTHONPATH'] = str(package_root) + (
            os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
        command = [
            sys.executable, '-m', 'vader5_factory_updater.linux_bridge.server',
            '--port', '0', '--token', token.hex(),
            '--ready-file', str(self.ready_path),
            '--sysfs-usb', str(self.platform.usb_root),
            '--sysfs-scsi', str(self.platform.scsi_class),
            '--dev-root', str(self.platform.dev_root),
        ]
        if self.write:
            command.append('--write')
        if self.target_port:
            command += ['--usb-port', self.target_port]
        self.process = subprocess.Popen(command, cwd=str(package_root), env=env,
                                        stdout=self.log_file, stderr=self.log_file)
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.ready_path.exists():
                try:
                    info = json.loads(self.ready_path.read_text(encoding='utf-8'))
                    if info.get('token') != token.hex():
                        raise BridgeError('bridge token mismatch in ready file')
                    self.info = info
                    return info
                except ValueError:
                    pass
            if self.process.poll() is not None:
                self.log_file.flush()
                text = self.log_path.read_text(encoding='utf-8', errors='replace')
                self.stop()
                raise BridgeError(f'bridge exited early: {text.strip()}')
            time.sleep(self.poll)
        self.stop()
        raise BridgeError('bridge did not become ready')

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            self.process = None
        if self.log_file is not None:
            self.log_file.close()
            self.log_file = None
        if self.log_path is not None:
            try:
                self.log_path.unlink(missing_ok=True)
            except OSError:
                pass
            self.log_path = None
        if self.ready_path is not None:
            try:
                self.ready_path.unlink(missing_ok=True)
            except OSError:
                pass
            self.ready_path = None
