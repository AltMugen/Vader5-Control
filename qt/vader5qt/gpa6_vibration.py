"""Qualified GPA6 vibration controls: XMUL curves, read-only HAPT, optional HCFG.

Main's CURRENT_MAPPING accepts A4; CURRENT_HAPTICS is read-only here. A7
schedules a global flush, not a flash readback. HCFG v1 uses a separate
synchronous A4 commit, no A7. 0x12 is a bounded input rumble request;
qualified HCFG firmware interprets four V2 bytes, never measured motor output.
"""
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import struct
import time
import zlib
from . import compat, input_service, model, service
from .gpa6_input import MappingCurves, parse_xmul, edit_feedback, edit_axes

protocol = compat.protocol


@dataclass(frozen=True)
class MotorRead:
    mapping: MappingCurves
    # Stored HAPT modes, presets, override modes; all informational only.
    haptics: tuple | None
    source: "HapticSource | None" = None


@dataclass(frozen=True)
class MotorWrite:
    result: MotorRead
    snapshot: model.DeviceSnapshot
    save_requested: bool
    backup: Path


def editable(snapshot):
    # The custom firmware source is qualified by LSTA extensions, not just
    # the shared 7.2.2.8 version. Unknown/stock formats are inspection only.
    lsta = snapshot.lsta if snapshot else None
    return bool(input_service.gpa6_input_available(snapshot) and lsta and lsta.available
                and lsta.supports_extensions and not lsta.dirty and not lsta.save_error)


def _access(receiver):
    access = receiver.access_status()
    if access.owner:
        raise protocol.DeviceError('device_owned', access.owner)
    if not access.enabled:
        raise protocol.DeviceError('access_unsupported', 'Third-party access is disabled')


def _scope(receiver, snapshot, *, require_access=False):
    receiver.gpa6_identity()
    service._validate_current_scope(receiver, snapshot)
    if require_access:
        _access(receiver)


def _read_mapping(receiver, snapshot, *, require_access=False):
    if not input_service.gpa6_input_available(snapshot):
        raise protocol.DeviceError('input_format')
    _scope(receiver, snapshot, require_access=require_access)
    probe = snapshot.probes[5]
    slot, fingerprint, raw = receiver.read_ram_gpa6(5, expected_slot=snapshot.config.profile)
    if slot != probe.slot or fingerprint != (probe.slot, probe.total, probe.crc):
        raise protocol.DeviceError('rgb_stale')
    mapping = parse_xmul(raw)
    # The active A1 mapping CRC is the CRC16 stored in the XMUL envelope.
    if snapshot.state_token[1 + slot] != struct.unpack_from('<H', raw, 2)[0]:
        raise protocol.DeviceError('rgb_stale')
    _scope(receiver, snapshot, require_access=require_access)
    if receiver.gpa6_ram_info(5) != fingerprint or receiver.gpa6_state() != snapshot.state_token:
        raise protocol.DeviceError('rgb_stale')
    return mapping, fingerprint


def _read_haptics(receiver, snapshot):
    """Optional 64-byte HapticProfile/override inspection; no mode command."""
    status, slot, total, crc = receiver.gpa6_record_digest(6)
    if status != 0:
        return None
    if slot != snapshot.config.profile:
        raise protocol.DeviceError('rgb_profile')
    if total != 64:
        return None
    got_slot, finger, raw = receiver.read_ram_gpa6(6, expected_slot=slot)
    if got_slot != slot or finger != (slot, total, crc):
        raise protocol.DeviceError('rgb_stale')
    if raw[0] != 2 or raw[32] != 2:
        return None
    return ((raw[1], raw[27], raw[33]), (raw[12], raw[29], raw[44]),
            (raw[23], None, raw[55]), (raw[25], None, raw[57]))


def read_motors(snapshot, receiver_factory=None):
    factory = receiver_factory or compat.lighting.Receiver
    if not input_service.gpa6_input_available(snapshot):
        raise protocol.DeviceError('input_format')
    with factory(snapshot.config.device) as receiver:
        mapping, fingerprint = _read_mapping(receiver, snapshot)
        haptics = _read_haptics(receiver, snapshot)
        source = _read_hcfg(receiver, snapshot)
        _scope(receiver, snapshot)
        if receiver.gpa6_ram_info(5) != fingerprint:
            raise protocol.DeviceError('rgb_stale')
        return MotorRead(mapping, haptics, source)


def _verified_backup(snapshot, before, backup_dir, section="vibration"):
    directory = service._scoped_backup_directory(snapshot, backup_dir)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / ('mapping-before-%s-%d-profile%d.json' %
                        (section, time.time_ns(), snapshot.config.profile + 1))
    expected = {'device': snapshot.config.device, 'profile': snapshot.config.profile,
                'format': 'gpa6-xmul-v10', 'raw': before.raw.hex()}
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump(expected, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    if json.loads(path.read_text(encoding='utf-8')) != expected:
        raise protocol.DeviceError('rgb_verify', 'mapping backup mismatch')
    return path


def apply_motors(snapshot, before, changes, backup_dir=None, receiver_factory=None,
                 *, sleep=time.sleep):
    """One active-profile mapping transaction. Explicit Apply only.

    Compare complete source blob, active slot, all A1 CRCs, device/access,
    LSTA, A3 fingerprints and backup before allowing the A4 commit. The post
    mapping CRC is the only A1 entry that may change. The full blob must read
    back unchanged after A7. The firmware's A7 ack means flush requested, not
    proven flash persistence, and it may flush other pending settings.
    """
    if not editable(snapshot) or not isinstance(before, MotorRead):
        raise protocol.DeviceError('motor_format')
    after = edit_feedback(before.mapping, changes)
    if after.raw == before.mapping.raw:
        raise protocol.DeviceError('motor_format', 'no feedback changes')
    after, haptics, fresh, backup, source = _apply_mapping(snapshot, before.mapping, after, backup_dir,
                                                   receiver_factory, sleep=sleep, section="vibration")
    return MotorWrite(MotorRead(after, haptics, source), fresh, True, backup)


@dataclass(frozen=True)
class AxisWrite:
    result: MappingCurves
    snapshot: model.DeviceSnapshot
    save_requested: bool
    backup: Path


def apply_axes(snapshot, before, changes, backup_dir=None, receiver_factory=None, *, sleep=time.sleep):
    if not editable(snapshot) or not isinstance(before, MappingCurves):
        raise protocol.DeviceError('input_format')
    after = edit_axes(before, changes)
    if after.raw == before.raw:
        raise protocol.DeviceError('input_format')
    after, _, fresh, backup, _ = _apply_mapping(snapshot, before, after, backup_dir,
                                            receiver_factory, sleep=sleep, section="axis")
    return AxisWrite(after, fresh, True, backup)


def _apply_mapping(snapshot, before, after, backup_dir, receiver_factory, *, sleep, section):
    """Shared complete-blob guarded transaction; post-A7 is RAM verification only."""
    factory = receiver_factory or compat.lighting.Receiver
    slot = snapshot.config.profile
    with factory(snapshot.config.device) as receiver:
        current, original_fingerprint = _read_mapping(receiver, snapshot, require_access=True)
        if current != before:
            raise protocol.DeviceError('rgb_stale')
        backup = _verified_backup(snapshot, current, backup_dir, section)

        def before_commit():
            _scope(receiver, snapshot, require_access=True)
            if receiver.gpa6_ram_info(5) != original_fingerprint:
                raise protocol.DeviceError('rgb_stale')

        receiver.write_ram_gpa6(5, after.raw, slot, expected_before=original_fingerprint,
                                before_commit=before_commit)
        state = list(snapshot.state_token)
        state[1 + slot] = struct.unpack_from('<H', after.raw, 2)[0]
        state = tuple(state)
        fingerprint = (slot, len(after.raw), zlib.crc32(after.raw) & 0xffffffff)
        probes = dict(snapshot.probes)
        probes[5] = model.DigestProbe(5, status=0, slot=slot, total=fingerprint[1], crc=fingerprint[2])
        expected = replace(snapshot, state_token=state, probes=probes)

        def verify():
            _scope(receiver, expected, require_access=True)
            got_slot, got_fingerprint, raw = receiver.read_ram_gpa6(5, expected_slot=slot)
            if got_slot != slot or got_fingerprint != fingerprint or raw != after.raw:
                raise protocol.DeviceError('rgb_verify', 'mapping readback mismatch')
            _scope(receiver, expected, require_access=True)
            if receiver.gpa6_ram_info(5) != fingerprint:
                raise protocol.DeviceError('rgb_stale')

        verify()
        receiver.save_slot_gpa6(slot)
        sleep(.15)
        verify()
        haptics = _read_haptics(receiver, expected) if section == "vibration" else None
        fresh = service.collect_snapshot(receiver, probe_custom=True)
        if (model.snapshot_key(fresh) != model.snapshot_key(snapshot) or fresh.state_token != state
                or fresh.probes.get(5) != probes[5]):
            raise protocol.DeviceError('rgb_stale')
        source = _read_hcfg(receiver, fresh) if section == "vibration" else None
        return after, haptics, fresh, backup, source


def pulse(snapshot, left, right, receiver_factory=None, *, sleep=time.sleep):
    """Explicit 250ms native L/R feedback input; no independent LT/RT test.

    CMD_VIBRATION has no reply; last two bytes are ignored by Main. Refresh
    every 50ms, send zero in finally. Main also times out after 100 ticks.
    This is not a report of measured mechanical movement.
    """
    if not input_service.gpa6_input_available(snapshot) or any(type(v) is not int or not 0 <= v <= 100 for v in (left, right)):
        raise protocol.DeviceError('motor_format')
    factory = receiver_factory or compat.lighting.Receiver
    payload = bytes(((left * 255 + 50) // 100, (right * 255 + 50) // 100, 0, 0))
    with factory(snapshot.config.device) as receiver:
        _read_mapping(receiver, snapshot, require_access=True)
        try:
            for _ in range(5):
                receiver.send_gpa6(0x12, payload)
                sleep(.05)
        finally:
            receiver.send_gpa6(0x12, b'\0' * 4)


@dataclass(frozen=True)
class HapticSource:
    slot: int
    raw: bytes
    fingerprint: tuple

    @property
    def policy(self):
        return self.raw[5]


def hcfg_qualifies(snapshot):
    # Firmware version is shared with stock. Only the exact custom record
    # plus a qualified GPA6 identity and LSTA extension provides capability.
    return bool(input_service.gpa6_input_available(snapshot) and model.snapshot_supports_extensions(snapshot))


def _read_hcfg(receiver, snapshot, *, require_access=False):
    if not hcfg_qualifies(snapshot):
        return None
    _scope(receiver, snapshot, require_access=require_access)
    try:
        status, slot, total, crc = receiver.gpa6_record_digest(12)
    except (protocol.DeviceError, OSError, ValueError):
        if require_access:
            raise
        return None  # optional unknown record on older qualified custom firmware
    if status != 0 or total != 8:
        return None
    if slot != snapshot.config.profile:
        raise protocol.DeviceError('rgb_profile')
    got, fingerprint, raw = receiver.read_ram_gpa6(12, expected_slot=slot)
    if got != slot or fingerprint != (slot, total, crc):
        raise protocol.DeviceError('rgb_stale')
    if (len(raw) != 8 or raw[:5] != b'HCFG\x01' or raw[5] > 3 or raw[6:] != b'\0\0'):
        return None
    _scope(receiver, snapshot, require_access=require_access)
    if receiver.gpa6_ram_info(12) != fingerprint:
        raise protocol.DeviceError('rgb_stale')
    return HapticSource(slot, raw, fingerprint)


def _hcfg_backup(snapshot, before, backup_dir):
    directory = service._scoped_backup_directory(snapshot, backup_dir)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / ('hcfg-before-%d-profile%d.json' % (time.time_ns(), before.slot + 1))
    record = {'device': snapshot.config.device, 'profile': before.slot,
              'format': 'gpa6-hcfg-v1', 'raw': before.raw.hex(), 'crc32': before.fingerprint[2]}
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump(record, stream, indent=2)
        stream.flush(); os.fsync(stream.fileno())
    if json.loads(path.read_text(encoding='utf-8')) != record:
        raise protocol.DeviceError('rgb_verify', 'HCFG backup mismatch')
    return path


def apply_source(snapshot, before, policy, backup_dir=None, receiver_factory=None):
    """Independent active-profile HCFG transaction, no A7 or blind retry.

    Qualified firmware commits and verifies its separate persistent record
    synchronously before A4 ACK. Host verifies exact active RAM readback;
    it does not independently inspect flash or claim measured motor output.
    """
    if not editable(snapshot) or not isinstance(before, MotorRead) or not isinstance(before.source, HapticSource) or type(policy) is not int or not 0 <= policy <= 3 or policy == before.source.policy:
        raise protocol.DeviceError('motor_format')
    slot = snapshot.config.profile
    expected_raw = b'HCFG\x01' + bytes((policy, 0, 0))
    fingerprint = (slot, 8, zlib.crc32(expected_raw) & 0xffffffff)
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        mapping, _ = _read_mapping(receiver, snapshot, require_access=True)
        if mapping != before.mapping or _read_hcfg(receiver, snapshot, require_access=True) != before.source:
            raise protocol.DeviceError('rgb_stale')
        backup = _hcfg_backup(snapshot, before.source, backup_dir)
        def guard():
            _scope(receiver, snapshot, require_access=True)
            if _read_hcfg(receiver, snapshot, require_access=True) != before.source:
                raise protocol.DeviceError('rgb_stale')
        # Firmware's HCFG-specific A4 generation guard rejects a stale commit.
        receiver.write_ram_gpa6(12, expected_raw, slot, expected_before=before.source.fingerprint, before_commit=guard)
        current = _read_hcfg(receiver, snapshot, require_access=True)
        if current != HapticSource(slot, expected_raw, fingerprint):
            raise protocol.DeviceError('rgb_verify', 'HCFG readback mismatch')
        fresh = service.collect_snapshot(receiver, probe_custom=True)
        if (model.snapshot_key(fresh) != model.snapshot_key(snapshot) or fresh.state_token != snapshot.state_token or fresh.probes != snapshot.probes or fresh.global_raw != snapshot.global_raw):
            raise protocol.DeviceError('rgb_stale')
        if _read_hcfg(receiver, fresh, require_access=True) != current:
            raise protocol.DeviceError('rgb_verify', 'HCFG post-commit readback mismatch')
        haptics = _read_haptics(receiver, fresh)
        if haptics != before.haptics:
            raise protocol.DeviceError('rgb_stale')
        _scope(receiver, fresh, require_access=True)
        if receiver.gpa6_ram_info(12) != fingerprint:
            raise protocol.DeviceError('rgb_stale')
        return MotorWrite(MotorRead(mapping, haptics, current), fresh, False, backup)


def pulse_four(snapshot, before, left, right, lt, rt, receiver_factory=None, *, sleep=time.sleep):
    """Bounded explicit V2 request; no ACK and no physical feedback claim."""
    levels = (left, right, lt, rt)
    if not hcfg_qualifies(snapshot) or not isinstance(before, MotorRead) or not isinstance(before.source, HapticSource) or any(type(v) is not int or not 0 <= v <= 100 for v in levels):
        raise protocol.DeviceError('motor_format')
    payload = bytes((value * 255 + 50) // 100 for value in levels)
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        mapping, _ = _read_mapping(receiver, snapshot, require_access=True)
        if mapping != before.mapping or _read_hcfg(receiver, snapshot, require_access=True) != before.source:
            raise protocol.DeviceError('rgb_stale')
        try:
            for _ in range(5):
                receiver.send_gpa6(0x12, payload)
                sleep(.05)
        finally:
            failure = None
            for _ in range(3):
                try:
                    receiver.send_gpa6(0x12, bytes(4))
                except Exception as error:
                    failure = error
            if failure is not None:
                raise protocol.DeviceError('rgb_verify', 'Vibration stop delivery not confirmed; stop attempts sent') from failure
