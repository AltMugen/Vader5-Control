"""Vendor HID endpoint implementations for task-1 identity/switch operations.

Only the 37d7:2401 vendor collection (usage page ffa0) is selected. Linux uses
hidraw sysfs nodes; Windows uses the official hidapi.dll from the verified kit.
"""
from __future__ import annotations

import ctypes as C
import os
from pathlib import Path
import select
import time

from . import constants, protocol


class HidError(RuntimeError):
    pass


def discover_linux_hidraw(sysfs_class=Path('/sys/class/hidraw'), dev_root=Path('/dev')):
    result = []
    root = Path(sysfs_class)
    if not root.is_dir():
        return result
    for entry in sorted(root.glob('*'), key=lambda p: p.name):
        try:
            hid = entry / 'device'
            uevent = (hid / 'uevent').read_text(encoding='utf-8')
            descriptor = (hid / 'report_descriptor').read_bytes()
            dev = Path(dev_root) / entry.name
            if ('HID_ID=0003:000037D7:00002401' in uevent and
                    descriptor.startswith(b'\x06\xa0\xff') and dev.exists()):
                result.append((str(hid.resolve()), str(dev)))
        except OSError:
            continue
    return result


class LinuxHidEndpoint:
    def __init__(self, device_path, hidraw_path):
        self.device_path = str(device_path)
        self.path = str(hidraw_path)
        self.fd = None

    def open(self):
        try:
            self.fd = os.open(self.path, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
        except OSError as exc:
            raise HidError(f'cannot open {self.path}: {exc}') from exc
        return self

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *args):
        self.close()

    def write_legacy(self, packet):
        if len(packet) != 32:
            raise ValueError('legacy packet is 32 bytes')
        if self.fd is None:
            raise HidError('HID endpoint is closed')
        if os.write(self.fd, packet) != len(packet):
            raise HidError('short legacy HID write')

    def write_gpa6(self, frame):
        if len(frame) != 32:
            raise ValueError('GPA6 body is 32 bytes')
        if self.fd is None:
            raise HidError('HID endpoint is closed')
        data = b'\x00' + frame
        if os.write(self.fd, data) != len(data):
            raise HidError('short GPA6 HID write')

    def read(self, timeout):
        if self.fd is None:
            raise HidError('HID endpoint is closed')
        ready = select.select([self.fd], [], [], max(0, timeout))[0]
        if not ready:
            return b''
        try:
            return os.read(self.fd, 64)
        except BlockingIOError:
            return b''


class HIDInfo(C.Structure):
    pass


HIDInfo._fields_ = [
    ('path', C.c_char_p), ('vendor_id', C.c_ushort), ('product_id', C.c_ushort),
    ('serial_number', C.c_wchar_p), ('release_number', C.c_ushort),
    ('manufacturer_string', C.c_wchar_p), ('product_string', C.c_wchar_p),
    ('usage_page', C.c_ushort), ('usage', C.c_ushort), ('interface_number', C.c_int),
    ('bus_type', C.c_int), ('next', C.POINTER(HIDInfo)),
]


class WindowsHidApi:
    def __init__(self, dll_path):
        self.dll_path = str(dll_path)
        try:
            self.lib = C.CDLL(self.dll_path)
        except OSError as exc:
            raise HidError(f'cannot load hidapi.dll: {exc}') from exc
        self.lib.hid_init.restype = C.c_int
        self.lib.hid_init.argtypes = []
        self.lib.hid_enumerate.restype = C.POINTER(HIDInfo)
        self.lib.hid_enumerate.argtypes = [C.c_ushort, C.c_ushort]
        self.lib.hid_free_enumeration.argtypes = [C.POINTER(HIDInfo)]
        self.lib.hid_open_path.restype = C.c_void_p
        self.lib.hid_open_path.argtypes = [C.c_char_p]
        self.lib.hid_close.argtypes = [C.c_void_p]
        self.lib.hid_write.restype = C.c_int
        self.lib.hid_write.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t]
        self.lib.hid_read_timeout.restype = C.c_int
        self.lib.hid_read_timeout.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.c_int]
        if self.lib.hid_init() < 0:
            raise HidError('hidapi init failed')

    def endpoints(self):
        head = self.lib.hid_enumerate(constants.VENDOR_ID, constants.PRODUCT_ID)
        result = []
        try:
            item = head
            while item:
                info = item.contents
                if (info.path and info.usage_page == 0xffa0 and info.usage == 1):
                    path = info.path.decode('utf-8', errors='replace')
                    result.append((path, path))
                item = info.next
        finally:
            self.lib.hid_free_enumeration(head)
        return sorted(set(result))


class WindowsHidEndpoint:
    def __init__(self, api, path):
        self.api = api
        self.path = path
        self.handle = None

    def open(self):
        self.handle = self.api.lib.hid_open_path(self.path.encode('utf-8'))
        if not self.handle:
            raise HidError('cannot open vendor HID interface')
        return self

    def close(self):
        if self.handle:
            self.api.lib.hid_close(self.handle)
            self.handle = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *args):
        self.close()

    def write_legacy(self, packet):
        # Existing Vader Windows transport sends report ID 0 + 32 data bytes.
        data = bytes(packet) + b'\x00'
        self._write(data)

    def write_gpa6(self, frame):
        data = b'\x00' + bytes(frame)
        self._write(data)

    def _write(self, data):
        if len(data) != 33:
            raise ValueError('Windows HID write expects 33 bytes')
        buf = C.create_string_buffer(data)
        if self.api.lib.hid_write(self.handle, buf, len(data)) != len(data):
            raise HidError('HID write failed')

    def read(self, timeout):
        buf = C.create_string_buffer(64)
        count = self.api.lib.hid_read_timeout(
            self.handle, buf, 64, max(1, int(timeout * 1000)))
        if count < 0:
            raise HidError('HID read failed')
        return buf.raw[:count]


class ControllerSession:
    """Read-only identity helper plus the official SwitchUsb request."""

    def __init__(self, endpoint, info=None):
        self.endpoint = endpoint
        self.info = info

    def close(self):
        self.endpoint.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    @staticmethod
    def _parse_reply(data):
        if not data:
            return None
        try:
            return protocol.parse_info_reply(data)
        except protocol.ProtocolError:
            return None

    def _wait_info(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data = self.endpoint.read(max(0, deadline - time.monotonic()))
            if not data:
                continue
            info = self._parse_reply(data)
            if info is not None:
                return info
        return None

    def probe_info(self, legacy_timeout=0.4, gpa6_timeout=1.0):
        if self.info is not None:
            return self.info
        self.endpoint.write_legacy(protocol.legacy_packet(0x01))
        info = self._wait_info(legacy_timeout)
        if info is None:
            self.endpoint.write_gpa6(protocol.gpa6_frame(0x01))
            info = self._wait_info(gpa6_timeout)
        if info is None:
            raise HidError('controller did not answer command 1')
        self.info = info
        return info

    def send_switch(self, module):
        self.endpoint.write_legacy(protocol.switch_request(module))
