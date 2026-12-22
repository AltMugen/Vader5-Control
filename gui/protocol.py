"""NewXInput wire format shared by the platform transports.

Offsets refer to reports after stripping the HID report ID. Commands follow
Space Station's SDK, not the different internal main-MCU mailbox protocol.

7.1.x.x firmware uses the legacy report layout and its short request
checksum. Vader 5 Pro 7.2.2.8 speaks GPA6: a 32-byte body whose additive
checksum is at byte 31, and compact/v21 replies for configuration transfers.
Both dialects share this module so the platform transports remain unchanged.
"""
from dataclasses import dataclass
import struct


class DeviceError(RuntimeError):
    def __init__(self, key, detail=''):
        self.key, self.detail = key, detail
        super().__init__(key + (': ' + detail if detail else ''))


def command_packet(command, payload=b'', report_id=0):
    """Legacy 7.1 request body (31 data bytes after the report ID)."""
    if not 0 <= command <= 255 or len(payload) > 26:
        raise ValueError('Command payload exceeds the 32-byte HID report')
    packet = bytearray(32)
    packet[0:5] = bytes([report_id, 0x5a, 0xa5, command, len(payload) + 2])
    packet[5:5 + len(payload)] = payload
    packet[5 + len(payload)] = sum(packet[3:5 + len(payload)]) & 255
    return bytes(packet)


def gpa6_frame(command, payload=b''):
    """GPA6 32-byte body: 5a a5 command length payload ... checksum at 31.

    The transport prepends report ID 0 on unnumbered Vader receivers.
    """
    if not isinstance(command, int) or not 0 <= command <= 255:
        raise ValueError('Command must be one byte')
    payload = bytes(payload)
    if len(payload) > 27:
        raise ValueError('GPA6 payload exceeds 27 bytes')
    frame = bytearray(32)
    frame[0:4] = bytes((0x5a, 0xa5, command, len(payload) + 2))
    frame[4:4 + len(payload)] = payload
    frame[31] = sum(frame[2:31]) & 255
    return bytes(frame)


def _gpa6_checksum_ok(body, end):
    """Accept compact (checksum after payload) and padded (at offset 31)."""
    if len(body) < 4 or body[:2] != b'\x5a\xa5':
        return None
    check_positions = []
    for check in (end, 31, len(body) - 1):
        if check < end or check >= len(body) or check in check_positions:
            continue
        check_positions.append(check)
        if any(body[end:check]) or any(body[check + 1:]):
            continue
        if (sum(body[2:check]) & 255) == body[check]:
            return check
    return None


def _gpa6_v21_size(command, body):
    if command == 0xa4:
        return 10
    if command == 0xa3:
        if len(body) < 4:
            return None
        operation = body[3]
        if operation == 1:
            return 10
        if operation == 0:
            if len(body) < 11:
                return None
            count = body[10]
            if not 1 <= count <= 16:
                return None
            return 8 + count
        return None
    return None


def parse_gpa6_reply(data, command, size, v21=False):
    """Return the payload of a strict GPA6 reply.

    `size` is the payload length, or a callable receiving the reply body.
    Raises DeviceError for a malformed checksum, a rejected command, or a
    body whose header/length does not match the command.
    """
    if not isinstance(data, (bytes, bytearray)):
        raise DeviceError('rgb_format')
    body = bytes(data)
    if len(body) == 33 and body[1:3] == b'\x5a\xa5':
        body = body[1:]
    if len(body) < 4 or body[:2] != b'\x5a\xa5' or body[2] != command:
        raise DeviceError('device_format')

    if not v21:
        if body[3] == 0:
            # Error replies put the error byte at body offset 5.
            end = 6
            check = _gpa6_checksum_ok(body, end)
            if check is None:
                raise DeviceError('rgb_checksum')
            status = body[5] if len(body) > 5 else 255
            raise DeviceError('device_format', 'command %02X error %d' % (command, status))
        if body[3:5] != b'\x01\x00':
            raise DeviceError('device_format')
        start = 5
    else:
        start = 3

    if callable(size):
        count = size(body)
    else:
        count = int(size)
    if count is None or count < 0:
        raise DeviceError('device_format')
    end = start + count
    if len(body) < end:
        raise DeviceError('device_format')
    check = _gpa6_checksum_ok(body, end)
    if check is None:
        # A matching header with a bad checksum is corruption, not another report.
        raise DeviceError('rgb_checksum')
    return body[start:end]


def gpa6_frame_from_payload(command, payload):
    """Normal (padded) GPA6 reply shape kept for legacy reply parsers."""
    if len(payload) > 25:
        raise DeviceError('device_format')
    frame = bytearray(32)
    frame[0:2] = b'\x5a\xa5'
    frame[2] = command
    frame[3] = 1
    frame[4] = 0
    frame[5:5 + len(payload)] = payload
    frame[31] = sum(frame[2:31]) & 255
    return bytes(frame)


def normalize_gpa6_reply(data, command, payload_len):
    """Validate a normal GPA6 reply and return the padded 32-byte frame."""
    payload = parse_gpa6_reply(data, command, payload_len, v21=False)
    return gpa6_frame_from_payload(command, payload)


def normalize_reply(data):
    # Some platforms include the HID report ID, others omit it.
    if len(data) == 33 and data[1:3] == b'\x5a\xa5':
        data = data[1:]
    if len(data) != 32 or data[:2] != b'\x5a\xa5':
        return None
    if sum(data[2:-1]) & 255 != data[-1]:
        # The 7.1.5.3 heartbeat has a non-checksum trailer (captured on hardware).
        # Only this heartbeat format bypasses the additive checksum.
        if data[2] != 0x01:
            raise DeviceError('rgb_checksum')
        DeviceInfo.parse(data)
    return bytes(data)


@dataclass(frozen=True)
class AccessStatus:
    enabled: bool
    owner: str
    flags: tuple

    @classmethod
    def parse(cls, reply):
        if len(reply) != 32 or reply[2] != 0x10 or any(v not in (0, 1) for v in reply[5:10]):
            raise DeviceError('device_format')
        tag = reply[10:30].rstrip(b'\x00')
        if any(b < 32 or b > 126 for b in tag):
            raise DeviceError('device_format')
        return cls(reply[9] == 1, tag.decode('ascii'), tuple(reply[5:10]))


    @classmethod
    def parse_gpa6(cls, reply):
        # 7.2 GET_CONTROL is claimed, three reserved zeros, allowed.
        # It does not disclose the claimant's name. Nonempty owner preserves
        # the established guard across lighting, tester and access operations.
        if (len(reply) != 32 or reply[2] != 0x10 or
                reply[5] not in (0, 1) or reply[6:9] != bytes(3)
                or reply[9] not in (0, 1) or (reply[5] and not reply[9])):
            raise DeviceError('device_format')
        return cls(bool(reply[9]), 'Внешняя программа' if reply[5] else '',
                   tuple(reply[5:10]))


def firmware_string(value):
    return '.'.join(str((value >> shift) & 15) for shift in (12, 8, 4, 0)) if value else None


def rumble_payload(left, right, trigger_left=0, trigger_right=0):
    values = (left, right, trigger_left, trigger_right)
    if any(not isinstance(v, int) or not 0 <= v <= 255 for v in values):
        raise ValueError('Motor levels must be integers in 0..255')
    return bytes(values)


def _valid_bcd_version(value):
    if value == 0:
        return True
    return all(((value >> shift) & 15) <= 9 for shift in (0, 4, 8, 12))


@dataclass(frozen=True)
class DeviceInfo:
    firmware: int
    receiver_firmware: int
    connection: int
    battery_level: int | None
    charging: bool
    gpa6: bool = False
    device_type: int = 130
    features: int = 0
    board_firmware: int = 0
    trigger_firmware: int = 0
    aux_firmware: int = 0
    adc_firmware: int = 0
    radio_firmware: int = 0
    revision: tuple = ()

    @property
    def connection_name(self):
        if self.gpa6:
            return {0: 'USB', 1: 'USB receiver'}.get(self.connection, 'Unknown')
        return {1: 'USB', 2: 'USB receiver'}.get(self.connection, 'Unknown')

    @property
    def firmware_tuple(self):
        return (self.firmware, self.receiver_firmware, self.board_firmware,
                self.trigger_firmware, self.aux_firmware, self.adc_firmware,
                self.radio_firmware)

    @classmethod
    def parse(cls, reply):
        if (len(reply) != 32 or reply[2] != 1 or reply[3] == 0 or reply[4] != 0 or
                reply[5] not in (130, 144, 145)):
            raise DeviceError('device_format')
        firmware = int.from_bytes(reply[15:17], 'big')
        if not firmware or not _valid_bcd_version(firmware):
            raise DeviceError('device_format')
        connection = reply[6]
        if firmware >= 0x7200:
            # GPA6 command 1 (25-byte payload): connection 0 cable / 1 dongle,
            # battery in the low five bits with charging at bit 5, seven BCD
            # version words starting at frame byte 15, feature mask at byte 29.
            if connection not in (0, 1):
                raise DeviceError('device_format')
            firmware_tuple = tuple(int.from_bytes(reply[15 + 2 * i:17 + 2 * i], 'big')
                                   for i in range(7))
            if not all(_valid_bcd_version(v) for v in firmware_tuple):
                raise DeviceError('device_format')
            raw_battery = reply[11]
            level = raw_battery & 0x1f
            if level > 10:
                level = None
            return cls(firmware_tuple[0], firmware_tuple[1], connection, level,
                       bool(raw_battery & 0x20), True, reply[5], reply[29],
                       firmware_tuple[2], firmware_tuple[3], firmware_tuple[4],
                       firmware_tuple[5], firmware_tuple[6],
                       (reply[12], reply[13]))

        # Legacy 7.1 layout: connection 1 cable / 2 dongle, charging in the
        # high nibble of byte 11, seven BCD version words start at byte 15.
        if connection not in (1, 2):
            raise DeviceError('device_format')
        receiver = int.from_bytes(reply[17:19], 'big')
        level = reply[11] & 15
        charging = (reply[11] >> 4) == 1
        return cls(firmware, receiver, connection,
                   level if 0 <= level <= 5 else None, charging,
                   False, reply[5], 0,
                   int.from_bytes(reply[19:21], 'big'),
                   int.from_bytes(reply[21:23], 'big'),
                   int.from_bytes(reply[23:25], 'big'),
                   int.from_bytes(reply[25:27], 'big'),
                   int.from_bytes(reply[27:29], 'big'),
                   (reply[12], reply[13]))


def gpa6_state_payload(payload):
    if len(payload) != 11:
        raise DeviceError('device_format')
    slot = payload[0]
    if slot > 3:
        raise DeviceError('device_format')
    return (slot,) + struct.unpack('<5H', payload[1:11])


def gpa6_ram_query_payload(payload, ram_id):
    if len(payload) != 10 or payload[0] != 1 or payload[1] != 0 or payload[2] != ram_id:
        raise DeviceError('device_format')
    slot = payload[3]
    if slot > 3:
        raise DeviceError('device_format')
    total, crc = struct.unpack('<HI', payload[4:10])
    if not 1 <= total <= 4096:
        raise DeviceError('device_format')
    return slot, total, crc
