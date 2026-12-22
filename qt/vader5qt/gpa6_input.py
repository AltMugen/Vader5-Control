"""XMUL v10 inspection and narrowly scoped feedback-curve edits."""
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
    offset: int | None = None

    def view(self):
        return {'available': bool(self.nodes), 'nodes': [{'x': x, 'y': y}
                                                        for x, y in self.nodes],
                'invertX': bool((self.flags or 0) & 1),
                'invertY': bool((self.flags or 0) & 2),
                'clamp': bool((self.flags or 0) & 4),
                'flags': self.flags or 0}

@dataclass(frozen=True)
class MotorCurve:
    tag: int
    offset: int | None = None  # absolute byte index of the flags field
    nodes: tuple = ()
    flags: int = 0

    @property
    def available(self):
        return self.offset is not None and bool(self.nodes)

    @property
    def peak(self):
        return max((y for _, y in self.nodes), default=0)

    @property
    def strength(self):
        return (self.peak * 100 + 127) // 255

    def view(self):
        return {'tag': self.tag, 'available': self.available, 'strength': self.strength,
                'enabled': bool(self.flags & 1) if self.tag in (8, 9) else True,
                'canEnable': self.tag in (8, 9),
                'nodes': [{'x': x, 'y': y} for x, y in self.nodes]}


@dataclass(frozen=True)
class MappingCurves:
    raw: bytes
    curves: tuple
    motors: tuple = ()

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
    motors = {}
    while True:
        tag, length = take(2)
        if tag == 255:
            if length or pos != len(data):
                raise invalid()
            break
        value = take(length)
        if tag in (6, 7, 8, 9):
            if tag in motors or length != 12:
                raise invalid()
            offset = 4 + pos - length
            if not any(value[1:]):
                motors[tag] = MotorCurve(tag)
                continue
            x0, y0, x1, y1, count = value[1:6]
            if x0 >= x1 or count > 2:
                raise invalid()
            nodes = ((x0, y0),) + tuple((value[6+2*i], value[7+2*i]) for i in range(count)) + ((x1, y1),)
            if any(a[0] > b[0] for a, b in zip(nodes, nodes[1:])):
                raise invalid()
            motors[tag] = MotorCurve(tag, offset, nodes, value[0])
            continue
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
        curves[tag] = Curve(nodes, value[11] if tag <= 2 else None, 4 + pos - length)
    return MappingCurves(raw, tuple(curves.get(i, Curve()) for i in range(1, 5)),
                         tuple(motors.get(i, MotorCurve(i)) for i in range(6, 10)))


def edit_feedback(mapping, changes):
    """Change only selected motor output ordinates and the two grip flag bits.

    No reconstruction of XMUL. Keep layer/macro/other curves, unused points,
    X coordinates, reserved bytes and unknown tags byte-for-byte identical.
    For a missing/empty record we cannot infer the stored curve, so refuse.
    """
    original = parse_xmul(mapping.raw)
    if original != mapping or not isinstance(changes, dict) or not changes:
        raise invalid()
    body = bytearray(original.raw)
    allowed = {2, 3}  # envelope CRC-16; size remains identical
    by_tag = {curve.tag: curve for curve in original.motors}
    for tag, edit in changes.items():
        if type(tag) is not int or tag not in by_tag or not isinstance(edit, dict) or not edit:
            raise invalid()
        curve = by_tag[tag]
        if not curve.available or set(edit) - {'strength', 'enabled'}:
            raise invalid()
        off = curve.offset
        if 'enabled' in edit:
            enabled = edit['enabled']
            if type(enabled) is not bool or tag not in (8, 9):
                raise invalid()
            body[off] = (body[off] & ~1) | int(enabled)
            allowed.add(off)
        if 'strength' in edit:
            strength = edit['strength']
            if type(strength) is not int or not 0 <= strength <= 100:
                raise invalid()
            # Re-entering the rounded UI value is not a request to quantize
            # an existing non-round-trip byte.
            if strength == curve.strength:
                continue
            peak = (strength * 255 + 50) // 100
            node_offsets = (off + 2,) + tuple(off + 7 + 2*i for i in range(len(curve.nodes) - 2)) + (off + 4,)
            start_x, end_x = curve.nodes[0][0], curve.nodes[-1][0]
            span = end_x - start_x
            for (x, y), index in zip(curve.nodes, node_offsets):
                # Preserve the shape when changing the maximum output; a
                # previously muted curve becomes linear at the requested peak.
                value = ((y * peak + curve.peak // 2) // curve.peak if curve.peak else
                         ((x - start_x) * peak + span // 2) // span)
                body[index] = value
                allowed.add(index)
    struct.pack_into('<H', body, 2, binascii.crc_hqx(body[4:], 0xffff))
    if any(a != b and index not in allowed for index, (a, b) in enumerate(zip(original.raw, body))):
        raise invalid()
    result = parse_xmul(body)
    if len(result.raw) != len(original.raw) or result.curves != original.curves:
        raise invalid()
    return result


def edit_axes(mapping, changes):
    """Edit only existing native axis tags; retain unused/reserved bytes."""
    original = parse_xmul(mapping.raw)
    if original != mapping or not isinstance(changes, dict) or not changes:
        raise invalid()
    body = bytearray(original.raw)
    allowed = {2, 3}
    for tag, edit in changes.items():
        if type(tag) is not int or not 1 <= tag <= 4 or not isinstance(edit, dict) or not edit:
            raise invalid()
        curve = original.curves[tag - 1]
        if not curve.nodes or curve.offset is None or set(edit) - {'nodes', 'invertX', 'invertY', 'clamp'}:
            raise invalid()
        off = curve.offset
        if 'nodes' in edit:
            nodes = edit['nodes']
            if not isinstance(nodes, (tuple, list)) or not 2 <= len(nodes) <= 4:
                raise invalid()
            if any(not isinstance(node, (tuple, list)) or len(node) != 2 or
                   any(type(v) is not int or not 0 <= v <= 255 for v in node) for node in nodes):
                raise invalid()
            if nodes[0][0] >= nodes[-1][0] or any(a[0] > b[0] for a, b in zip(nodes, nodes[1:])):
                raise invalid()
            body[off:off+5] = bytes((*nodes[0], *nodes[-1], len(nodes)-2))
            allowed.update(range(off, off+5))
            for i, node in enumerate(nodes[1:-1]):
                pos = off + 5 + i*2
                body[pos:pos+2] = bytes(node)
                allowed.update((pos, pos+1))
        for field, bit in (('invertX', 1), ('invertY', 2), ('clamp', 4)):
            if field in edit:
                if tag > 2 or type(edit[field]) is not bool:
                    raise invalid()
                body[off+11] = (body[off+11] & ~bit) | (bit if edit[field] else 0)
                allowed.add(off+11)
    struct.pack_into('<H', body, 2, binascii.crc_hqx(body[4:], 0xffff))
    if any(a != b and index not in allowed for index, (a, b) in enumerate(zip(original.raw, body))):
        raise invalid()
    result = parse_xmul(body)
    if len(result.raw) != len(original.raw) or result.motors != original.motors:
        raise invalid()
    # All unselected axis curves must stay identical.
    if any(result.curves[i] != original.curves[i] for i in range(4) if i+1 not in changes):
        raise invalid()
    return result
