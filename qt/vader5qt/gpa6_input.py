"""Read-only XMUL v10 curve inspection. No serializer or transport writes."""
from dataclasses import dataclass
import binascii
import struct
from . import compat

def invalid():
    return compat.protocol.DeviceError('input_format')

@dataclass(frozen=True)
class Curve:
    nodes: tuple = ()
    flags: int | None = None

    def view(self):
        return {'available': bool(self.nodes), 'nodes': [{'x': x, 'y': y}
                                                        for x, y in self.nodes],
                'invertX': bool((self.flags or 0) & 1),
                'invertY': bool((self.flags or 0) & 2),
                'clamp': bool((self.flags or 0) & 4),
                'flags': self.flags or 0}

@dataclass(frozen=True)
class MappingCurves:
    raw: bytes
    curves: tuple

def parse_xmul(raw):
    """Validate the envelope and section boundaries; opaque records stay intact."""
    raw = bytes(raw)
    if not 32 <= len(raw) <= 4096:
        raise invalid()
    total, checksum = struct.unpack_from('<HH', raw)
    data = raw[4:]
    if total != len(raw) or binascii.crc_hqx(data, 0xffff) != checksum:
        raise invalid()
    if data[:4] != b'XMUL' or struct.unpack_from('<I', data, 4)[0] != 10 or data[8] != 1:
        raise invalid()
    layers = data[24]
    if not 1 <= layers <= 4:
        raise invalid()
    pos = 28
    def take(n):
        nonlocal pos
        if n < 0 or pos + n > len(data):
            raise invalid()
        result = data[pos:pos+n]
        pos += n
        return result
    for layer in range(layers):
        idx, mode, activators, macros = struct.unpack('<BBHH2x', take(8))
        if idx != layer or activators > 32 or macros > 16:
            raise invalid()
        for _ in range(activators):
            count = take(4)[1]
            if not 1 <= count <= 5:
                raise invalid()
            take(count * 5)
        for _ in range(macros):
            header = take(6)
            count = header[4]
            if header[1] > 3 or count > 32:
                raise invalid()
            previous = 0
            for _ in range(count):
                step = take(7)
                when = struct.unpack_from('<H', step, 5)[0]
                if step[0] > 1 or when < previous:
                    raise invalid()
                previous = when
        for _ in range(2):
            enabled = take(1)[0]
            if enabled > 1:
                raise invalid()
            if enabled:
                count = take(1)[0]
                if not 1 <= count <= 4:
                    raise invalid()
                take(count * 6)
        for _ in range(2):
            enabled = take(1)[0]
            if enabled > 1:
                raise invalid()
            if enabled:
                mode, count = take(2)
                if mode > 2 or not 1 <= count <= 8:
                    raise invalid()
                take(8 * 7)
    curves = {}
    while True:
        tag, length = take(2)
        if tag == 255:
            if length or pos != len(data):
                raise invalid()
            break
        value = take(length)
        if tag not in (1, 2, 3, 4):
            continue
        if tag in curves or length != (12 if tag <= 2 else 11):
            raise invalid()
        if not any(value):
            curves[tag] = Curve()
            continue
        x0, y0, x1, y1, count = value[:5]
        if x0 >= x1 or count > 2:
            raise invalid()
        nodes = ((x0, y0),) + tuple((value[5+2*i], value[6+2*i]) for i in range(count)) + ((x1, y1),)
        if any(a[0] > b[0] for a, b in zip(nodes, nodes[1:])):
            raise invalid()
        curves[tag] = Curve(nodes, value[11] if tag <= 2 else None)
    return MappingCurves(raw, tuple(curves.get(i, Curve()) for i in range(1, 5)))
