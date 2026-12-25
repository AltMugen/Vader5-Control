"""Vader 5 receiver RGB configuration, using the vendor NewXInput protocol.

GPA6/LGHT v2 parts follow the public OpenFlydigi MIT implementation
(Copyright (c) 2026 Mikalai Kaliaha); see THIRD_PARTY_NOTICES.md.
Legacy 7.1.x.x uses A7/A8/A9 followed by the legacy AA profile commit. GPA6
7.2.2.8 stores LGHT v2 in RAM 4: read by A3, written by A4 begin/chunk/commit
with CRC32 checks, then saved with A7. Custom-firmware extended records use
the same A3/A4/A7 framing: kind 8 LTCF v2 (including per-channel static
background), kind 9 LTRX v1 reactions and proposed kind 10 Animation frames.
Each operation opens and closes its HID handle; no background service.
"""
from backup_files import open_backup
from dataclasses import dataclass, replace
import binascii
import json
from pathlib import Path
import struct
import time
from device import Session
from protocol import DeviceError
from dynamic_lighting import (CHARGE_OFF, LTCF_V2_SIZE, LTRX_SIZE,
                               ANIMATION_SIZE, AnimationConfig,
                               DynamicLightingConfig, LightingCodecError,
                               LightingReactionsConfig, ReactionSlot,
                               animation_from_frames)

MODES = {'flow': 1, 'breathing': 2, 'gradient': 3, 'solid': 5, 'off': 6, 'default': 7}
GPA6_EFFECTS = {0: 'off', 1: 'solid', 2: 'breathing', 3: 'gradient', 4: 'flow', 5: 'default'}
GPA6_MODES = {name: mode for mode, name in GPA6_EFFECTS.items()}
# UI order shared by both formats.  All eight effects are always visible.
# On stock GPA6 7.2.2.8 only the six LGHT v2 base effects can be stored;
# per-channel and frame effects are routed through the custom firmware
# records (LTCF background / proposed Animation record) when detected.
EFFECT_ORDER = ('default', 'flow', 'breathing', 'gradient', 'solid', 'off')
GPA6_EFFECT_NAMES = EFFECT_ORDER + ('per_led', 'frames')
LEGACY_EFFECT_NAMES = EFFECT_ORDER + ('per_led', 'frames')


LightingError = DeviceError


@dataclass(frozen=True)
class Config:
    device: str
    profile: int
    raw: bytes

    def __post_init__(self):
        if (len(self.raw) != 320 or self.raw[:2] != b'\x00\x03' or
                self.raw[7] != 10 or self.raw[8] not in MODES.values() or
                self.raw[3] > self.raw[4] or self.raw[4] >= 10 or
                self.raw[6] > 100 or not 0 <= self.profile < 8):
            raise LightingError('rgb_format')

    @property
    def format(self):
        return 'legacy'

    @property
    def supports_frames(self):
        return True

    @property
    def effects(self):
        return LEGACY_EFFECT_NAMES

    @property
    def max_colors(self):
        return 5

    @property
    def brightness(self):
        return self.raw[6]

    @property
    def period(self):
        return self.raw[5]

    @property
    def effect(self):
        return next(k for k, v in MODES.items() if v == self.raw[8])

    @property
    def frames(self):
        return [[tuple(self.raw[20 + frame * 30 + led * 3:23 + frame * 30 + led * 3])
                 for led in range(10)] for frame in range(10)]

    @property
    def colors(self):
        count = self.raw[4] + 1
        indices = range(0, count, 2) if self.effect == 'breathing' else range(count)
        colors = ['#%02x%02x%02x' % self.frames[i][0] for i in indices]
        return colors[:1] if self.effect == 'solid' else colors[:5]

    def changed(self, effect, brightness, period, colors):
        if effect not in MODES or not 0 <= brightness <= 100 or not 1 <= period <= 255:
            raise LightingError('rgb_format')
        raw = bytearray(self.raw)
        raw[2:7] = bytes([0, 0, 0, period, brightness])
        raw[8] = MODES[effect]
        frames = [[[0, 0, 0] for _ in range(10)] for _ in range(10)]
        if effect in ('flow', 'default'):
            presets = json.loads((Path(__file__).parent / 'assets/lighting-presets.json').read_text(encoding='utf-8'))
            key = '3' if effect == 'flow' else str(self.profile % 4)
            if key not in presets:
                raise LightingError('rgb_format')
            preset = presets[key]
            frames, raw[3], raw[4] = preset['frames'], preset['start'], preset['end']
        elif effect != 'off':
            minimum = 2 if effect == 'gradient' else 1
            if not minimum <= len(colors) <= 5:
                raise LightingError('rgb_colors')
            try:
                values = [list(bytes.fromhex(c.removeprefix('#'))) for c in colors]
            except ValueError as e:
                raise LightingError('rgb_colors') from e
            if any(len(c) != 3 for c in values):
                raise LightingError('rgb_colors')
            if effect == 'solid':
                values = values[:1]
            for i, color in enumerate(values):
                frame = i * 2 if effect == 'breathing' else i
                frames[frame] = [color[:] for _ in range(10)]
            raw[4] = len(values) * (2 if effect == 'breathing' else 1) - 1
        raw[20:] = bytes(c for frame in frames for led in frame for c in led)
        return Config(self.device, self.profile, bytes(raw))

    def custom(self, frames, brightness, period, transition='smooth'):
        """Encode independent channels using the existing gradient/breath engine.

        One gradient frame holds a static per-channel palette. Breathing uses
        alternate black frames, as the official mapper does, leaving 5 keyframes.
        """
        maximum = 5 if transition == 'breathing' else 10
        if (transition not in ('smooth', 'breathing') or
                not 1 <= len(frames) <= maximum or
                not isinstance(brightness, int) or not 0 <= brightness <= 100 or
                not isinstance(period, int) or not 1 <= period <= 255):
            raise LightingError('rgb_frames')
        values = []
        try:
            for frame in frames:
                if len(frame) != 10:
                    raise ValueError('10 channels required')
                colors = [bytes.fromhex(c.removeprefix('#')) for c in frame]
                if any(len(c) != 3 for c in colors):
                    raise ValueError('RGB colors required')
                values.append(b''.join(colors))
                if transition == 'breathing':
                    values.append(bytes(30))
        except (AttributeError, ValueError, TypeError) as e:
            raise LightingError('rgb_frames') from e
        raw = bytearray(self.raw)
        raw[2:7] = bytes([0, 0, len(values) - 1, period, brightness])
        raw[8] = MODES['breathing' if transition == 'breathing' else 'gradient']
        raw[20:] = b''.join(values).ljust(300, b'\x00')
        return Config(self.device, self.profile, bytes(raw))

    @property
    def keyframes(self):
        indices = range(self.raw[3], self.raw[4] + 1,
                        2 if self.effect == 'breathing' else 1)
        return [['#%02x%02x%02x' % color for color in self.frames[i]] for i in indices]

    @property
    def independent_channels(self):
        return any(len(set(frame)) > 1 for frame in self.keyframes)


def _decode_lght(raw):
    """Decode LGHT v2 with both block envelopes and all inner checksums."""
    raw = bytes(raw)
    if raw[:4] == b'LGHT':
        body = raw
    else:
        if len(raw) < 4 or raw[4:8] != b'LGHT':
            raise LightingError('rgb_format')
        length, crc = struct.unpack_from('<HH', raw)
        if length != len(raw) or binascii.crc_hqx(raw[4:], 0xffff) != crc:
            raise LightingError('rgb_checksum')
        body = raw[4:]
    if len(body) < 14:
        raise LightingError('rgb_format')
    version, length, checksum = struct.unpack_from('<HIH', body, 4)
    if version != 2:
        raise LightingError('rgb_format')
    if checksum != sum(body[:10]) & 0xffff or len(body) != length + 14:
        raise LightingError('rgb_checksum')
    payload = body[12:-2]
    if struct.unpack_from('<H', body, len(body) - 2)[0] != sum(payload) & 0xffff:
        raise LightingError('rgb_checksum')
    if not payload:
        raise LightingError('rgb_format')
    mode = payload[0]
    brightness, speed, colors = 50, 50, []
    if mode == 0:
        end = 1
    elif mode == 1 and len(payload) >= 5:
        end = 5
        colors = [(payload[1], payload[2], payload[3])]
        brightness = payload[4]
    elif mode in (2, 3) and len(payload) >= 4:
        count = payload[3]
        end = 4 + 3 * count
        if not 1 <= count <= 8 or len(payload) < end:
            raise LightingError('rgb_format')
        brightness, speed = payload[1], payload[2]
        colors = [tuple(payload[i:i + 3]) for i in range(4, end, 3)]
    elif mode in (4, 5) and len(payload) >= 3:
        end = 3
        brightness, speed = payload[1], payload[2]
    else:
        raise LightingError('rgb_format')
    if brightness > 100 or speed > 100:
        raise LightingError('rgb_format')
    vibration = False
    if len(payload) == end + 1:
        if payload[end] > 1:
            raise LightingError('rgb_format')
        vibration = bool(payload[end])
    elif len(payload) != end:
        raise LightingError('rgb_format')
    return mode, brightness, speed, colors, vibration


def _encode_lght(mode, brightness, speed, colors, vibration):
    if type(mode) is not int or mode not in range(6):
        raise LightingError('rgb_format')
    if not isinstance(brightness, int) or not 0 <= brightness <= 100:
        raise LightingError('rgb_format')
    if not isinstance(speed, int) or not 0 <= speed <= 100:
        raise LightingError('rgb_format')
    payload = bytearray([mode])
    if mode == 1:
        if len(colors) != 1:
            raise LightingError('rgb_colors')
        r, g, b = colors[0]
        payload.extend((r, g, b, brightness))
    elif mode in (2, 3):
        minimum = 2 if mode == 3 else 1
        if not minimum <= len(colors) <= 8:
            raise LightingError('rgb_colors')
        payload.extend((brightness, speed, len(colors)))
        for r, g, b in colors:
            payload.extend((r, g, b))
    elif mode in (4, 5):
        payload.extend((brightness, speed))
    payload.append(int(bool(vibration)))
    header = b'LGHT' + struct.pack('<HI', 2, len(payload))
    body = (header + struct.pack('<H', sum(header) & 0xffff) + bytes(payload) +
            struct.pack('<H', sum(payload) & 0xffff))
    return struct.pack('<HH', len(body) + 4,
                       binascii.crc_hqx(body, 0xffff)) + body


@dataclass(frozen=True)
class Gpa6Config:
    """GPA6 LGHT v2 configuration stored in RAM block 4."""
    device: str
    profile: int
    raw: bytes

    def __post_init__(self):
        if not 0 <= self.profile <= 3 or not self.raw or len(self.raw) > 4096:
            raise LightingError('rgb_format')
        mode, brightness, speed, colors, vibration = _decode_lght(self.raw)
        object.__setattr__(self, '_mode', mode)
        object.__setattr__(self, '_brightness', brightness)
        object.__setattr__(self, '_speed', speed)
        object.__setattr__(self, '_colors', tuple(colors))
        object.__setattr__(self, '_vibration', vibration)

    @property
    def format(self):
        return 'gpa6'

    @property
    def supports_frames(self):
        return False

    @property
    def effects(self):
        return GPA6_EFFECT_NAMES

    @property
    def max_colors(self):
        # OpenFlydigi's LGHT v2 codec accepts one to eight colours for
        # breathing and gradient (solid always uses one).
        return 8

    @property
    def mode(self):
        return self._mode

    @property
    def effect(self):
        return GPA6_EFFECTS[self._mode]

    @property
    def brightness(self):
        return self._brightness

    @property
    def period(self):
        return self._speed

    @property
    def colors(self):
        return ['#%02x%02x%02x' % color for color in self._colors]

    @property
    def frames(self):
        if self._mode == 0:
            frame = [(0, 0, 0)] * 10
            return [[frame for _ in range(10)]]
        if self._mode == 1:
            return [[self._colors[0]] * 10 for _ in range(10)]
        if self._mode in (2, 3) and self._colors:
            return [[self._colors[min(i % len(self._colors), len(self._colors) - 1)]] * 10
                    for i in range(10)]
        return [[(255, 255, 255)] * 10 for _ in range(10)]

    @property
    def keyframes(self):
        if self.effect == 'solid':
            return [['#%02x%02x%02x' % self._colors[0]] * 10]
        if self._colors:
            return [['#%02x%02x%02x' % color] * 10 for color in self._colors]
        return [['#ffffff'] * 10]

    @property
    def independent_channels(self):
        return False

    def changed(self, effect, brightness, period, colors):
        if effect not in GPA6_MODES:
            raise LightingError('rgb_unsupported',
                                'per-channel/frame animation is stored in custom-firmware records')
        if (not isinstance(brightness, int) or isinstance(brightness, bool) or
                not 0 <= brightness <= 100 or
                not isinstance(period, int) or isinstance(period, bool) or
                not 0 <= period <= 100):
            raise LightingError('rgb_format')
        values = []
        if effect in ('solid', 'breathing', 'gradient'):
            try:
                values = [tuple(bytes.fromhex(c.removeprefix('#'))) for c in colors]
            except (AttributeError, TypeError, ValueError) as e:
                raise LightingError('rgb_colors') from e
            if any(len(c) != 3 for c in values):
                raise LightingError('rgb_colors')
            if effect == 'solid':
                values = values[:1]
            minimum = 2 if effect == 'gradient' else 1
            maximum = 1 if effect == 'solid' else 8
            if not minimum <= len(values) <= maximum:
                raise LightingError('rgb_colors')
        raw = _encode_lght(GPA6_MODES[effect], brightness, period, values, self._vibration)
        return Gpa6Config(self.device, self.profile, raw)

    def custom(self, frames, brightness, period, transition='smooth'):
        raise LightingError('rgb_unsupported',
                            'per-channel/frame animation is stored in custom-firmware records')


@dataclass(frozen=True)
class DynamicLightingRecord:
    """Custom firmware's LTCF configuration in a GPA6 record (kind 8).

    The raw bytes are the canonical LTCF envelope read from A3.  `profile`
    is the controller's active slot captured with the read; LTCF itself is
    controller-wide.
    """
    device: str
    profile: int
    raw: bytes

    def __post_init__(self):
        if not 0 <= self.profile <= 3 or not self.raw or len(self.raw) > 4096:
            raise LightingError('rgb_format')
        try:
            config = DynamicLightingConfig.decode(self.raw)
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        object.__setattr__(self, '_config', config)

    @property
    def format(self):
        return 'dynamic'

    @property
    def config(self):
        return self._config

    @property
    def supports_frames(self):
        return False

    def changed(self, config):
        if not isinstance(config, DynamicLightingConfig):
            raise LightingError('rgb_format')
        try:
            raw = config.encode()
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        return DynamicLightingRecord(self.device, self.profile, raw)


@dataclass(frozen=True)
class DynamicLightingCapability:
    available: bool
    reason: str = ''
    record: DynamicLightingRecord | None = None


@dataclass(frozen=True)
class DynamicReactionsRecord:
    """Custom firmware's LTRX v1 button-reaction configuration (kind 9)."""
    device: str
    profile: int
    raw: bytes

    def __post_init__(self):
        if not 0 <= self.profile <= 3 or not self.raw or len(self.raw) > 4096:
            raise LightingError('rgb_format')
        try:
            config = LightingReactionsConfig.decode(self.raw)
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        object.__setattr__(self, '_config', config)

    @property
    def format(self):
        return 'ltrx'

    @property
    def config(self):
        return self._config

    @property
    def supports_frames(self):
        return False

    def changed(self, config):
        if not isinstance(config, LightingReactionsConfig):
            raise LightingError('rgb_format')
        try:
            raw = config.encode()
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        return DynamicReactionsRecord(self.device, self.profile, raw)


@dataclass(frozen=True)
class DynamicReactionsCapability:
    available: bool
    reason: str = ''
    record: DynamicReactionsRecord | None = None


@dataclass(frozen=True)
class CustomAnimationRecord:
    """Proposed raw 320-byte Animation record (kind 10) for frame effects.

    Only written after an A3 digest probe of kind 10 succeeds, so stock
    7.2.2.8 and current custom firmware never receive A4/A7 for it.
    """
    device: str
    profile: int
    raw: bytes

    def __post_init__(self):
        if not 0 <= self.profile <= 3 or not self.raw or len(self.raw) > 4096:
            raise LightingError('rgb_format')
        try:
            config = AnimationConfig.decode(self.raw)
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        object.__setattr__(self, '_config', config)

    @property
    def format(self):
        return 'animation'

    @property
    def config(self):
        return self._config

    @property
    def supports_frames(self):
        return True

    def changed(self, config):
        if not isinstance(config, AnimationConfig):
            raise LightingError('rgb_format')
        try:
            raw = config.encode()
        except LightingCodecError as error:
            raise LightingError('rgb_format', str(error)) from error
        return CustomAnimationRecord(self.device, self.profile, raw)


@dataclass(frozen=True)
class CustomAnimationCapability:
    available: bool
    reason: str = ''
    record: CustomAnimationRecord | None = None


@dataclass(frozen=True)
class CustomCapabilities:
    lighting: DynamicLightingCapability
    reactions: DynamicReactionsCapability
    animation: CustomAnimationCapability


CUSTOM_LIGHTING_KIND = 8
CUSTOM_REACTIONS_KIND = 9
CUSTOM_ANIMATION_KIND = 10


class Receiver(Session):
    def current_profile(self):
        if getattr(self, 'dialect', None) is None:
            self._ensure_dialect()
        if getattr(self, 'dialect', None) == 'gpa6':
            return self.gpa6_state()[0]
        for attempt in range(3):
            self.send(0xa1)
            try:
                value = self.response(0xa1, .7)[5]
                break
            except LightingError as e:
                if e.key != 'rgb_timeout' or attempt == 2:
                    raise
        if value > 7:
            raise LightingError('rgb_profile')
        return value

    def mapping(self, profile):
        if getattr(self, 'dialect', None) is None:
            self._ensure_dialect()
        if getattr(self, 'dialect', None) == 'gpa6':
            raise LightingError('rgb_unsupported')
        self.send(0xa3, bytes([profile, 20]))
        parts = {}
        for _ in range(84):
            reply = self.response(0xa3)
            if reply[3] != 42 or reply[4] >= 42 or reply[5] != profile:
                raise LightingError('rgb_format')
            parts[reply[4]] = reply[6:26]
            if len(parts) == 42:
                raw = b''.join(parts[i] for i in range(42))
                if raw[:2] != b'\x02\x03' or self.current_profile() != profile:
                    raise LightingError('rgb_profile')
                return raw
        raise LightingError('rgb_format')

    def read(self):
        if getattr(self, 'dialect', None) is None and self._has_transport():
            self._ensure_dialect()
        if getattr(self, 'dialect', None) == 'gpa6':
            return self.read_gpa6()
        profile = self.current_profile()
        self.send(0xa7, bytes([profile, 20]))
        parts = {}
        for _ in range(32):
            reply = self.response(0xa7)
            if reply[3] != 16 or reply[4] >= 16 or reply[5] != profile:
                raise LightingError('rgb_format')
            parts[reply[4]] = reply[6:26]
            if len(parts) == 16:
                config = Config(self.device, profile, b''.join(parts[i] for i in range(16)))
                if self.current_profile() != profile:
                    raise LightingError('rgb_profile')
                return config
        raise LightingError('rgb_format')

    def read_gpa6(self):
        self.gpa6_identity()
        state = self.gpa6_state()
        profile = state[0]
        slot, _, raw = self.read_ram_gpa6(4, expected_slot=profile)
        if slot != profile or self.gpa6_state() != state:
            raise LightingError('rgb_profile')
        return Gpa6Config(self.device, profile, raw)

    def _custom_record_capability(self, kind, expected_size, record_type, capability_type,
                                  probe=True):
        if not probe:
            return capability_type(False, 'disabled')
        if getattr(self, 'dialect', None) is None:
            try:
                self._ensure_dialect()
            except (LightingError, OSError):
                return capability_type(False, 'probe')
        if getattr(self, 'dialect', None) != 'gpa6':
            return capability_type(False, 'legacy')
        try:
            self.gpa6_identity()
        except (LightingError, OSError):
            return capability_type(False, 'identity')
        try:
            status, slot, total, crc = self.gpa6_record_digest(kind)
        except (LightingError, OSError):
            return capability_type(False, 'unsupported')
        if status != 0 or total != expected_size or slot > 3:
            return capability_type(False, 'unsupported')
        try:
            state = self.gpa6_state()
            rslot, _, raw = self.read_ram_gpa6(kind, expected_slot=state[0])
            if rslot != state[0]:
                return capability_type(False, 'format')
            record = record_type(self.device, state[0], raw)
        except (LightingError, LightingCodecError, OSError):
            return capability_type(False, 'format')
        return capability_type(True, '', record)

    def dynamic_lighting_capability(self, probe=True):
        """Read-only probe for custom firmware's LTCF record (kind 8).

        With the experimental custom-firmware toggle off, no kind-8 packet is
        sent at all.  When probing, stock 7.2.2.8 rejects the unknown A3 record
        kind with a normal failed digest; nothing is written.
        """
        return self._custom_record_capability(CUSTOM_LIGHTING_KIND, LTCF_V2_SIZE,
                                              DynamicLightingRecord,
                                              DynamicLightingCapability, probe)

    def dynamic_reactions_capability(self, probe=True):
        """Read-only probe for custom firmware's LTRX record (kind 9)."""
        return self._custom_record_capability(CUSTOM_REACTIONS_KIND, LTRX_SIZE,
                                              DynamicReactionsRecord,
                                              DynamicReactionsCapability, probe)

    def custom_animation_capability(self, probe=True):
        """Read-only probe for the proposed raw Animation record (kind 10)."""
        return self._custom_record_capability(CUSTOM_ANIMATION_KIND, ANIMATION_SIZE,
                                              CustomAnimationRecord,
                                              CustomAnimationCapability, probe)

    def custom_capabilities(self, probe=True):
        return CustomCapabilities(
            self.dynamic_lighting_capability(probe=probe),
            self.dynamic_reactions_capability(probe=probe),
            self.custom_animation_capability(probe=probe))

    def read_dynamic_lighting(self):
        capability = self.dynamic_lighting_capability()
        if not capability.available or capability.record is None:
            raise LightingError('rgb_unsupported', capability.reason)
        return capability.record

    def read_dynamic_reactions(self):
        capability = self.dynamic_reactions_capability()
        if not capability.available or capability.record is None:
            raise LightingError('rgb_unsupported', capability.reason)
        return capability.record

    def read_custom_animation(self):
        capability = self.custom_animation_capability()
        if not capability.available or capability.record is None:
            raise LightingError('rgb_unsupported', capability.reason)
        return capability.record

    def _write_custom_record(self, kind, before, after, record_type, capability_getter,
                             expected_size, backup_dir=None, stage_only=False):
        if (not isinstance(before, record_type) or
                not isinstance(after, record_type) or
                before.device != self.device or before.profile != after.profile):
            raise LightingError('rgb_profile')
        if len(after.raw) != expected_size:
            raise LightingError('rgb_format')
        self.gpa6_identity()
        capability = capability_getter()
        if not capability.available:
            raise LightingError('rgb_unsupported', capability.reason)
        access = self.access_status()
        if access.owner:
            raise LightingError('device_owned', access.owner)
        state = self.gpa6_state()
        if state[0] != before.profile:
            raise LightingError('rgb_profile')
        slot, fingerprint, raw = self.read_ram_gpa6(kind, expected_slot=before.profile)
        if slot != before.profile or record_type(self.device, slot, raw) != before:
            raise LightingError('rgb_stale')
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')
        if backup_dir is not None:
            directory = Path(backup_dir)
            directory.mkdir(parents=True, exist_ok=True)
            mapping_slot, _, mapping = self.read_ram_gpa6(5, expected_slot=before.profile)
            if mapping_slot != before.profile:
                raise LightingError('rgb_profile')
            path = directory / ('mapping-before-rgb-%d-profile%d.json' %
                                (time.time_ns(), before.profile + 1))
            path, stream = open_backup(path)
            with stream:
                json.dump({'device': self.device, 'profile': before.profile,
                           'format': 'gpa6', 'raw': mapping.hex()}, stream, indent=2)
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')

        def before_commit():
            if self.gpa6_state() != state:
                raise LightingError('rgb_stale')
            if self.gpa6_ram_info(kind) != fingerprint:
                raise LightingError('rgb_stale')

        self.write_ram_gpa6(kind, after.raw, before.profile,
                            expected_before=fingerprint, before_commit=before_commit)
        slot, _, result = self.read_ram_gpa6(kind, expected_slot=before.profile)
        if slot != before.profile or result != after.raw:
            raise LightingError('rgb_verify')
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')
        if stage_only:
            return after
        # A7 is the existing save request. Custom firmware persists the dirty
        # record inside that task and verifies its EasyFlash readback.
        self.save_slot_gpa6(before.profile)
        time.sleep(.15)
        slot, _, result = self.read_ram_gpa6(kind, expected_slot=before.profile)
        if (slot != before.profile or result != after.raw or
                self.gpa6_state() != state):
            raise LightingError('rgb_verify')
        return after

    def write_lighting_preset(self, before, targets, backup_dir=None):
        """Check both records before staging either. Save once after readback."""
        state = self.gpa6_state()
        slot = state[0]
        specs = ((CUSTOM_LIGHTING_KIND, DynamicLightingRecord, self.dynamic_lighting_capability, LTCF_V2_SIZE),
                 (CUSTOM_REACTIONS_KIND, DynamicReactionsRecord, self.dynamic_reactions_capability, LTRX_SIZE))
        if len(before) != 2 or len(targets) != 2:
            raise LightingError('rgb_format')
        self.gpa6_identity()
        for old, new, (kind, cls, getter, size) in zip(before, targets, specs):
            if (not isinstance(old, cls) or not isinstance(new, cls) or
                    old.device != self.device or new.device != self.device or
                    old.profile != slot or new.profile != slot or len(new.raw) != size):
                raise LightingError('rgb_profile')
            if not getter().available or self.read_ram_gpa6(kind, expected_slot=slot)[2] != old.raw:
                raise LightingError('rgb_stale')

        def verify():
            for record, (kind, *_) in zip(targets, specs):
                if self.read_ram_gpa6(kind, expected_slot=slot)[2] != record.raw:
                    raise LightingError('rgb_verify')
            if self.gpa6_state() != state or self.access_status().owner:
                raise LightingError('rgb_stale')

        for index, (kind, cls, getter, size) in enumerate(specs):
            if self.gpa6_state() != state:
                raise LightingError('rgb_stale')
            if index == 1 and before[index].raw == targets[index].raw:
                continue
            self._write_custom_record(kind, before[index], targets[index], cls, getter, size,
                                      backup_dir if index == 0 else None, stage_only=True)
        verify()
        self.save_slot_gpa6(slot)
        time.sleep(.15)
        verify()
        return targets

    def write_dynamic_lighting(self, before, after, backup_dir=None):
        return self._write_custom_record(CUSTOM_LIGHTING_KIND, before, after,
                                         DynamicLightingRecord,
                                         self.dynamic_lighting_capability,
                                         LTCF_V2_SIZE, backup_dir=backup_dir)

    def write_dynamic_reactions(self, before, after, backup_dir=None):
        return self._write_custom_record(CUSTOM_REACTIONS_KIND, before, after,
                                         DynamicReactionsRecord,
                                         self.dynamic_reactions_capability,
                                         LTRX_SIZE, backup_dir=backup_dir)

    def write_custom_animation(self, before, after, backup_dir=None):
        return self._write_custom_record(CUSTOM_ANIMATION_KIND, before, after,
                                         CustomAnimationRecord,
                                         self.custom_animation_capability,
                                         ANIMATION_SIZE, backup_dir=backup_dir)

    def write(self, before, after, backup_dir=None):
        if isinstance(before, Gpa6Config):
            self.dialect = 'gpa6'
            return self.write_gpa6(before, after, backup_dir=backup_dir)
        if isinstance(before, DynamicLightingRecord):
            self.dialect = 'gpa6'
            return self.write_dynamic_lighting(before, after, backup_dir=backup_dir)
        if isinstance(before, DynamicReactionsRecord):
            self.dialect = 'gpa6'
            return self.write_dynamic_reactions(before, after, backup_dir=backup_dir)
        if isinstance(before, CustomAnimationRecord):
            self.dialect = 'gpa6'
            return self.write_custom_animation(before, after, backup_dir=backup_dir)
        if before.device != self.device or before.profile != after.profile:
            raise LightingError('rgb_profile')
        current = self.read()
        if current != before:
            raise LightingError('rgb_stale')
        info = self.information()
        if not 0x7141 <= info['firmware_value'] < 0x7200:
            raise LightingError('rgb_unsupported')
        if info['access'].owner:
            raise LightingError('device_owned', info['access'].owner)
        mapping = self.mapping(before.profile)
        if backup_dir is not None:
            directory = Path(backup_dir)
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / ('mapping-before-rgb-%d-profile%d.json' % (time.time_ns(), before.profile + 1))
            path, stream = open_backup(path)
            with stream:
                json.dump({'device': self.device, 'profile': before.profile, 'raw': mapping.hex()}, stream, indent=2)
        if self.current_profile() != before.profile:
            raise LightingError('rgb_profile')
        # Complete transaction: the MCU notifies its LED coprocessor at the end.
        # Keep reserved RGB fields from the read snapshot.
        self.request(0xa8, bytes([before.profile, 0, 16, 20]))
        for index in range(16):
            self.request(0xa9, bytes([index]) + after.raw[index * 20:(index + 1) * 20])
        result = self.read()
        if result != after:
            raise LightingError('rgb_verify')
        if self.mapping(before.profile) != mapping:
            raise LightingError('rgb_stale')
        # Preserve the two version bytes exactly; AA writes both back verbatim.
        # Its firmware callback also requests delivery to the LED coprocessor.
        ack = self.request(0xaa, mapping[225:227], timeout=10)
        if ack[4] != 0:
            raise LightingError('rgb_save')
        time.sleep(.15)
        result = self.read()
        if result != after or self.mapping(before.profile) != mapping:
            raise LightingError('rgb_verify')
        return result

    def write_gpa6(self, before, after, backup_dir=None):
        if (not isinstance(before, Gpa6Config) or not isinstance(after, Gpa6Config) or
                before.device != self.device or before.profile != after.profile):
            raise LightingError('rgb_profile')
        self.gpa6_identity()
        access = self.access_status()
        if access.owner:
            raise LightingError('device_owned', access.owner)
        state = self.gpa6_state()
        if state[0] != before.profile:
            raise LightingError('rgb_profile')
        slot, fingerprint, raw = self.read_ram_gpa6(4, expected_slot=before.profile)
        if slot != before.profile or Gpa6Config(self.device, slot, raw) != before:
            raise LightingError('rgb_stale')
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')
        if backup_dir is not None:
            directory = Path(backup_dir)
            directory.mkdir(parents=True, exist_ok=True)
            mapping_slot, _, mapping = self.read_ram_gpa6(5, expected_slot=before.profile)
            if mapping_slot != before.profile:
                raise LightingError('rgb_profile')
            path = directory / ('mapping-before-rgb-%d-profile%d.json' %
                                (time.time_ns(), before.profile + 1))
            path, stream = open_backup(path)
            with stream:
                json.dump({'device': self.device, 'profile': before.profile,
                           'format': 'gpa6', 'raw': mapping.hex()}, stream, indent=2)
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')

        def before_commit():
            if self.gpa6_state() != state:
                raise LightingError('rgb_stale')
            if self.gpa6_ram_info(4) != fingerprint:
                raise LightingError('rgb_stale')

        self.write_ram_gpa6(4, after.raw, before.profile,
                            expected_before=fingerprint, before_commit=before_commit)
        slot, _, result = self.read_ram_gpa6(4, expected_slot=before.profile)
        if slot != before.profile or result != after.raw:
            raise LightingError('rgb_verify')
        if self.gpa6_state() != state:
            raise LightingError('rgb_stale')
        # A7 stores the active slot and returns a one-byte zero payload.
        self.save_slot_gpa6(before.profile)
        time.sleep(.15)
        slot, _, result = self.read_ram_gpa6(4, expected_slot=before.profile)
        if slot != before.profile or result != after.raw or self.gpa6_state() != state:
            raise LightingError('rgb_verify')
        return after


def backup(config, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ('rgb-%s-%d-profile%d.json' %
                        (time.strftime('%Y%m%d-%H%M%S'), time.time_ns(), config.profile + 1))
    record = {'device': config.device, 'profile': config.profile, 'raw': config.raw.hex()}
    if isinstance(config, Gpa6Config):
        record['format'] = 'gpa6'
    elif isinstance(config, DynamicLightingRecord):
        record['format'] = 'ltcf'
    elif isinstance(config, DynamicReactionsRecord):
        record['format'] = 'ltrx'
    elif isinstance(config, CustomAnimationRecord):
        record['format'] = 'animation'
    path, stream = open_backup(path)
    with stream:
        json.dump(record, stream, indent=2)
    return path


def _brightness_mask(brightness):
    """Uniform LTCF/LANT per-channel mask for a 0..100 master brightness."""
    return ((brightness * 255 + 50) // 100,) * 10


def _mask_brightness(mask):
    """Average LTCF/LANT mask as 0..100 master brightness."""
    values = tuple(mask)
    if not values:
        return 0
    return (sum(values) * 100 + (len(values) * 255) // 2) // (len(values) * 255)


def per_channel_lighting_record(record, frame, brightness):
    """Build an LTCF record that renders a static 10-channel background.

    The display shows the LTCF background directly; the moving dot and the
    charging overlay are switched off so it stays a per-channel static light.
    Brightness is kept in the composed-frame mask so channel colors remain
    intact and can be edited independently.
    """
    if not isinstance(record, DynamicLightingRecord):
        raise LightingError('rgb_format')
    if not isinstance(frame, (tuple, list)) or len(frame) != 10:
        raise LightingError('rgb_frames')
    if type(brightness) is not int or not 0 <= brightness <= 100:
        raise LightingError('rgb_format')
    colors = []
    for value in frame:
        if not isinstance(value, str) or len(value.removeprefix('#')) != 6:
            raise LightingError('rgb_frames')
        try:
            color = tuple(bytes.fromhex(value.removeprefix('#')))
        except ValueError as error:
            raise LightingError('rgb_frames') from error
        colors.append(color)
    config = record.config
    charge = replace(config.charge, mode=CHARGE_OFF)
    updated = replace(config, background=tuple(colors), dot_brightness=0,
                      mask=_brightness_mask(brightness), charge=charge)
    try:
        return record.changed(updated)
    except LightingCodecError as error:
        raise LightingError('rgb_frames', str(error)) from error


def custom_animation_record(record, frames, brightness, period, transition='smooth'):
    """Build the proposed raw Animation record for 10-channel frame effects.

    Brightness is stored in the Animation mask, not baked into frame colors,
    so the same master brightness scales every channel and the detailed editor
    can still adjust per-channel masks independently.
    """
    if not isinstance(record, CustomAnimationRecord):
        raise LightingError('rgb_format')
    if type(brightness) is not int or not 0 <= brightness <= 100:
        raise LightingError('rgb_format')
    if type(period) is not int or not 0 <= period <= 100:
        raise LightingError('rgb_frames')
    interval = max(1, 10 - period // 10)
    try:
        config = animation_from_frames(frames, 100, interval, transition)
        config = replace(config, mask=_brightness_mask(brightness)).validate()
        return record.changed(config)
    except LightingCodecError as error:
        raise LightingError('rgb_frames', str(error)) from error


def saved_standard_effect(config, capabilities):
    """Map a saved custom record back to the standard effect list.

    The stock 7.2.2.8 LGHT record stays at `off` while a custom dynamic effect
    owns the LEDs.  If that is the case, recover a 10-channel frame animation
    from the Animation record (kind 10) or a per-channel static from the LTCF
    background with the dot/charge switched off (kind 8).  The master
    brightness is the average mask value, matching the quick brightness
    slider.
    """
    if (getattr(config, 'format', None) != 'gpa6' or
            getattr(config, 'effect', None) != 'off' or capabilities is None):
        return None
    animation = getattr(capabilities, 'animation', None)
    if animation is not None and animation.available and animation.record is not None:
        cfg = animation.record.config
        if any(any(component for component in color) for frame in cfg.frames for color in frame):
            return {
                'effect': 'frames',
                'frames': [['#%02x%02x%02x' % tuple(color) for color in frame]
                           for frame in cfg.frames],
                'brightness': _mask_brightness(cfg.mask),
                'period': max(0, min(100, (10 - cfg.interval) * 10)),
                'transition': 'smooth',
            }
    lighting = getattr(capabilities, 'lighting', None)
    if lighting is not None and lighting.available and lighting.record is not None:
        cfg = lighting.record.config
        background = tuple(tuple(color) for color in cfg.background)
        if (cfg.dot_brightness == 0 and cfg.charge.mode == CHARGE_OFF and
                any(any(component for component in color) for color in background)):
            return {
                'effect': 'per_led',
                'frames': [['#%02x%02x%02x' % color for color in background]],
                'brightness': _mask_brightness(cfg.mask),
            }
    return None


def read_config():
    with Receiver() as receiver:
        return receiver.read()


def read_config_with_capability(probe_custom=True):
    with Receiver() as receiver:
        config = receiver.read()
        capabilities = receiver.custom_capabilities(probe=probe_custom)
    return config, capabilities


def probe_dynamic_lighting():
    with Receiver() as receiver:
        return receiver.dynamic_lighting_capability(probe=True)


def probe_custom_firmware():
    with Receiver() as receiver:
        return receiver.custom_capabilities(probe=True)


def apply_config(before, after, backup_dir):
    backup(before, backup_dir)
    with Receiver(before.device) as receiver:
        return receiver.write(before, after, backup_dir=backup_dir)
