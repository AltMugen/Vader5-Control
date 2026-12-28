"""Optional global stick rebound suppression: exact independent RBCF v1 capability.

A4 acknowledges staging only. Poll a bounded read-only A3 status until Main
has persisted and read back its separate key; never send A7 or retry writes.
"""
from dataclasses import dataclass
import json
import os
import time
from . import compat, input_service, model, service
from backup_files import open_backup

protocol = compat.protocol
KIND = 14
SETTLED, PENDING, FAILED = range(3)


@dataclass(frozen=True)
class ReboundConfig:
    slot: int
    raw: bytes
    fingerprint: tuple | None
    route: str = "private"

    @property
    def enabled(self):
        return bool(self.raw[0] if self.route == "native-live" else self.raw[5])

    @property
    def status(self):
        return SETTLED if self.route == "native-live" else self.raw[6]


def _scope(receiver, snapshot, require_access=False):
    receiver.gpa6_identity()
    service._validate_current_scope(receiver, snapshot)
    if require_access:
        access = receiver.access_status()
        if access.owner:
            raise protocol.DeviceError('device_owned', access.owner)
        if not access.enabled:
            raise protocol.DeviceError('access_unsupported', 'Third-party access is disabled')


def _private_read(receiver, snapshot, *, require_access=False):
    if not input_service.gpa6_input_available(snapshot):
        return None
    _scope(receiver, snapshot, require_access)
    status, slot, total, crc = receiver.gpa6_record_digest(KIND)
    if status != 0 or total != 8:
        return None
    if slot != snapshot.config.profile:
        raise protocol.DeviceError('rgb_profile')
    try:
        got, fingerprint, raw = receiver.read_ram_gpa6(KIND, expected_slot=slot)
    except protocol.DeviceError as error:
        # A3 can settle between the inner digest and page. Only a changed
        # RBCF digest in the same slot warrants treating this as stale data.
        if error.key == 'rgb_checksum':
            latest = receiver.gpa6_ram_info(KIND)
            if latest[:2] == (slot, total) and latest[2] != crc:
                raise protocol.DeviceError('rgb_stale') from error
        raise
    if (got, fingerprint) != (slot, (slot, total, crc)):
        raise protocol.DeviceError('rgb_stale')
    if len(raw) != 8 or raw[:5] != b'RBCF\x01' or raw[5] > 1 or raw[6] > FAILED or raw[7]:
        return None
    _scope(receiver, snapshot, require_access)
    if receiver.gpa6_ram_info(KIND) != fingerprint:
        raise protocol.DeviceError('rgb_stale')
    return ReboundConfig(slot, raw, fingerprint)


def read(receiver, snapshot, *, require_access=False):
    before = snapshot.rbcf
    if before is not None and before.route != 'private':
        from . import gpa6_stick_options
        return gpa6_stick_options.read_config(receiver, snapshot, KIND, _private_read,
                                               ReboundConfig, require_access=require_access)
    return _private_read(receiver, snapshot, require_access=require_access)


def probe(receiver, snapshot):
    """Unknown/older firmware stays hidden. No write/service command."""
    if not input_service.gpa6_input_available(snapshot):
        return None
    try:
        # Cheap optional capability query first. Old/stock firmware does not
        # acquire the extra scope or fetch a page it cannot supply.
        status, _slot, total, _crc = receiver.gpa6_record_digest(KIND)
        if status != 0 or total != 8:
            return None
        return _private_read(receiver, snapshot)
    except (protocol.DeviceError, OSError, ValueError):
        return None


def _backup(snapshot, before, directory):
    directory = service._scoped_backup_directory(snapshot, directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = {'device': snapshot.config.device, 'format': 'gpa6-rbcf-v1',
              'scope': 'global', 'raw': before.raw.hex(), 'crc32': before.fingerprint[2]}
    path, stream = open_backup(directory / ('rbcf-before-%d.json' % time.time_ns()))
    with stream:
        json.dump(record, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    if json.loads(path.read_text(encoding='utf-8')) != record:
        raise protocol.DeviceError('rgb_verify', 'RBCF backup mismatch')


def apply(snapshot, enabled, backup_dir=None, receiver_factory=None, *, sleep=time.sleep):
    before = snapshot.rbcf
    if isinstance(before, ReboundConfig) and before.route != 'private':
        from . import gpa6_stick_options
        return gpa6_stick_options.apply(snapshot, enabled, KIND, _private_read, ReboundConfig,
                                        backup_dir, receiver_factory, sleep=sleep)
    if (not input_service.gpa6_input_available(snapshot) or not isinstance(before, ReboundConfig)
            or before.status == PENDING or type(enabled) is not bool
            or (before.enabled == enabled and before.status == SETTLED)):
        raise protocol.DeviceError('input_format')
    raw = b'RBCF\x01' + bytes((enabled, 0, 0))
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        from . import gpa6_stick_options
        # A previous snapshot qualified the old private record. If firmware
        # has since gained 03, re-read instead of choosing the old write route.
        if gpa6_stick_options.probe(receiver, snapshot) is not None:
            raise protocol.DeviceError('rgb_stale')
        if read(receiver, snapshot, require_access=True) != before:
            raise protocol.DeviceError('rgb_stale')
        _backup(snapshot, before, backup_dir)

        def guard():
            if read(receiver, snapshot, require_access=True) != before:
                raise protocol.DeviceError('rgb_stale')

        receiver.write_ram_gpa6(KIND, raw, before.slot,
                                expected_before=before.fingerprint, before_commit=guard)
        # A3 can change between the digest and page as the settings task
        # finishes. Recheck scope and retry reads only, never repeat A4.
        for attempt in range(10):
            try:
                current = read(receiver, snapshot, require_access=True)
            except protocol.DeviceError as error:
                if error.key != 'rgb_stale':
                    raise
                _scope(receiver, snapshot, True)
                current = None
            if current is not None and current.status == FAILED:
                raise protocol.DeviceError('rgb_verify', 'RBCF save/readback failed')
            if current is not None and current.status == SETTLED:
                if current.raw != raw:
                    raise protocol.DeviceError('rgb_verify', 'RBCF effective setting differs')
                break
            if attempt < 9:
                sleep(0.1)
        else:
            raise protocol.DeviceError('rgb_verify', 'RBCF completion unconfirmed; read again')
        fresh = service.collect_snapshot(receiver, probe_custom=True)
        if (model.snapshot_key(fresh) != model.snapshot_key(snapshot)
                or fresh.state_token != snapshot.state_token
                or fresh.probes != snapshot.probes or fresh.global_raw != snapshot.global_raw
                or fresh.rbcf != current or fresh.dbcf != snapshot.dbcf):
            raise protocol.DeviceError('rgb_stale')
        _scope(receiver, fresh, True)
        return fresh
