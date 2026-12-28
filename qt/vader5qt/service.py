"""Thin device service around the existing GTK-free gui modules.

Nothing here is called on application start-up or page navigation.  The Qt
bridge invokes these functions only from explicit user actions (read/apply
buttons), and tests inject a synthetic transport/factory.
"""
import os
import hashlib
from dataclasses import dataclass, replace
from pathlib import Path
import time

from . import compat
from .model import (CUSTOM_KINDS, A3_KINDS, DeviceSnapshot, DigestProbe,
                    LstaStatus, parse_lsta, supports_layer,
                    EXTENSIONS_REQUIRED, snapshot_key)

lighting = compat.lighting
protocol = compat.protocol


def backup_directory():
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
    else:
        base = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share'))
    return base / 'vader5-control' / 'backups'


def _disabled_capabilities(reason='disabled'):
    return lighting.CustomCapabilities(
        lighting.DynamicLightingCapability(False, reason),
        lighting.DynamicReactionsCapability(False, reason),
        lighting.CustomAnimationCapability(False, reason),
    )


def _probe_digest(receiver, kind, probe_custom):
    if kind in CUSTOM_KINDS and not probe_custom:
        return DigestProbe(kind, disabled=True)
    try:
        status, slot, total, crc = receiver.gpa6_record_digest(kind)
    except (protocol.DeviceError, OSError, ValueError) as error:
        return DigestProbe(kind, error=str(error))
    return DigestProbe(kind, status=status, slot=slot, total=total, crc=crc)


def _read_lsta(receiver, probe):
    if probe.disabled:
        return LstaStatus(False, 'disabled',
                          detail='LSTA (kind 11): опрос расширенных записей отключён')
    if probe.error:
        return LstaStatus(False, 'format',
                          detail=f'LSTA (kind 11): ошибка A3 — {probe.error}')
    if probe.status != 0:
        return LstaStatus(
            False, 'absent',
            detail='LSTA (kind 11) отсутствует в прошивке; владелец не угадывается')
    if probe.total != 8:
        return LstaStatus(
            False, 'format',
            detail=f'LSTA: A3 сообщает {probe.total} байт вместо 8')
    try:
        state = receiver.gpa6_state()
        active_slot = state[0]
        slot, _fingerprint, raw = receiver.read_ram_gpa6(
            11, expected_slot=active_slot)
    except (protocol.DeviceError, OSError, ValueError) as error:
        return LstaStatus(
            False, 'format',
            detail=f'LSTA (kind 11) не прочитана: {error}')
    if slot != active_slot:
        return LstaStatus(
            False, 'format',
            detail='LSTA (kind 11): слот изменился во время чтения')
    return parse_lsta(raw)


def collect_snapshot(receiver, probe_custom=True):
    """Read identity, LGHT config and read-only A3 digests on an open session."""
    info = receiver.information()
    dialect = info.get('dialect') or getattr(receiver, 'dialect', None) or 'legacy'
    state_before = receiver.gpa6_state() if dialect == 'gpa6' else None
    config = receiver.read()
    probes = {}
    if dialect == 'gpa6':
        for kind in A3_KINDS:
            probes[kind] = _probe_digest(receiver, kind, probe_custom)
        if probe_custom:
            capabilities = receiver.custom_capabilities(probe=True)
        else:
            capabilities = _disabled_capabilities('disabled')
        lsta = _read_lsta(receiver, probes[11])
        # Reject a mixture of records from different active slots, including
        # a change between complete individual reads.
        expected = state_before[0]
        if config.profile != expected or receiver.gpa6_state() != state_before:
            raise lighting.LightingError('rgb_stale')
        if any(probe.slot != expected for probe in probes.values()
               if probe.status == 0 and not probe.disabled and not probe.error):
            raise lighting.LightingError('rgb_stale')
        if any(cap.record.profile != expected or cap.record.device != config.device
               for cap in (capabilities.lighting, capabilities.reactions, capabilities.animation)
               if cap.available and cap.record is not None):
            raise lighting.LightingError('rgb_stale')
    else:
        capabilities = _disabled_capabilities('legacy')
        lsta = LstaStatus(False, 'legacy', detail='LSTA доступна только в GPA6')
    snapshot = DeviceSnapshot(info=info, dialect=dialect, config=config,
                              probes=probes, capabilities=capabilities,
                              read_at=time.time(), lsta=lsta, state_token=state_before)
    # Add a qualified global record to the same explicit device snapshot, not
    # a new page or implicit write. Older/unknown devices retain their path.
    from . import global_options
    if global_options.qualifies(snapshot):
        probes[1] = _probe_digest(receiver, 1, True)
        if receiver.gpa6_state() != state_before:
            raise lighting.LightingError('rgb_stale')
        if global_options.record_supported(snapshot):
            snapshot = replace(snapshot, global_raw=global_options.read_from_receiver(receiver, snapshot))
    if probe_custom and dialect == 'gpa6':
        from . import gpa6_debounce, gpa6_rebound, gpa6_stick_options
        try:
            native = gpa6_stick_options.probe(receiver, snapshot)
        except (protocol.DeviceError, OSError, ValueError):
            # A matching but malformed response is not evidence that the old
            # private write route is safe. Hide only the optional controls.
            native = False
        if native is not False:
            jitter = gpa6_debounce.probe(receiver, snapshot)
            rebound = gpa6_rebound.probe(receiver, snapshot)
            if native is not None:
                jitter = gpa6_stick_options.qualify_config(receiver, snapshot, native, 13, jitter, gpa6_debounce.DebounceConfig)
                rebound = gpa6_stick_options.qualify_config(receiver, snapshot, native, 14, rebound, gpa6_rebound.ReboundConfig)
            snapshot = replace(snapshot, dbcf=jitter, rbcf=rebound, stock_stick_options=native)
        if receiver.gpa6_state() != state_before:
            raise lighting.LightingError('rgb_stale')
    return snapshot


def read_device_snapshot(probe_custom=True, receiver_factory=None):
    factory = receiver_factory or lighting.Receiver
    with factory() as receiver:
        return collect_snapshot(receiver, probe_custom=probe_custom)


def _before_for(snapshot, target):
    if isinstance(target, lighting.DynamicLightingRecord):
        cap = getattr(snapshot.capabilities, 'lighting', None) if snapshot else None
        return getattr(cap, 'record', None)
    if isinstance(target, lighting.DynamicReactionsRecord):
        cap = getattr(snapshot.capabilities, 'reactions', None) if snapshot else None
        return getattr(cap, 'record', None)
    if isinstance(target, lighting.CustomAnimationRecord):
        cap = getattr(snapshot.capabilities, 'animation', None) if snapshot else None
        return getattr(cap, 'record', None)
    return getattr(snapshot, 'config', None)


@dataclass(frozen=True)
class AppliedSnapshot:
    records: object
    snapshot: DeviceSnapshot
    persistence_verified: bool


def _scoped_backup_directory(snapshot, backup_dir):
    if backup_dir is not None:
        return Path(backup_dir)
    key = snapshot_key(snapshot)
    if key is None:
        raise lighting.LightingError('rgb_profile')
    identity = hashlib.sha256(repr(key[:-1]).encode('utf-8')).hexdigest()[:20]
    return backup_directory() / identity / f'profile-{key[-1] + 1}'


def _check_scope(snapshot, records):
    key = snapshot_key(snapshot)
    if key is None or any(record is None or record.device != snapshot.config.device
                          or record.profile != snapshot.config.profile for record in records):
        raise lighting.LightingError('rgb_profile')


def _validate_current_scope(receiver, snapshot):
    """The snapshot is only a candidate, not an assurance of live connection."""
    info = receiver.information()
    if (receiver.device != snapshot.config.device or
            snapshot_key(replace(snapshot, info=info, dialect=info.get('dialect') or snapshot.dialect)) != snapshot_key(snapshot)):
        raise lighting.LightingError('rgb_profile')
    if snapshot.dialect == 'gpa6':
        if snapshot.state_token is None or receiver.gpa6_state() != snapshot.state_token:
            raise lighting.LightingError('rgb_stale')
        if snapshot.lsta and snapshot.lsta.available:
            current = _read_lsta(receiver, _probe_digest(receiver, 11, True))
            if not current.available or current.raw != snapshot.lsta.raw:
                raise lighting.LightingError('rgb_stale')
        if receiver.gpa6_state() != snapshot.state_token:
            raise lighting.LightingError('rgb_stale')


def refresh_volatile_access(snapshot, receiver_factory=None, *, sleep=time.sleep):
    """Only GET_CONTROL and identity/scope reads; preserve all configuration drafts."""
    if snapshot is None or snapshot.config is None:
        raise protocol.DeviceError('rgb_stale')
    from . import access_service
    if not access_service.available(snapshot):
        return snapshot
    factory = receiver_factory or lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        def scope():
            if snapshot.dialect == 'gpa6':
                receiver.gpa6_identity()
                _validate_current_scope(receiver, snapshot)
            else:
                info = receiver.information()
                if (receiver.device != snapshot.config.device
                        or not compat.device.legacy_access_qualified(info)
                        or compat.device.legacy_access_identity(info) != compat.device.legacy_access_identity(snapshot.info)
                        or receiver.current_profile() != snapshot.config.profile):
                    raise protocol.DeviceError('rgb_stale')
        scope()
        # A request queued by SDL close may settle just after the HID handle
        # closes. Read-only bounded polling, never releasing a shared owner.
        for attempt in range(5):
            access = receiver.access_status()
            if not access.owner or not access.enabled or attempt == 4:
                break
            sleep(.12)
        scope()
        access = receiver.access_status()
        if snapshot.dialect == 'gpa6' and receiver.gpa6_state() != snapshot.state_token:
            raise protocol.DeviceError('rgb_stale')
        if snapshot.dialect == 'legacy' and receiver.current_profile() != snapshot.config.profile:
            raise protocol.DeviceError('rgb_stale')
        return replace(snapshot, info={**snapshot.info, 'access': access})


def _read_verified_result(receiver, snapshot, result):
    """After A7, validate the actual fresh snapshot, not an optimistic cache."""
    records = result if isinstance(result, tuple) else (result,)
    probe_custom = any(not probe.disabled for kind, probe in snapshot.probes.items() if kind in CUSTOM_KINDS)
    fresh = collect_snapshot(receiver, probe_custom=probe_custom)
    if snapshot_key(fresh) != snapshot_key(snapshot):
        raise lighting.LightingError('rgb_stale')
    if any(_before_for(fresh, record) != record for record in records):
        raise lighting.LightingError('rgb_verify')
    lsta = fresh.lsta
    prior = snapshot.lsta
    if prior and prior.available and (not lsta or not lsta.available):
        raise lighting.LightingError('rgb_verify', 'LSTA не прочитана после A7; сохранение не подтверждено.')
    if lsta and lsta.available:
        target = records[-1]
        owner = (2 if isinstance(target, lighting.CustomAnimationRecord) else
                 1 if isinstance(target, (lighting.DynamicLightingRecord,
                                           lighting.DynamicReactionsRecord)) else 0)
        if lsta.owner != owner or lsta.dirty or lsta.save_error:
            raise lighting.LightingError('rgb_verify', 'LSTA после A7: владелец, dirty или ошибка сохранения не подтверждены.')
        return AppliedSnapshot(result, fresh, True)
    # Old firmware has no LSTA. Exact RAM readback was verified, but durable
    # storage was not independently confirmed.
    return AppliedSnapshot(result, fresh, False)


def apply_target(snapshot, target, backup_dir=None, receiver_factory=None, *, with_snapshot=False):
    """Backup and write with the existing Receiver.write transaction."""
    if isinstance(target, (lighting.DynamicLightingRecord,
                           lighting.DynamicReactionsRecord,
                           lighting.CustomAnimationRecord)):
        if not supports_layer(snapshot, target.config):
            raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
    before = _before_for(snapshot, target)
    if before is None:
        raise lighting.LightingError('rgb_unsupported', 'Нет исходной записи для безопасной записи.')
    _check_scope(snapshot, (before, target))
    directory = _scoped_backup_directory(snapshot, backup_dir)
    lighting.backup(before, directory)
    factory = receiver_factory or lighting.Receiver
    with factory(before.device) as receiver:
        _validate_current_scope(receiver, snapshot)
        result = receiver.write(before, target, backup_dir=directory)
        return _read_verified_result(receiver, snapshot, result) if with_snapshot else result


def apply_preset(snapshot, targets, backup_dir=None, receiver_factory=None, *, with_snapshot=False):
    """Apply a complete custom preset without carrying over old reactions."""
    if len(targets) != 2 or not all(supports_layer(snapshot, t.config) for t in targets):
        raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
    before = tuple(_before_for(snapshot, target) for target in targets)
    if any(record is None for record in before):
        raise lighting.LightingError('rgb_unsupported')
    _check_scope(snapshot, (*before, *targets))
    directory = _scoped_backup_directory(snapshot, backup_dir)
    for record in before:
        lighting.backup(record, directory)
    factory = receiver_factory or lighting.Receiver
    with factory(before[0].device) as receiver:
        _validate_current_scope(receiver, snapshot)
        result = receiver.write_lighting_preset(before, targets, backup_dir=directory)
        return _read_verified_result(receiver, snapshot, result) if with_snapshot else result
