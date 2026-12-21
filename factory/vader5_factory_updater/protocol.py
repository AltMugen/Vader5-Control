"""Minimal vendor HID framing and identity parsing for the updater.

The updater never flashes through these frames. It uses the official
FirmwareConsole.exe; this module only reads identity/version data and sends the
official SwitchUsb (command 0x1f) request with a chip module byte.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import constants

MAGIC = b'\x5a\xa5'


class ProtocolError(RuntimeError):
    pass


def legacy_packet(command, payload=b'', report_id=0):
    """Legacy 7.1 Vader packet: report ID 0 + 31-byte body.

    The additive checksum follows the payload at [3 + length] in the legacy
    report-ID-included layout (as used by the public reference code).
    """
    if not isinstance(command, int) or not 0 <= command <= 255:
        raise ValueError('bad command')
    payload = bytes(payload)
    if len(payload) > 26:
        raise ValueError('payload too long')
    packet = bytearray(32)
    packet[0] = report_id
    packet[1:3] = MAGIC
    packet[3] = command
    packet[4] = len(payload) + 2
    packet[5:5 + len(payload)] = payload
    packet[5 + len(payload)] = sum(packet[3:5 + len(payload)]) & 255
    return bytes(packet)


def gpa6_frame(command, payload=b''):
    """GPA6 32-byte body (prepend report ID 0 at the transport boundary)."""
    if not isinstance(command, int) or not 0 <= command <= 255:
        raise ValueError('bad command')
    payload = bytes(payload)
    if len(payload) > 27:
        raise ValueError('payload too long')
    frame = bytearray(32)
    frame[0:4] = bytes((0x5a, 0xa5, command, len(payload) + 2))
    frame[4:4 + len(payload)] = payload
    frame[31] = sum(frame[2:31]) & 255
    return bytes(frame)


def switch_request(module):
    """Official SwitchUsb request for legacy 7.1 Main (e.g. 0x1f 02 = SI)."""
    if module not in (0, 1, 2, 4, 5, 6):
        raise ValueError('unsupported chip module')
    return legacy_packet(0x1f, bytes((module,)))


@dataclass(frozen=True)
class DeviceInfo:
    model: int
    connection: int          # wire value: legacy 1/2, GPA6 0/1
    main: int                # 0x7154 or 0x7228
    dongle: int
    si: int
    trigger: int
    screen: int
    adc: int
    rf: int
    battery: int
    charging: bool
    features: int
    gpa6: bool

    @property
    def cable(self):
        return self.connection == (0 if self.gpa6 else 1)

    @property
    def receiver(self):
        return self.connection == (1 if self.gpa6 else 2)

    @property
    def is_vader5(self):
        return self.model == constants.DEVICE_TYPE

    @property
    def main_text(self):
        return constants.version_string(self.main)

    @property
    def si_text(self):
        return constants.version_string(self.si)

    @property
    def rf_text(self):
        return constants.version_string(self.rf)

    @property
    def dongle_text(self):
        return constants.version_string(self.dongle)


def normalize_reply(data):
    if not isinstance(data, (bytes, bytearray)):
        raise ProtocolError('missing reply')
    reply = bytes(data)
    if len(reply) == 33 and reply[1:3] == MAGIC:
        reply = reply[1:]
    if len(reply) < 32 or reply[:2] != MAGIC:
        raise ProtocolError('not a vendor frame')
    if len(reply) > 32:
        reply = reply[:32]
    if (sum(reply[2:31]) & 255) != reply[31]:
        raise ProtocolError('bad vendor checksum')
    return reply


def parse_info_reply(data):
    if not isinstance(data, (bytes, bytearray)):
        raise ProtocolError('missing reply')
    reply = bytes(data)
    if len(reply) == 33 and reply[1:3] == MAGIC:
        reply = reply[1:]
    if len(reply) < 32 or reply[:2] != MAGIC:
        raise ProtocolError('not a vendor frame')
    reply = reply[:32]
    if reply[2] != 0x01 or reply[3] != 1 or reply[4] != 0:
        raise ProtocolError('not a command-1 reply')
    payload = reply[5:30]
    if len(payload) != 25:
        raise ProtocolError('short command-1 payload')
    model = payload[0]
    main = int.from_bytes(payload[10:12], 'big')
    if model != constants.DEVICE_TYPE:
        raise ProtocolError(f'not DeviceType 130 (got {model})')
    if not constants.version_valid(main):
        raise ProtocolError('invalid main version')
    if (sum(reply[2:31]) & 255) != reply[31]:
        # Legacy 7.1 heartbeat replies captured on hardware may carry a
        # non-additive trailer; the existing GUI explicitly accepts this only
        # for command 1. GPA6 replies remain strictly checksummed.
        if not (reply[2] == 0x01 and main < 0x7200):
            raise ProtocolError('bad vendor checksum')
    versions = [int.from_bytes(payload[10 + 2 * i:12 + 2 * i], 'big')
                for i in range(7)]
    for value in versions:
        if value and not constants.version_valid(value):
            raise ProtocolError('invalid component version')
    gpa6 = main >= 0x7200
    connection = payload[1]
    if gpa6:
        if connection not in (0, 1):
            raise ProtocolError('unknown GPA6 connection code')
        battery_byte = payload[6]
        battery = battery_byte & 0x1f
        charging = bool(battery_byte & 0x20)
        if battery > 10:
            raise ProtocolError('battery level out of range')
    else:
        if connection not in (1, 2):
            raise ProtocolError('unknown legacy connection code')
        battery_byte = payload[6]
        battery = battery_byte & 0x0f
        charging = (battery_byte >> 4) == 1
        if battery > 5:
            raise ProtocolError('battery level out of range')
    return DeviceInfo(model, connection, main, versions[1], versions[2],
                      versions[3], versions[4], versions[5], versions[6],
                      battery, charging, payload[24], gpa6)
