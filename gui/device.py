"""Short-lived Linux HID sessions, independent of SDL controller visibility.

Only the known Vader 5 receiver vendor interface is selected. Windows can
reuse protocol.py while supplying its own HID transport. No service is started.
Legacy 7.1.x.x uses the original report layout; Vader 5 Pro 7.2.2.8 speaks
GPA6 on the same unnumbered vendor interface.
"""
import os
if os.name != 'nt':
    import fcntl
from pathlib import Path
import select
import struct
import time
import zlib
from protocol import (AccessStatus, DeviceInfo, DeviceError, command_packet,
                      normalize_reply, firmware_string, rumble_payload,
                      gpa6_frame, parse_gpa6_reply, gpa6_frame_from_payload,
                      gpa6_state_payload, gpa6_ram_query_payload)


def endpoints():
    if os.name == 'nt':
        from hid_windows import endpoints as windows_endpoints
        return windows_endpoints()
    result = []
    for entry in sorted(Path('/sys/class/hidraw').glob('*')):
        try:
            hid = entry / 'device'
            if ('HID_ID=0003:000037D7:00002401' in (hid / 'uevent').read_text(encoding='utf-8') and
                    (hid / 'report_descriptor').read_bytes().startswith(b'\x06\xa0\xff')):
                result.append((str(hid.resolve()), '/dev/' + entry.name))
        except OSError:
            continue
    return result


def legacy_access_qualified(info):
    """Only legacy Vader 5 Pro (F5) protocol 7.1.4.1–7.1.x."""
    version=info.get('firmware_value')
    access=info.get('access')
    return (info.get('dialect')=='legacy' and info.get('device_type')==130
            and type(version) is int and 0x7141<=version<0x7200
            and info.get('access_writable') is True
            and info.get('connection') in ('USB','USB receiver')
            and bool(info.get('device')) and isinstance(access, AccessStatus)
            and len(access.flags)==5 and all(v in (0,1) for v in access.flags)
            and access.enabled==bool(access.flags[4]))


def legacy_access_identity(info):
    return tuple(info.get(key) for key in ('device','dialect','device_type','connection',
        'firmware_value','receiver_firmware','board_firmware','aux_firmware',
        'radio_firmware','features'))


class Session:
    def __init__(self, device=None):
        self.fd = self.lock = None
        self.transport = None
        self.dialect = None
        candidates = endpoints()
        if device:
            candidates = [c for c in candidates if c[0] == device]
        if not candidates:
            raise DeviceError('rgb_missing')
        if len(candidates) != 1:
            raise DeviceError('rgb_multiple')
        self.device, path = candidates[0]
        if os.name == 'nt':
            from hid_windows import Transport
            self.transport = Transport(path)
            return
        runtime = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp'))
        try:
            # Serialize vendor operations across processes.
            self.lock = os.open(runtime / ('vader5-rgb-%d.lock' % os.getuid()),
                                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        except BlockingIOError as e:
            self.close()
            raise DeviceError('rgb_busy') from e
        except PermissionError as e:
            self.close()
            raise DeviceError('rgb_permission') from e
        except OSError:
            self.close()
            raise

    def close(self):
        if getattr(self, 'transport', None):
            self.transport.close(); self.transport = None
        for fd in (self.fd, self.lock):
            if fd is not None:
                os.close(fd)
        self.fd = self.lock = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _has_transport(self):
        return getattr(self, 'transport', None) is not None or getattr(self, 'fd', None) is not None

    def _write_bytes(self, data):
        if self.transport is not None:
            self.transport.send(data)
            return
        if os.write(self.fd, data) != len(data):
            raise DeviceError('rgb_write')

    def send(self, command, payload=b''):
        packet = command_packet(command, payload)
        self._last_request = (command, bytes(payload))
        if self.transport is not None:
            self.transport.send(packet)
            return
        if os.write(self.fd, packet) != len(packet):
            raise DeviceError('rgb_write')

    def send_gpa6(self, command, payload=b''):
        # Unnumbered vendor report: report ID 0 placeholder followed by the
        # 32-byte GPA6 body. The Windows transport keeps the 33-byte array.
        self._last_request = (command, bytes(payload))
        self._write_bytes(b'\x00' + gpa6_frame(command, payload))

    def _read_chunk(self, deadline):
        if self.transport is not None:
            timeout = max(0, deadline - time.monotonic())
            return self.transport.receive(timeout)
        if not select.select([self.fd], [], [], max(0, deadline - time.monotonic()))[0]:
            return b''
        try:
            return os.read(self.fd, 64)
        except BlockingIOError:
            return b''

    def response(self, command, timeout=2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data = self._read_chunk(deadline)
            if not data:
                if self.transport is not None:
                    break
                if time.monotonic() >= deadline:
                    break
                continue
            # Ignore unrelated input reports before checking their checksum.
            candidate = data[1:] if len(data) == 33 else data
            if len(candidate) != 32 or candidate[:3] != bytes([0x5a, 0xa5, command]):
                continue
            reply = normalize_reply(data)
            if reply is not None:
                return reply
        raise DeviceError('rgb_timeout', '%02X' % command)

    def response_gpa6(self, command, size, timeout=2, v21=False):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data = self._read_chunk(deadline)
            if not data:
                if self.transport is not None:
                    break
                if time.monotonic() >= deadline:
                    break
                continue
            candidate = data
            if len(candidate) == 33 and candidate[1:3] == b'\x5a\xa5':
                candidate = candidate[1:]
            if len(candidate) < 3 or candidate[:3] != bytes([0x5a, 0xa5, command]):
                continue
            return parse_gpa6_reply(candidate, command, size, v21=v21)
        raise DeviceError('rgb_timeout', '%02X' % command)

    def request(self, command, payload=b'', timeout=2):
        self.send(command, payload)
        return self.response(command, timeout)

    def request_gpa6_frame(self, command, payload=b'', payload_len=0, timeout=2):
        payload = self.request_gpa6_payload(command, payload, payload_len, timeout, v21=False)
        return gpa6_frame_from_payload(command, payload)

    def request_gpa6_payload(self, command, payload=b'', size=0, timeout=2, v21=True):
        # The 7.2.2.8 controller suppresses consecutive identical requests.
        # Interleave a different read-only query; never retry a write command.
        read_only = command in (0x01, 0x03, 0x07, 0x10, 0xa1, 0xa3)
        repeated = getattr(self, '_last_request', None) == (command, bytes(payload))
        if read_only and repeated:
            self._gpa6_read_barrier(command, timeout)
        self.send_gpa6(command, payload)
        try:
            return self.response_gpa6(command, size, timeout=timeout, v21=v21)
        except DeviceError as error:
            if not read_only or repeated or error.key != 'rgb_timeout':
                raise
            self._gpa6_read_barrier(command, timeout)
            self.send_gpa6(command, payload)
            return self.response_gpa6(command, size, timeout=timeout, v21=v21)

    def _gpa6_read_barrier(self, command, timeout):
        other, size = (0x01, 25) if command == 0x07 else (0x07, 6)
        self.send_gpa6(other)
        self.response_gpa6(other, size, timeout=timeout, v21=False)

    def _ensure_dialect(self):
        dialect = getattr(self, 'dialect', None)
        if dialect in ('legacy', 'gpa6'):
            return dialect
        if not self._has_transport():
            # Unit-test doubles without a real handle keep the legacy path.
            self.dialect = 'legacy'
            return 'legacy'
        errors = []
        # Legacy 7.1 replies to command 1; 7.2.2.8 rejects the old request.
        try:
            frame = self.request(0x01, timeout=0.7)
            info = DeviceInfo.parse(frame)
            self.dialect = 'gpa6' if info.gpa6 else 'legacy'
            return self.dialect
        except DeviceError as e:
            errors.append(e)
        except OSError:
            pass
        try:
            frame = self.request_gpa6_frame(0x01, b'', 25, timeout=1.0)
            info = DeviceInfo.parse(frame)
            self.dialect = 'gpa6' if info.gpa6 else 'legacy'
            return self.dialect
        except DeviceError as e:
            errors.append(e)
        except OSError:
            pass
        if errors:
            raise errors[-1]
        raise DeviceError('rgb_timeout', 'dialect probe')

    def access_status(self):
        if self._ensure_dialect() == 'gpa6':
            frame = self.request_gpa6_frame(0x10, b'', 5, timeout=2)
            return AccessStatus.parse_gpa6(frame)
        return AccessStatus.parse(self.request(0x10))

    def protocol_versions(self):
        payload = self.request_gpa6_payload(0x07, b'', 6, timeout=2, v21=False)
        if len(payload) != 6:
            raise DeviceError('device_format')
        return struct.unpack('<3H', payload)

    def gpa6_identity(self):
        """Return the qualified 7.2.2.8 DeviceInfo and command-7 formats.

        Only the verified build is allowed to read/write GPA6 configuration:
        DeviceType 130, main 7.2.2.8, feature mask 0x27 and formats 22/110/10.
        """
        if self._ensure_dialect() != 'gpa6':
            raise DeviceError('rgb_unsupported')
        frame = self.request_gpa6_frame(0x01, b'', 25, timeout=2)
        info = DeviceInfo.parse(frame)
        # Stock 7.2.2.8 and our DYNAMIC_LIGHTING build both keep mask 0x27.
        # Extended lighting is detected only by the read-only A3 record 8.
        if (not info.gpa6 or info.device_type != 130 or info.firmware != 0x7228 or
                info.features != 0x27):
            raise DeviceError('rgb_unsupported')
        versions = self.protocol_versions()
        if versions != (22, 110, 10):
            raise DeviceError('rgb_unsupported')
        return info, versions

    def gpa6_state(self):
        """Active slot (0..3), four slot CRC16s and the global CRC16 (A1)."""
        payload = self.request_gpa6_payload(0xa1, b'', 11, timeout=2, v21=False)
        return gpa6_state_payload(payload)

    def gpa6_record_digest(self, kind, timeout=2):
        """Return (status, slot, length, crc32) for one A3 record kind.

        Unlike gpa6_ram_info(), an application-level rejection (status != 0)
        is returned instead of raised so a newer optional record can be
        probed read-only on stock firmware.
        """
        payload = self.request_gpa6_payload(0xa3, bytes((1, kind)), 10,
                                            timeout=timeout, v21=True)
        if (len(payload) != 10 or payload[0] != 1 or payload[2] != kind):
            raise DeviceError('device_format')
        status, slot = payload[1], payload[3]
        if slot > 3:
            raise DeviceError('device_format')
        total, crc = struct.unpack_from('<HI', payload, 4)
        return status, slot, total, crc

    def gpa6_ram_info(self, ram_id):
        payload = self.request_gpa6_payload(0xa3, bytes((1, ram_id)), 10,
                                            timeout=2, v21=True)
        return gpa6_ram_query_payload(payload, ram_id)

    def read_ram_gpa6(self, ram_id, expected_slot=None):
        """Read a bounded RAM block by A3, checking slot, CRCs and fingerprints."""
        if ram_id not in (1, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14):
            raise ValueError('unsupported configuration RAM ID')
        slot, total, crc = self.gpa6_ram_info(ram_id)
        if ram_id == 12 and total != 8:
            raise DeviceError('device_format', 'HCFG must be exactly eight bytes')
        if ram_id in (13, 14) and total != 8:
            raise DeviceError('device_format', 'DBCF/RBCF must be exactly eight bytes')
        if expected_slot is not None and slot != expected_slot:
            raise DeviceError('rgb_profile')
        fingerprint = (slot, total, crc)
        data = bytearray()

        def chunk_size(body):
            if len(body) < 11 or body[3] != 0:
                return None
            count = body[10]
            if not 1 <= count <= 16:
                return None
            return 8 + count

        for index in range((total + 15) // 16):
            count = min(16, total - len(data))
            payload = self.request_gpa6_payload(
                0xa3, bytes((0, ram_id, index, 16)), chunk_size,
                timeout=2, v21=True)
            if (len(payload) < 8 or payload[0] != 0 or payload[1] != 0 or
                    payload[2] != ram_id or payload[3] > 3 or
                    payload[6] != index):
                raise DeviceError('device_format')
            rslot, rtotal = struct.unpack_from('<BH', payload, 3)
            if (rslot, rtotal) != (slot, total):
                raise DeviceError('rgb_profile')
            if payload[7] not in (count, 16):
                raise DeviceError('device_format')
            data.extend(payload[8:8 + count])
        if len(data) != total or (zlib.crc32(data) & 0xffffffff) != crc:
            raise DeviceError('rgb_checksum')
        # Re-query the fingerprint and active slot after the transfer.
        if self.gpa6_ram_info(ram_id) != fingerprint:
            raise DeviceError('rgb_stale')
        state = self.gpa6_state()
        if state[0] != slot:
            raise DeviceError('rgb_profile')
        return slot, fingerprint, bytes(data)

    def write_ram_gpa6(self, ram_id, data, expected_slot, expected_before=None,
                       before_commit=None):
        """Stage and commit one RAM block with A4, verifying offsets and CRCs."""
        if ram_id not in (4, 5, 8, 9, 10, 12, 13, 14):
            raise ValueError('only bounded lighting, mapping and custom-profile RAM writes are supported')
        data = bytes(data)
        if ram_id == 12 and (len(data) != 8 or data[:5] != b'HCFG\x01' or data[5] > 3 or data[6:] != b'\0\0' or expected_before is None or before_commit is None):
            raise ValueError('HCFG requires exact v1 record and scoped precommit guards')
        if ram_id in (13, 14) and (len(data) != 8 or data[:5] != (b'DBCF\x01' if ram_id == 13 else b'RBCF\x01') or data[5] > 1 or data[6:] != b'\0\0' or expected_before is None or before_commit is None):
            raise ValueError('DBCF/RBCF requires exact v1 write and scoped precommit guards')
        if not 1 <= len(data) <= 4096:
            raise ValueError('configuration block out of bounds')
        crc = zlib.crc32(data) & 0xffffffff

        def exchange(payload):
            ack = self.request_gpa6_payload(0xa4, payload, 10, timeout=2, v21=True)
            if len(ack) != 10 or ack[0] != payload[0] or ack[1] != 0 or ack[2] != ram_id:
                raise DeviceError('rgb_format')
            if ack[3] != expected_slot:
                raise DeviceError('rgb_profile')
            return struct.unpack_from('<HI', ack, 4)

        # Fail before owning a staging buffer if the target changed.
        current = self.gpa6_ram_info(ram_id)
        if expected_before is not None:
            if current != expected_before:
                raise DeviceError('rgb_stale')
        elif current[0] != expected_slot:
            raise DeviceError('rgb_profile')

        started = False
        commit_attempted = False
        try:
            begin = bytes((0, ram_id)) + struct.pack('<HI', len(data), crc)
            started = True
            if exchange(begin) != (len(data), crc):
                raise DeviceError('rgb_format')
            for offset in range(0, len(data), 16):
                chunk = data[offset:offset + 16]
                payload = bytes((1,)) + struct.pack('<HB', offset, len(chunk)) + chunk
                length, _ = exchange(payload)
                if length != offset + len(chunk):
                    raise DeviceError('rgb_format')
            if before_commit is not None:
                before_commit()
            commit_attempted = True
            if exchange(bytes((2,)) + struct.pack('<HI', len(data), crc)) != (len(data), crc):
                raise DeviceError('rgb_format')
        except BaseException:
            # Commit consumes the staging buffer; never send abort after it.
            if started and not commit_attempted:
                try:
                    ack = self.request_gpa6_payload(0xa4, b'\x03', 10, timeout=2, v21=True)
                    if len(ack) < 2 or ack[:2] != b'\x03\x00':
                        raise DeviceError('rgb_format', 'abort refused')
                except Exception as cleanup:
                    raise DeviceError('rgb_format', 'transfer abort failed: %s' % cleanup) from cleanup
            raise
        return crc

    def save_slot_gpa6(self, slot):
        if type(slot) is not int or not 0 <= slot <= 3:
            raise ValueError('profile slot must be 0..3')
        payload = self.request_gpa6_payload(0xa7, bytes((1, slot)), 1,
                                            timeout=10, v21=False)
        if payload != b'\x00':
            raise DeviceError('rgb_save')

    def send_command(self, command, payload=b''):
        if self._ensure_dialect() == 'gpa6':
            self.send_gpa6(command, payload)
        else:
            self.send(command, payload)

    def information(self):
        if self._ensure_dialect() == 'gpa6':
            access = self.access_status()
            frame = self.request_gpa6_frame(0x01, b'', 25, timeout=2)
            info = DeviceInfo.parse(frame)
            if not info.gpa6:
                raise DeviceError('device_format')
            version = info.firmware
            return {'device': self.device, 'access': access,
                    'firmware_value': version, 'firmware': firmware_string(version),
                    'connection': info.connection_name,
                    'receiver_firmware': firmware_string(info.receiver_firmware),
                    'board_firmware': firmware_string(info.board_firmware),
                    'aux_firmware': firmware_string(info.aux_firmware),
                    'radio_firmware': firmware_string(info.radio_firmware),
                    'battery_level': info.battery_level, 'charging': info.charging,
                    'features': info.features, 'device_type': info.device_type,
                    'dialect': 'gpa6', 'protocol_versions': None,
                    # The verified GPA6 build remains read-only for SDK access writes.
                    'access_writable': 0x7141 <= version < 0x7200}
        access = self.access_status()
        reply = self.request(0x01)
        info = DeviceInfo.parse(reply)
        version = info.firmware
        return {'device': self.device, 'access': access,
                'firmware_value': version, 'firmware': firmware_string(version),
                'connection': info.connection_name,
                'receiver_firmware': firmware_string(info.receiver_firmware),
                'board_firmware': firmware_string(info.board_firmware),
                'aux_firmware': firmware_string(info.aux_firmware),
                'radio_firmware': firmware_string(info.radio_firmware),
                'battery_level': info.battery_level, 'charging': info.charging,
                'features': info.features, 'device_type': info.device_type,
                'dialect': 'legacy', 'protocol_versions': None,
                # 7.2 refactored main MCU differs from the external SDK setter.
                # Do not send a write for that branch until its transport is traced.
                'access_writable': 0x7141 <= version < 0x7200}

    def set_access(self, enabled, *, expected_info=None):
        if not isinstance(enabled, bool):
            raise ValueError("Access state must be boolean")
        before = self.information()
        if not legacy_access_qualified(before) or before['device']!=self.device:
            raise DeviceError('access_unsupported')
        if expected_info is not None and (not legacy_access_qualified(expected_info)
                or legacy_access_identity(before)!=legacy_access_identity(expected_info)
                or before['access']!=expected_info['access']):
            raise DeviceError('rgb_stale')
        if before['access'].owner:
            raise DeviceError('device_owned', before['access'].owner)
        if before['access'].enabled != enabled:
            # Official SDK nullable fields: preserve controller/raw/keyboard/mouse.
            self.send(0x11, b'\xff\xff\xff\xff' + bytes([enabled]))
            time.sleep(.08)
        after = self.information()
        if (not legacy_access_qualified(after) or legacy_access_identity(after)!=legacy_access_identity(before)
                or after['access'].enabled != enabled or
                after['access'].flags[:4] != before['access'].flags[:4]):
            raise DeviceError('access_verify')
        return after

    def enable_access(self):
        return self.set_access(True)


def read_information():
    with Session() as session:
        return session.information()


def set_access(enabled):
    with Session() as session:
        return session.set_access(enabled)


def enable_access():
    return set_access(True)


def test_motors(left, right, trigger_left=0, trigger_right=0, duration=.3):
    payload = rumble_payload(left, right, trigger_left, trigger_right)
    if not 0 < duration <= 1:
        raise ValueError('Test pulse must be at most one second')
    with Session() as session:
        status = session.access_status()
        if status.owner:
            raise DeviceError('device_owned', status.owner)
        send = getattr(session, 'send_command', session.send)
        try:
            send(0x12, payload)
            time.sleep(duration)
        finally:
            send(0x12, bytes(4))
