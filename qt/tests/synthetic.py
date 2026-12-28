"""Synthetic offline GPA6 transport for qt/tests (no real HID/device access)."""
import binascii
import struct
import zlib
from pathlib import Path
import sys

QT_DIR = Path(__file__).resolve().parents[1]
if str(QT_DIR) not in sys.path:
    sys.path.insert(0, str(QT_DIR))

from vader5qt import compat

lighting = compat.lighting
codec = compat.dynamic_lighting


def gpa6_info_payload(connection=1, battery=5, charging=False, features=0x27,
                      main=0x7228, dongle=0x0485, si=0x3605, trigger=0,
                      aux=0, adc=0, radio=0x1048):
    payload = bytearray(25)
    payload[0] = 130
    payload[1] = connection
    payload[4:6] = bytes((0x55, 0xaa))
    payload[6] = (battery & 0x1f) | (int(charging) << 5)
    payload[7] = 0x45
    payload[8] = 0x01
    versions = (main, dongle, si, trigger, aux, adc, radio)
    for index, value in enumerate(versions):
        payload[10 + 2 * index:12 + 2 * index] = value.to_bytes(2, 'big')
    payload[24] = features
    return bytes(payload)


def normal_reply(command, payload):
    body = bytearray(32)
    body[0:2] = b'\x5a\xa5'
    body[2] = command
    body[3] = 1
    body[4] = 0
    body[5:5 + len(payload)] = payload
    body[31] = sum(body[2:31]) & 255
    return bytes(body)


def v21_reply(command, payload):
    body = bytearray(32)
    body[0:3] = bytes((0x5a, 0xa5, command))
    body[3:3 + len(payload)] = payload
    body[31] = sum(body[2:31]) & 255
    return bytes(body)


def lght_block(mode=1, brightness=60, speed=50, colors=((0x12, 0x34, 0x56),),
               vibration=False):
    payload = bytearray([mode])
    if mode == 1:
        r, g, b = colors[0]
        payload.extend((r, g, b, brightness))
    elif mode in (2, 3):
        payload.extend((brightness, speed, len(colors)))
        for color in colors:
            payload.extend(color)
    elif mode in (4, 5):
        payload.extend((brightness, speed))
    payload.append(int(vibration))
    header = b'LGHT' + struct.pack('<HI', 2, len(payload))
    body = (header + struct.pack('<H', sum(header) & 0xffff) + bytes(payload) +
            struct.pack('<H', sum(payload) & 0xffff))
    return struct.pack('<HH', len(body) + 4,
                       binascii.crc_hqx(body, 0xffff)) + body


def ltrx_default():
    return codec.default_reactions().encode()


def ltcf_default():
    return codec.default_config().encode()


def lsta_bytes(owner=1, dirty=0, flags=0, *, magic=b'LSTA', version=1):
    return bytes(magic) + bytes((version, owner, dirty, flags))


def make_blocks(*, include_kind10=False, include_kind11=False, lsta=None,
                xmul_length=912):
    mapping = bytearray(xmul_length)
    mapping[:2] = b'\x02\x03'
    blocks = {
        4: lght_block(1, 60, 50, ((0x12, 0x34, 0x56),)),
        5: bytes(mapping),        # XMUL is variable length, deliberately != 840
        8: ltcf_default(),        # LTCF v2, 137 bytes
        9: ltrx_default(),        # LTRX v1, 97 bytes
    }
    if include_kind10:
        blocks[10] = codec.default_animation().encode()
    if lsta is not None:
        blocks[11] = lsta
    elif include_kind11:
        blocks[11] = lsta_bytes()
    return blocks


class FakeGpa6Transport:
    def __init__(self, blocks=None, *, firmware=0x7228, features=0x27,
                 versions=(22, 110, 10), connection=1, slot=0):
        self.blocks = dict(blocks if blocks is not None else make_blocks())
        self.firmware = firmware
        self.features = features
        self.versions = versions
        self.connection = connection
        self.slot = slot
        self.sent = []
        self.commands = []
        self.queue = []
        self.writes = []
        self.saves = []
        self.aborts = 0
        self.commits = 0
        self.ram_reads = []
        self.stage = None

    def send(self, data):
        data = bytes(data)
        self.sent.append(data)
        if len(data) != 33 or data[0] != 0:
            raise AssertionError('expected report ID 0 plus 32 bytes')
        frame = data[1:]
        if frame[:2] != b'\x5a\xa5' or len(frame) != 32:
            raise AssertionError('bad GPA6 frame')
        if sum(frame[2:31]) & 255 != frame[31]:
            raise AssertionError('bad request checksum')
        command, length = frame[2], frame[3]
        payload = frame[4:4 + length - 2]
        self.commands.append((command, payload))
        self._handle(command, payload)

    def receive(self, timeout):
        if not self.queue:
            return b''
        return self.queue.pop(0)

    def close(self):
        pass

    def _push(self, frame):
        self.queue.append(frame)

    def _fingerprint(self, ram_id):
        data = self.blocks[ram_id]
        return self.slot, len(data), zlib.crc32(data) & 0xffffffff

    def _handle(self, command, payload):
        if command == 0x01:
            self._push(normal_reply(0x01, gpa6_info_payload(
                connection=self.connection, features=self.features,
                main=self.firmware)))
        elif command == 0x03:
            # Older firmware does not answer this formerly unsupported query.
            return
        elif command == 0x07:
            self._push(normal_reply(0x07, struct.pack('<3H', *self.versions)))
        elif command == 0x10:
            self._push(normal_reply(0x10, bytes((0, 0, 0, 0, 1))))
        elif command == 0xa1:
            state = bytes((self.slot,)) + struct.pack('<5H', 1, 2, 3, 4, 5)
            self._push(normal_reply(0xa1, state))
        elif command == 0xa3:
            if payload[:1] == b'\x01':
                ram_id = payload[1]
                if ram_id not in self.blocks:
                    p = bytes((1, 4, ram_id, self.slot)) + bytes(6)
                else:
                    slot, total, crc = self._fingerprint(ram_id)
                    p = bytes((1, 0, ram_id, slot)) + struct.pack('<HI', total, crc)
            elif payload[:1] == b'\x00':
                ram_id, index, size = payload[1], payload[2], payload[3]
                if ram_id not in self.blocks:
                    p = bytes((0, 4, ram_id, self.slot)) + bytes(6) + bytes((index, 0))
                else:
                    slot, total, crc = self._fingerprint(ram_id)
                    chunk = self.blocks[ram_id][index * 16:(index + 1) * 16]
                    p = (bytes((0, 0, ram_id, slot)) + struct.pack('<H', total) +
                         bytes((index, len(chunk))) + chunk)
            else:
                raise AssertionError('bad A3 payload')
            self._push(v21_reply(0xa3, p))
        elif command == 0xa4:
            op = payload[0]
            if op == 0:
                ram_id = payload[1]
                length, crc = struct.unpack('<HI', payload[2:8])
                self.stage = {'id': ram_id, 'len': length, 'crc': crc,
                              'data': bytearray(length), 'end': 0}
                p = bytes((0, 0, ram_id, self.slot)) + struct.pack('<HI', length, crc)
            elif op == 1:
                offset, count = struct.unpack_from('<HB', payload, 1)
                chunk = payload[4:4 + count]
                if self.stage is None:
                    p = bytes((1, 4, 4, self.slot)) + bytes(6)
                else:
                    self.stage['data'][offset:offset + count] = chunk
                    self.stage['end'] = max(self.stage['end'], offset + count)
                    p = (bytes((1, 0, self.stage['id'], self.slot)) +
                         struct.pack('<HI', self.stage['end'], self.stage['crc']))
            elif op == 2:
                length, crc = struct.unpack('<HI', payload[1:7])
                self.commits += 1
                kind = self.stage['id'] if self.stage is not None else 4
                if (self.stage is not None and self.stage['len'] == length and
                        self.stage['crc'] == crc and
                        zlib.crc32(self.stage['data']) & 0xffffffff == crc):
                    self.blocks[self.stage['id']] = bytes(self.stage['data'])
                    self.writes.append((self.stage['id'], bytes(self.stage['data'])))
                self.stage = None
                p = bytes((2, 0, kind, self.slot)) + struct.pack('<HI', length, crc)
            elif op == 3:
                self.aborts += 1
                self.stage = None
                p = bytes((3, 0)) + bytes(8)
            else:
                raise AssertionError('bad A4 payload')
            self._push(v21_reply(0xa4, p))
        elif command == 0xa7:
            self.saves.append(payload)
            self._push(normal_reply(0xa7, b'\x00'))
        else:
            raise AssertionError('unexpected command %02X' % command)


class SyntheticReceiver(lighting.Receiver):
    """Future gui/device.py support for read_ram_gpa6(11) in synthetic tests."""
    def read_ram_gpa6(self, ram_id, expected_slot=None):
        if ram_id != 11:
            return super().read_ram_gpa6(ram_id, expected_slot=expected_slot)
        self.transport.ram_reads.append((ram_id, expected_slot))
        slot, total, crc = self.gpa6_ram_info(11)
        if expected_slot is not None and slot != expected_slot:
            raise compat.protocol.DeviceError('rgb_profile')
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
                raise compat.protocol.DeviceError('device_format')
            rslot, rtotal = struct.unpack_from('<BH', payload, 3)
            if (rslot, rtotal) != (slot, total):
                raise compat.protocol.DeviceError('rgb_profile')
            if payload[7] not in (count, 16):
                raise compat.protocol.DeviceError('device_format')
            data.extend(payload[8:8 + count])
        if len(data) != total or (zlib.crc32(data) & 0xffffffff) != crc:
            raise compat.protocol.DeviceError('rgb_checksum')
        if self.gpa6_ram_info(11) != fingerprint:
            raise compat.protocol.DeviceError('rgb_stale')
        state = self.gpa6_state()
        if state[0] != slot:
            raise compat.protocol.DeviceError('rgb_profile')
        return slot, fingerprint, bytes(data)


def make_session(transport):
    session = object.__new__(SyntheticReceiver)
    session.device = 'receiver'
    session.fd = None
    session.lock = None
    session.transport = transport
    session.dialect = 'gpa6'
    session._last_request = None
    return session


def session_factory(transport):
    return lambda device=None: make_session(transport)
