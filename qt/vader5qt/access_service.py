"""Qualified 7.2.2.8 third-party option (A0/25), never a legacy 0x11 write."""
import binascii
import os
from pathlib import Path
import time
from dataclasses import replace
from . import compat, model, service

protocol = compat.protocol
# CURRENT_SETTINGS is mode, slot, 80-byte GlobalConfig. Offset from layout.h.
THIRD_PARTY_OFFSET = 49


def available(snapshot):
    if snapshot is None or snapshot.dialect != 'gpa6' or not snapshot.config or not snapshot.state_token:
        return False
    info = snapshot.info
    return (info.get('firmware_value') == 0x7228 and info.get('device_type') == 130
            and info.get('features') == 0x27 and info.get('access') is not None
            and snapshot.config.profile == snapshot.state_token[0])


def _scope(receiver, snapshot):
    receiver.gpa6_identity()
    info = receiver.information()
    if (receiver.device != snapshot.config.device or
            model.snapshot_key(replace(snapshot, info=info, dialect=info['dialect']))
            != model.snapshot_key(snapshot)):
        raise protocol.DeviceError('rgb_profile')
    return info


def _global_crc(raw):
    return binascii.crc_hqx(b'XMUL' + raw[2:], 0xffff)


def _settings(receiver, slot, state):
    read_slot, fingerprint, raw = receiver.read_ram_gpa6(1, expected_slot=slot)
    if (read_slot != slot or len(raw) != 82 or raw[1] != slot
            or raw[THIRD_PARTY_OFFSET] not in (0, 1)
            or _global_crc(raw) != state[-1]):
        raise protocol.DeviceError('access_verify')
    if receiver.gpa6_state() != state or receiver.gpa6_ram_info(1) != fingerprint:
        raise protocol.DeviceError('rgb_stale')
    return raw, fingerprint


def _backup(raw, directory):
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / f'global-before-access-{time.time_ns()}.bin'
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return path


def apply(snapshot, enabled, backup_dir, receiver_factory=None):
    """Apply one explicit boolean option, validate exact whole Settings readback.

    Firmware schedules global saving itself. A7 would flush unrelated pending
    changes; do not send it or claim flash persistence from a RAM read.
    An active third-party claim prevents any change (disabling revokes it).
    """
    if not available(snapshot) or type(enabled) is not bool:
        raise protocol.DeviceError('access_unsupported')
    prior_access = snapshot.info['access']
    if prior_access.owner:
        raise protocol.DeviceError('device_owned', prior_access.owner)
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        info = _scope(receiver, snapshot)
        state = receiver.gpa6_state()
        if info['access'] != prior_access or state != snapshot.state_token:
            raise protocol.DeviceError('rgb_stale')
        slot = snapshot.config.profile
        raw, fingerprint = _settings(receiver, slot, state)
        if bool(raw[THIRD_PARTY_OFFSET]) != prior_access.enabled:
            raise protocol.DeviceError('access_verify')
        if prior_access.enabled == enabled:
            return snapshot
        _backup(raw, service._scoped_backup_directory(snapshot, backup_dir))
        # Recheck after potentially slow disk I/O. GET_CONTROL has a volatile
        # claim not covered by A1, so query it just before the write.
        if (receiver.gpa6_state() != state or receiver.gpa6_ram_info(1) != fingerprint
                or _scope(receiver, snapshot)['access'] != prior_access
                or receiver.gpa6_state() != state
                or receiver.access_status() != prior_access):
            raise protocol.DeviceError('rgb_stale')
        ack = receiver.request_gpa6_payload(0xa0, bytes((0x25, enabled)), 2, v21=False)
        if ack != bytes((0, 0x25)):
            raise protocol.DeviceError('access_verify')
        expected = bytearray(raw)
        expected[THIRD_PARTY_OFFSET] = int(enabled)
        expected = bytes(expected)
        expected_state = state[:-1] + (_global_crc(expected),)
        actual, _ = _settings(receiver, slot, expected_state)
        if actual != expected:
            raise protocol.DeviceError('access_verify')
        info = _scope(receiver, snapshot)
        if info['access'].enabled != enabled or receiver.gpa6_state() != expected_state:
            raise protocol.DeviceError('access_verify')
        probe_custom = any(not p.disabled for k, p in snapshot.probes.items() if k in model.CUSTOM_KINDS)
        fresh = service.collect_snapshot(receiver, probe_custom=probe_custom)
        if (model.snapshot_key(fresh) != model.snapshot_key(snapshot)
                or fresh.state_token != expected_state
                or fresh.info['access'].enabled != enabled):
            raise protocol.DeviceError('access_verify')
        return fresh
