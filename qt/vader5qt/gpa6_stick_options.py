"""Restored 7.1 hardware option selectors transported in qualified GPA6 frames.

A successful 03 report is the only capability advertisement. 13 writes the
same logical setting as DBCF/RBCF on the fork. The latter are used only for
persistence readback (or older-firmware fallback). Upstream's native-only
implementation exposes live state, not completion of queued flash saving.
"""
from dataclasses import replace
import json
import os
import time
from . import compat, input_service, model, service
from backup_files import open_backup

protocol = compat.protocol
OPTIONS = {13: (5, 0x10, 'dbcf'), 14: (7, 0x40, 'rbcf')}
CAPABILITIES = 0x70


def _scope(receiver, snapshot, require_access=False):
    receiver.gpa6_identity()
    service._validate_current_scope(receiver, snapshot)
    if require_access:
        access = receiver.access_status()
        if access.owner:
            raise protocol.DeviceError('device_owned', access.owner)
        if not access.enabled:
            raise protocol.DeviceError('access_unsupported', 'Third-party access is disabled')


def _read_report(receiver):
    # Standard GPA6 command body, NOT legacy compact HID request. Firmware
    # accepts additive checksum at byte31; response payload is 8 bytes.
    raw = receiver.request_gpa6_payload(0x03, b'', 8, timeout=.4, v21=False)
    if (len(raw) != 8 or raw[0] != CAPABILITIES or raw[1] & ~raw[0]
            or raw[2:4] != bytes(2) or raw[5:] != bytes(3)):
        raise protocol.DeviceError('device_format', '03 stick option capability')
    return raw


def probe(receiver, snapshot):
    if not input_service.gpa6_input_available(snapshot):
        return None
    if receiver.device != snapshot.config.device:
        raise protocol.DeviceError('rgb_profile')
    receiver.gpa6_identity()
    try:
        raw = _read_report(receiver)
    except protocol.DeviceError as error:
        if error.key == 'rgb_timeout':
            # Older qualified custom firmware does not implement 03.
            return None
        raise
    _scope(receiver, snapshot)
    return raw


def _absent_private(receiver, snapshot, kind):
    # A missing optional record is explicitly status 4, zero length/CRC.
    # A bad read, malformed record or unknown status is NOT native-only.
    try:
        return receiver.gpa6_record_digest(kind) == (4, snapshot.config.profile, 0, 0)
    except (protocol.DeviceError, OSError, ValueError):
        return False


def qualify_config(receiver, snapshot, raw, kind, private, cls):
    enabled = bool(raw[1] & OPTIONS[kind][1])
    if private is not None:
        if private.enabled != enabled:
            return None
        return replace(private, route='native-verified')
    if _absent_private(receiver, snapshot, kind):
        return cls(snapshot.config.profile, bytes((enabled,)), None, 'native-live')
    return None


def read_config(receiver, snapshot, kind, private_read, cls, *, require_access=False):
    _scope(receiver, snapshot, require_access)
    raw = _read_report(receiver)
    before = getattr(snapshot, OPTIONS[kind][2])
    if before.route == 'native-verified':
        current = private_read(receiver, snapshot, require_access=require_access)
        if current is None or current.enabled != bool(raw[1] & OPTIONS[kind][1]):
            raise protocol.DeviceError('rgb_stale')
        current = replace(current, route='native-verified')
    elif before.route == 'native-live' and _absent_private(receiver, snapshot, kind):
        current = cls(snapshot.config.profile, bytes((bool(raw[1] & OPTIONS[kind][1]),)), None, 'native-live')
    else:
        raise protocol.DeviceError('rgb_stale')
    _scope(receiver, snapshot, require_access)
    return current


def _backup(snapshot, kind, report, before, directory):
    directory = service._scoped_backup_directory(snapshot, directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = OPTIONS[kind][2]
    record = {'device': snapshot.config.device, 'format': 'gpa6-stock-stick-options',
              'scope': 'global', 'selector': OPTIONS[kind][0], 'status03': report.hex()}
    if before.route == 'native-verified':
        record.update({'raw': before.raw.hex(), 'crc32': before.fingerprint[2]})
    path, stream = open_backup(directory / (key + '-before-%d.json' % time.time_ns()))
    with stream:
        json.dump(record, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    if json.loads(path.read_text(encoding='utf-8')) != record:
        raise protocol.DeviceError('rgb_verify', 'stock stick options backup mismatch')


def apply(snapshot, enabled, kind, private_read, cls, backup_dir, receiver_factory, *, sleep=time.sleep):
    selector, bit, key = OPTIONS[kind]
    other = OPTIONS[14 if kind == 13 else 13][2]
    before = getattr(snapshot, key)
    report_before = snapshot.stock_stick_options
    if (not input_service.gpa6_input_available(snapshot) or not isinstance(before, cls)
            or before.route not in ('native-verified', 'native-live') or before.status == 1
            or type(enabled) is not bool or not report_before
            or (before.enabled == enabled and before.status == 0)):
        raise protocol.DeviceError('input_format')
    desired = bytearray(report_before)
    desired[1] = desired[1] | bit if enabled else desired[1] & ~bit
    desired = bytes(desired)
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        def guard():
            if (read_config(receiver, snapshot, kind, private_read, cls, require_access=True) != before
                    or _read_report(receiver) != report_before):
                raise protocol.DeviceError('rgb_stale')
        guard()
        _backup(snapshot, kind, report_before, before, backup_dir)
        guard()
        # Exactly one write. 13 reply byte5 is the requested value, not the
        # selector; an ACK does not prove that the queued write completed.
        ack = receiver.request_gpa6_payload(0x13, bytes((selector, enabled)), 1, v21=False)
        if ack != bytes((enabled,)):
            raise protocol.DeviceError('rgb_verify', '13 acknowledgment differs')
        for attempt in range(10):
            _scope(receiver, snapshot, True)
            actual = _read_report(receiver)
            if actual not in (report_before, desired):
                raise protocol.DeviceError('rgb_stale')
            if before.route == 'native-live':
                if actual == desired:
                    current = cls(before.slot, bytes((enabled,)), None, 'native-live')
                    break
            else:
                try:
                    current = private_read(receiver, snapshot, require_access=True)
                except protocol.DeviceError as error:
                    if error.key != 'rgb_stale':
                        raise
                    _scope(receiver, snapshot, True)
                    current = None
                if current is not None and current.status == 2:
                    raise protocol.DeviceError('rgb_verify', 'stick option save/readback failed')
                if current is not None and current.status == 0:
                    if current.enabled == enabled and actual == desired:
                        current = replace(current, route='native-verified')
                        break
                    # Bounded reads allow a transition between 03 and A3.
            if attempt < 9:
                sleep(.1)
        else:
            raise protocol.DeviceError('rgb_verify', 'stick option completion unconfirmed; read again')
        fresh = service.collect_snapshot(receiver, probe_custom=True)
        if (model.snapshot_key(fresh) != model.snapshot_key(snapshot)
                or fresh.state_token != snapshot.state_token
                or fresh.probes != snapshot.probes or fresh.global_raw != snapshot.global_raw
                or getattr(fresh, key) != current or getattr(fresh, other) != getattr(snapshot, other)
                or fresh.stock_stick_options != desired):
            raise protocol.DeviceError('rgb_stale')
        _scope(receiver, fresh, True)
        return fresh
