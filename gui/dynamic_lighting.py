"""Versioned LTCF lighting configuration used by our Vader 5 Pro firmware.

This module is the host-side codec for ``prototype/lighting`` and
``main/system/dynamic_lighting.c`` in the sibling firmware repository.  It
encodes the exact 137-byte LTCF version 2 blob (10 RGB channels, tilt-driven
dot, per-channel mask, charging overlay and COMBO event) and also decodes
version 1 blobs with the firmware's defaults.  It performs no I/O.

LTCF v2 is transported through the existing GPA6 A3/A4 record commands under
CurrentRecord kind 8, LTRX v1 reactions under kind 9 and the proposed raw
Animation record under kind 10; see docs/custom-firmware-lighting.md.
Stock 7.2.2.8 and firmware builds without a record reject the read-only A3
probe and the GUI refuses to write it until capability detection succeeds.
"""
from dataclasses import dataclass, field, replace
import binascii
import struct


LTCF_MAGIC = b'LTCF'
LTCF_VERSION = 2
LTCF_V1_PAYLOAD = 94
LTCF_V2_PAYLOAD = 128
LTCF_HEADER = 9
LTCF_V1_SIZE = LTCF_HEADER + LTCF_V1_PAYLOAD
LTCF_V2_SIZE = LTCF_HEADER + LTCF_V2_PAYLOAD
LED_COUNT = 10
CHARGE_BANDS = 4

CHARGE_OFF, CHARGE_ALWAYS, CHARGE_EVENT, CHARGE_COMBO, CHARGE_BACKGROUND = range(5)
CHARGE_ALWAYS_UNDER_DOT = CHARGE_BACKGROUND
CHARGE_STRIP, CHARGE_ALL, CHARGE_CENTER = range(3)

LTRX_MAGIC = b'LTRX'
LTRX_VERSION = 1
LTRX_PAYLOAD = 88
LTRX_HEADER = 9
LTRX_SIZE = LTRX_HEADER + LTRX_PAYLOAD
REACTION_SLOTS = 8
(REACTION_OFF, REACTION_SWITCH, REACTION_SMOOTH, REACTION_WAVE_EDGE,
 REACTION_WAVE_CENTER, REACTION_ANALOG_SCALE, REACTION_ANALOG_FILL,
 REACTION_BATTERY_OVERLAY) = range(8)
REACTION_ANALOG_KINDS = (REACTION_ANALOG_SCALE, REACTION_ANALOG_FILL)
REACTION_ANALOG_MASK = (1 << 12) | (1 << 13)  # LT and/or RT only
REACTION_BATTERY_OVERLAY_DEFAULT_BUTTON = 1 << 25  # Mode/Turbo
REACTION_BATTERY_OVERLAY_DEFAULT_DURATION = 2000

# Bit numbers in the controller's Buttons.mask (main/base/frame.h).
REACTION_BUTTONS = (
    ('up', 0), ('right', 1), ('down', 2), ('left', 3),
    ('a', 4), ('b', 5), ('select', 6), ('x', 7),
    ('y', 8), ('start', 9), ('lb', 10), ('rb', 11),
    ('lt', 12), ('rt', 13), ('ls', 14), ('rs', 15),
    ('c', 16), ('z', 17), ('m1', 18), ('m2', 19),
    ('m3', 20), ('m4', 21), ('m5', 22), ('m6', 23),
    ('menu', 24), ('mode', 25), ('back', 26), ('home', 27),
    ('key_w', 28), ('key_a', 29), ('key_s', 30), ('key_d', 31),
)

# Proposed raw frame record for the display board's 320-byte Animation.
# Matches main/lighting/animation.h exactly. Not available on stock 7.2.2.8
# or on DYNAMIC_LIGHTING builds that do not expose record kind 10 yet.
ANIMATION_MAGIC = b'LANT'
ANIMATION_VERSION = 1
ANIMATION_PAYLOAD = 320
ANIMATION_HEADER = 9
ANIMATION_SIZE = ANIMATION_HEADER + ANIMATION_PAYLOAD
ANIMATION_FRAMES = 10
ANIMATION_LEDS = 10


class LightingCodecError(ValueError):
    """Invalid LTCF bytes or configuration fields."""


def _int(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise LightingCodecError('%s out of range' % name)
    return value


def _color(value, name='color'):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise LightingCodecError('%s must be RGB' % name)
    return tuple(_int(component, name, 0, 255) for component in value)


def _colors(value, count, name):
    if not isinstance(value, (tuple, list)) or len(value) != count:
        raise LightingCodecError('%s must contain %d RGB entries' % (name, count))
    return tuple(_color(item, name) for item in value)


@dataclass(frozen=True)
class ChargeConfig:
    mode: int = CHARGE_ALWAYS
    layout: int = CHARGE_STRIP
    event_duration_ms: int = 3000
    brightness: int = 100
    empty_mv: int = 3200
    full_mv: int = 3800
    direction: int = 1
    band_count: int = 3
    band_mv: tuple = (0, 3375, 3723, 0)
    band_colors: tuple = ((255, 32, 0), (255, 160, 0), (0, 220, 80), (0, 0, 0))
    has_background: bool = False
    background: tuple = ((0, 0, 0),) * LED_COUNT

    def validate(self):
        _int(self.mode, 'charge.mode', 0, CHARGE_BACKGROUND)
        _int(self.layout, 'charge.layout', 0, CHARGE_CENTER)
        _int(self.event_duration_ms, 'charge.event_duration_ms', 0, 0xffffffff)
        if self.mode in (CHARGE_EVENT, CHARGE_COMBO) and not self.event_duration_ms:
            raise LightingCodecError('charge event duration must be nonzero')
        _int(self.brightness, 'charge.brightness', 0, 100)
        _int(self.empty_mv, 'charge.empty_mv', 0, 0xffff)
        _int(self.full_mv, 'charge.full_mv', 0, 0xffff)
        if self.empty_mv >= self.full_mv:
            raise LightingCodecError('charge.empty_mv must be below full_mv')
        if self.direction not in (-1, 1):
            raise LightingCodecError('charge.direction must be -1 or 1')
        _int(self.band_count, 'charge.band_count', 1, CHARGE_BANDS)
        if not isinstance(self.band_mv, (tuple, list)) or len(self.band_mv) != CHARGE_BANDS:
            raise LightingCodecError('charge.band_mv must have four entries')
        band_mv = tuple(_int(value, 'charge.band_mv', 0, 0xffff) for value in self.band_mv)
        for index in range(1, self.band_count):
            if band_mv[index] <= band_mv[index - 1]:
                raise LightingCodecError('charge.band_mv must be ascending')
        band_colors = _colors(self.band_colors, CHARGE_BANDS, 'charge.band_colors')
        if type(self.has_background) is not bool:
            raise LightingCodecError('charge.has_background must be boolean')
        background = _colors(self.background, LED_COUNT, 'charge.background')
        return replace(self, band_mv=band_mv, band_colors=band_colors, background=background)


@dataclass(frozen=True)
class DynamicLightingConfig:
    background: tuple = ((0, 0, 0),) * LED_COUNT
    axis: int = 0
    direction: int = -1
    center_counts: int = 0
    range_counts: int = 4096
    smoothing_ms: int = 100
    width_q8: int = 256
    tail_q8: int = 768
    dot_color: tuple = (0, 160, 255)
    dot_brightness: int = 100
    mask: tuple = (255,) * LED_COUNT
    refresh_ms: int = 50
    charge: ChargeConfig = field(default_factory=ChargeConfig)

    def validate(self):
        background = _colors(self.background, LED_COUNT, 'background')
        _int(self.axis, 'axis', 0, 2)
        if self.direction not in (-1, 1):
            raise LightingCodecError('direction must be -1 or 1')
        _int(self.center_counts, 'center_counts', -(1 << 31), (1 << 31) - 1)
        _int(self.range_counts, 'range_counts', 1, 0xffffffff)
        _int(self.smoothing_ms, 'smoothing_ms', 0, 0xffffffff)
        _int(self.width_q8, 'width_q8', 1, 0xffff)
        _int(self.tail_q8, 'tail_q8', 0, 0xffff)
        dot_color = _color(self.dot_color, 'dot_color')
        _int(self.dot_brightness, 'dot_brightness', 0, 100)
        if not isinstance(self.mask, (tuple, list)) or len(self.mask) != LED_COUNT:
            raise LightingCodecError('mask must have ten entries')
        mask = tuple(_int(value, 'mask', 0, 255) for value in self.mask)
        _int(self.refresh_ms, 'refresh_ms', 1, 0xffff)
        if not isinstance(self.charge, ChargeConfig):
            raise LightingCodecError('charge must be a ChargeConfig')
        return replace(self, background=background, dot_color=dot_color, mask=mask,
                       charge=self.charge.validate())

    def encode(self):
        config = self.validate()
        payload = bytearray()
        for color in config.background:
            payload.extend(color)
        payload.append(config.axis)
        payload.append(config.direction & 0xff)
        payload.extend(struct.pack('<I', config.center_counts & 0xffffffff))
        payload.extend(struct.pack('<I', config.range_counts))
        payload.extend(struct.pack('<I', config.smoothing_ms))
        payload.extend(struct.pack('<H', config.width_q8))
        payload.extend(struct.pack('<H', config.tail_q8))
        payload.extend(config.dot_color)
        payload.append(config.dot_brightness)
        payload.extend(config.mask)
        charge = config.charge
        payload.extend((charge.mode, charge.layout))
        payload.extend(struct.pack('<I', charge.event_duration_ms))
        payload.append(charge.brightness)
        payload.extend(struct.pack('<H', charge.empty_mv))
        payload.extend(struct.pack('<H', charge.full_mv))
        payload.append(charge.band_count)
        for index in range(CHARGE_BANDS):
            payload.extend(struct.pack('<H', charge.band_mv[index]))
            payload.extend(charge.band_colors[index])
        payload.extend(struct.pack('<H', config.refresh_ms))
        payload.append(charge.direction & 0xff)
        payload.append(int(charge.has_background))
        for color in charge.background:
            payload.extend(color)
        if len(payload) != LTCF_V2_PAYLOAD:
            raise LightingCodecError('internal LTCF payload size')
        header = LTCF_MAGIC + bytes((LTCF_VERSION,)) + struct.pack('<H', len(payload))
        checksum = struct.pack('<H', binascii.crc_hqx(bytes(payload), 0xffff))
        return header + checksum + bytes(payload)

    @classmethod
    def decode(cls, data):
        data = bytes(data)
        if len(data) not in (LTCF_V1_SIZE, LTCF_V2_SIZE) or data[:4] != LTCF_MAGIC:
            raise LightingCodecError('invalid LTCF envelope')
        version = data[4]
        if version not in (1, 2):
            raise LightingCodecError('unsupported LTCF version')
        expected_size = LTCF_V1_SIZE if version == 1 else LTCF_V2_SIZE
        expected_payload = LTCF_V1_PAYLOAD if version == 1 else LTCF_V2_PAYLOAD
        if len(data) != expected_size:
            raise LightingCodecError('LTCF length does not match version')
        if struct.unpack_from('<H', data, 5)[0] != expected_payload:
            raise LightingCodecError('LTCF payload length mismatch')
        payload = data[LTCF_HEADER:]
        if struct.unpack_from('<H', data, 7)[0] != binascii.crc_hqx(payload, 0xffff):
            raise LightingCodecError('LTCF checksum mismatch')
        position = 0
        background = []
        for _ in range(LED_COUNT):
            background.append(tuple(payload[position:position + 3]))
            position += 3
        axis = payload[position]
        direction = struct.unpack_from('<b', payload, position + 1)[0]
        position += 2
        center_counts = struct.unpack_from('<i', payload, position)[0]
        range_counts, smoothing_ms = struct.unpack_from('<II', payload, position + 4)
        position += 12
        width_q8, tail_q8 = struct.unpack_from('<HH', payload, position)
        position += 4
        dot_color = tuple(payload[position:position + 3])
        dot_brightness = payload[position + 3]
        position += 4
        mask = tuple(payload[position:position + LED_COUNT])
        position += LED_COUNT
        mode, layout = payload[position], payload[position + 1]
        event_duration_ms = struct.unpack_from('<I', payload, position + 2)[0]
        brightness = payload[position + 6]
        empty_mv, full_mv = struct.unpack_from('<HH', payload, position + 7)
        band_count = payload[position + 11]
        position += 12
        band_mv = []
        band_colors = []
        for _ in range(CHARGE_BANDS):
            band_mv.append(struct.unpack_from('<H', payload, position)[0])
            band_colors.append(tuple(payload[position + 2:position + 5]))
            position += 5
        if version == 2:
            refresh_ms = struct.unpack_from('<H', payload, position)[0]
            position += 2
            charge_direction = struct.unpack_from('<b', payload, position)[0]
            position += 1
            has_background = payload[position] != 0
            position += 1
            charge_background = []
            for _ in range(LED_COUNT):
                charge_background.append(tuple(payload[position:position + 3]))
                position += 3
        else:
            refresh_ms = 50
            charge_direction = 1
            has_background = False
            charge_background = [(0, 0, 0)] * LED_COUNT
            if mode > CHARGE_EVENT:
                raise LightingCodecError('LTCF v1 cannot store COMBO mode')
            if layout > CHARGE_ALL:
                raise LightingCodecError('LTCF v1 cannot store center layout')
        if position != len(payload):
            raise LightingCodecError('LTCF trailing bytes')
        config = cls(background=tuple(background), axis=axis, direction=direction,
                     center_counts=center_counts, range_counts=range_counts,
                     smoothing_ms=smoothing_ms, width_q8=width_q8, tail_q8=tail_q8,
                     dot_color=dot_color, dot_brightness=dot_brightness, mask=mask,
                     refresh_ms=refresh_ms,
                     charge=ChargeConfig(mode=mode, layout=layout,
                                         event_duration_ms=event_duration_ms,
                                         brightness=brightness, empty_mv=empty_mv,
                                         full_mv=full_mv, direction=charge_direction,
                                         band_count=band_count, band_mv=tuple(band_mv),
                                         band_colors=tuple(band_colors),
                                         has_background=has_background,
                                         background=tuple(charge_background)))
        return config.validate()


def default_config():
    return DynamicLightingConfig()


def decode(data):
    return DynamicLightingConfig.decode(data)


def encode(config):
    if not isinstance(config, DynamicLightingConfig):
        raise LightingCodecError('expected DynamicLightingConfig')
    return config.encode()


# ---------------------------------------------------------------------------
# LTRX v1: eight button-triggered reaction slots (record kind 9)
# ---------------------------------------------------------------------------

def _unsigned(value, name, maximum):
    if type(value) is not int or not 0 <= value <= maximum:
        raise LightingCodecError('%s out of range' % name)
    return value


@dataclass(frozen=True)
class ReactionSlot:
    kind: int = REACTION_OFF
    button_mask: int = 0
    color: tuple = (0, 0, 0)
    brightness: int = 0
    duration_ms: int = 0

    def validate(self):
        _int(self.kind, 'reaction.kind', REACTION_OFF,
             REACTION_BATTERY_OVERLAY)
        _unsigned(self.button_mask, 'reaction.button_mask', 0xffffffff)
        color = _color(self.color, 'reaction.color')
        _int(self.brightness, 'reaction.brightness', 0, 100)
        _int(self.duration_ms, 'reaction.duration_ms', 0, 0xffff)
        if self.kind != REACTION_OFF and not self.button_mask:
            raise LightingCodecError('active reaction needs button_mask')
        if self.kind in REACTION_ANALOG_KINDS:
            if self.button_mask & ~REACTION_ANALOG_MASK:
                raise LightingCodecError(
                    'analog reaction mask allows only LT and/or RT')
        elif (self.kind != REACTION_OFF and
              self.kind not in REACTION_ANALOG_KINDS and
              not self.duration_ms):
            raise LightingCodecError('active reaction needs duration_ms')
        # Analog duration does not affect the visual but active LTRX slots
        # on Main require a positive wire value.
        duration = self.duration_ms or int(self.kind in REACTION_ANALOG_KINDS)
        return replace(self, color=color, duration_ms=duration)


@dataclass(frozen=True)
class LightingReactionsConfig:
    slots: tuple = field(default_factory=lambda: (ReactionSlot(),) * REACTION_SLOTS)

    def validate(self):
        if not isinstance(self.slots, (tuple, list)) or len(self.slots) != REACTION_SLOTS:
            raise LightingCodecError('reactions must have eight slots')
        slots = []
        for slot in self.slots:
            if not isinstance(slot, ReactionSlot):
                raise LightingCodecError('reaction slot must be a ReactionSlot')
            slots.append(slot.validate())
        return replace(self, slots=tuple(slots))

    def encode(self):
        config = self.validate()
        payload = bytearray()
        for slot in config.slots:
            payload.append(slot.kind)
            payload.extend(struct.pack('<I', slot.button_mask))
            payload.extend(slot.color)
            payload.append(slot.brightness)
            payload.extend(struct.pack('<H', slot.duration_ms))
        if len(payload) != LTRX_PAYLOAD:
            raise LightingCodecError('internal LTRX payload size')
        header = LTRX_MAGIC + bytes((LTRX_VERSION,)) + struct.pack('<H', len(payload))
        checksum = struct.pack('<H', binascii.crc_hqx(bytes(payload), 0xffff))
        return header + checksum + bytes(payload)

    @classmethod
    def decode(cls, data):
        data = bytes(data)
        if (len(data) != LTRX_SIZE or data[:4] != LTRX_MAGIC or
                data[4] != LTRX_VERSION):
            raise LightingCodecError('invalid LTRX envelope')
        if struct.unpack_from('<H', data, 5)[0] != LTRX_PAYLOAD:
            raise LightingCodecError('LTRX payload length mismatch')
        payload = data[LTRX_HEADER:]
        if struct.unpack_from('<H', data, 7)[0] != binascii.crc_hqx(payload, 0xffff):
            raise LightingCodecError('LTRX checksum mismatch')
        slots = []
        position = 0
        for _ in range(REACTION_SLOTS):
            kind = payload[position]
            button_mask = struct.unpack_from('<I', payload, position + 1)[0]
            color = tuple(payload[position + 5:position + 8])
            brightness = payload[position + 8]
            duration_ms = struct.unpack_from('<H', payload, position + 9)[0]
            slots.append(ReactionSlot(kind=kind, button_mask=button_mask, color=color,
                                      brightness=brightness, duration_ms=duration_ms))
            position += 11
        if position != len(payload):
            raise LightingCodecError('LTRX trailing bytes')
        return cls(slots=tuple(slots)).validate()


def default_reactions():
    return LightingReactionsConfig().validate()


# ---------------------------------------------------------------------------
# Proposed raw Animation record (kind 10) used for 10-channel frame effects.
# The payload is the exact 320-byte Animation struct sent by the firmware to
# its display board. Capability detection only writes after an A3 digest probe
# reports the record; stock and current custom firmware reject it normally.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AnimationConfig:
    frames: tuple = (((0, 0, 0),) * ANIMATION_LEDS,)
    interval: int = 10
    mask: tuple = (255,) * ANIMATION_LEDS

    def validate(self):
        if not isinstance(self.frames, (tuple, list)) or not 1 <= len(self.frames) <= ANIMATION_FRAMES:
            raise LightingCodecError('animation needs 1..10 frames')
        frames = tuple(_colors(frame, ANIMATION_LEDS, 'animation.frame') for frame in self.frames)
        _int(self.interval, 'animation.interval', 1, 255)
        if not isinstance(self.mask, (tuple, list)) or len(self.mask) != ANIMATION_LEDS:
            raise LightingCodecError('animation mask must have ten entries')
        mask = tuple(_int(value, 'animation.mask', 0, 255) for value in self.mask)
        return replace(self, frames=frames, mask=mask)

    def encode(self):
        config = self.validate()
        body = bytearray(ANIMATION_PAYLOAD)
        body[0] = 0                       # reserved
        body[1] = 3                       # format, same as decode_lighting()
        body[4] = len(config.frames) - 1  # last_frame
        body[5] = config.interval
        body[6] = 100                     # brightness; colors are pre-scaled
        body[7] = ANIMATION_LEDS
        body[8] = 0                       # gradient
        body[10:20] = bytes(config.mask)
        position = 20
        for frame in config.frames:
            for color in frame:
                body[position:position + 3] = bytes(color)
                position += 3
        header = ANIMATION_MAGIC + bytes((ANIMATION_VERSION,)) + struct.pack('<H', len(body))
        checksum = struct.pack('<H', binascii.crc_hqx(bytes(body), 0xffff))
        return header + checksum + bytes(body)

    @classmethod
    def decode(cls, data):
        data = bytes(data)
        if (len(data) != ANIMATION_SIZE or data[:4] != ANIMATION_MAGIC or
                data[4] != ANIMATION_VERSION):
            raise LightingCodecError('invalid Animation envelope')
        if struct.unpack_from('<H', data, 5)[0] != ANIMATION_PAYLOAD:
            raise LightingCodecError('Animation payload length mismatch')
        body = data[ANIMATION_HEADER:]
        if struct.unpack_from('<H', data, 7)[0] != binascii.crc_hqx(body, 0xffff):
            raise LightingCodecError('Animation checksum mismatch')
        if body[1] != 3 or body[7] != ANIMATION_LEDS:
            raise LightingCodecError('unsupported Animation header')
        last_frame = body[4]
        if last_frame >= ANIMATION_FRAMES:
            raise LightingCodecError('Animation last_frame out of range')
        frames = []
        position = 20
        for _ in range(last_frame + 1):
            frame = []
            for _ in range(ANIMATION_LEDS):
                frame.append(tuple(body[position:position + 3]))
                position += 3
            frames.append(tuple(frame))
        return cls(frames=tuple(frames), interval=body[5],
                   mask=tuple(body[10:20])).validate()


def default_animation():
    return AnimationConfig().validate()


def animation_from_frame(frame, brightness=100, interval=10, transition='smooth'):
    """Build an AnimationConfig from ten channel colours (hex strings or RGB)."""
    def rgb(value):
        if isinstance(value, str):
            text = value.removeprefix('#')
            if len(text) != 6:
                raise LightingCodecError('animation color must be #rrggbb')
            try:
                return tuple(bytes.fromhex(text))
            except ValueError as error:
                raise LightingCodecError('animation color must be #rrggbb') from error
        return _color(value, 'animation.color')

    colors = tuple(rgb(value) for value in frame)
    if len(colors) != ANIMATION_LEDS:
        raise LightingCodecError('animation frame needs ten channels')
    _int(brightness, 'brightness', 0, 100)
    _int(interval, 'interval', 1, 255)
    scaled = tuple(tuple(component * brightness // 100 for component in color)
                   for color in colors)
    return AnimationConfig(frames=(scaled,), interval=interval).validate()


def animation_from_frames(frames, brightness=100, interval=10, transition='smooth'):
    """Encode 1..10 channel frames, interleaving black frames for breathing."""
    if transition not in ('smooth', 'breathing'):
        raise LightingCodecError('transition must be smooth or breathing')
    if not isinstance(frames, (tuple, list)) or not frames:
        raise LightingCodecError('animation needs frames')
    values = []
    _int(brightness, 'brightness', 0, 100)
    _int(interval, 'interval', 1, 255)
    for frame in frames:
        if not isinstance(frame, (tuple, list)) or len(frame) != ANIMATION_LEDS:
            raise LightingCodecError('animation frame needs ten channels')
        colors = []
        for value in frame:
            if isinstance(value, str):
                text = value.removeprefix('#')
                if len(text) != 6:
                    raise LightingCodecError('animation color must be #rrggbb')
                try:
                    color = tuple(bytes.fromhex(text))
                except ValueError as error:
                    raise LightingCodecError('animation color must be #rrggbb') from error
            else:
                color = _color(value, 'animation.color')
            colors.append(tuple(component * brightness // 100 for component in color))
        values.append(tuple(colors))
        if transition == 'breathing':
            values.append(((0, 0, 0),) * ANIMATION_LEDS)
    maximum = ANIMATION_FRAMES
    if len(values) > maximum:
        raise LightingCodecError('animation has too many frames for breathing')
    return AnimationConfig(frames=tuple(values), interval=interval).validate()
