"""Qualified GPA6 vibration controls: XMUL feedback curves, not HAPT modes.

Main's CURRENT_MAPPING accepts A4; CURRENT_HAPTICS is read-only here. A7
schedules a global flush, not a flash readback. 0x12 is a bounded *input*
rumble request, not four independent physical motor commands.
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
        _scope(receiver, snapshot)
        if receiver.gpa6_ram_info(5) != fingerprint:
            raise protocol.DeviceError('rgb_stale')
        return MotorRead(mapping, haptics)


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
    after, haptics, fresh, backup = _apply_mapping(snapshot, before.mapping, after, backup_dir,
                                                   receiver_factory, sleep=sleep, section="vibration")
    return MotorWrite(MotorRead(after, haptics), fresh, True, backup)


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
    after, _, fresh, backup = _apply_mapping(snapshot, before, after, backup_dir,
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
        return after, haptics, fresh, backup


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
