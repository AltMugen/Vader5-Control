"""Separate qualified GPA6 A0/25 and legacy F5 0x11 access options."""
import binascii
import os
from pathlib import Path
import time
from dataclasses import replace
from . import compat, model, service
from backup_files import open_backup

protocol = compat.protocol
# CURRENT_SETTINGS is mode, slot, 80-byte GlobalConfig. Offset from layout.h.
THIRD_PARTY_OFFSET = 49


def gpa6_available(snapshot):
    if snapshot is None or snapshot.dialect != 'gpa6' or not snapshot.config or not snapshot.state_token:
        return False
    info = snapshot.info
    return (info.get('firmware_value') == 0x7228 and info.get('device_type') == 130
            and info.get('features') == 0x27 and info.get('access') is not None
            and snapshot.config.profile == snapshot.state_token[0])


def legacy_available(snapshot):
    if snapshot is None or snapshot.dialect!='legacy' or not snapshot.config:
        return False
    info=snapshot.info or {}
    return (compat.device.legacy_access_qualified(info)
            and getattr(snapshot.config,'format',None)=='legacy'
            and snapshot.config.device==info.get('device')
            and model.snapshot_key(snapshot) is not None)


def available(snapshot):
    return gpa6_available(snapshot) or legacy_available(snapshot)


def _legacy_scope(receiver,snapshot,expected_access):
    info=receiver.information()
    if (receiver.device!=snapshot.config.device
            or not compat.device.legacy_access_qualified(info)
            or compat.device.legacy_access_identity(info)!=compat.device.legacy_access_identity(snapshot.info)
            or info['access']!=expected_access
            or receiver.current_profile()!=snapshot.config.profile):
        raise protocol.DeviceError('rgb_stale')
    if info['access'].owner:
        raise protocol.DeviceError('device_owned',info['access'].owner)
    return info


def _apply_legacy(snapshot,enabled,receiver_factory=None):
    if not legacy_available(snapshot) or type(enabled) is not bool:
        raise protocol.DeviceError('access_unsupported')
    prior=snapshot.info['access']
    if prior.owner:
        raise protocol.DeviceError('device_owned',prior.owner)
    factory=receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        info=_legacy_scope(receiver,snapshot,prior)
        if prior.enabled==enabled:
            return snapshot
        # Session.set_access performs its own final information/owner and
        # exact expected-state check before the existing nullable 0x11 write.
        # It also verifies the unchanged four other access flags afterwards.
        after=receiver.set_access(enabled,expected_info=info)
        if (not compat.device.legacy_access_qualified(after)
                or compat.device.legacy_access_identity(after)!=compat.device.legacy_access_identity(info)
                or after['access'].enabled!=enabled
                or after['access'].flags[:4]!=prior.flags[:4]):
            raise protocol.DeviceError('access_verify')
        fresh=service.collect_snapshot(receiver,probe_custom=False)
        if (not legacy_available(fresh) or model.snapshot_key(fresh)!=model.snapshot_key(snapshot)
                or compat.device.legacy_access_identity(fresh.info)!=compat.device.legacy_access_identity(info)
                or fresh.info['access'].enabled!=enabled
                or fresh.info['access'].flags[:4]!=prior.flags[:4]):
            raise protocol.DeviceError('access_verify')
        return fresh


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
    path, stream = open_backup(path, binary=True)
    with stream:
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
    if legacy_available(snapshot):
        return _apply_legacy(snapshot,enabled,receiver_factory)
    if not gpa6_available(snapshot) or type(enabled) is not bool:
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
