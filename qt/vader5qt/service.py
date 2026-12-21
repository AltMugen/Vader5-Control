"""Thin device service around the existing GTK-free gui modules.

Nothing here is called on application start-up or page navigation.  The Qt
bridge invokes these functions only from explicit user actions (read/apply
buttons), and tests inject a synthetic transport/factory.
"""
import os
from pathlib import Path
import time

from . import compat
from .model import (CUSTOM_KINDS, A3_KINDS, DeviceSnapshot, DigestProbe,
                    LstaStatus, parse_lsta, supports_layer,
                    EXTENSIONS_REQUIRED)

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
    config = receiver.read()
    probes = {}
    if dialect == 'gpa6':
        for kind in A3_KINDS:
            probes[kind] = _probe_digest(receiver, kind, probe_custom)
        if probe_custom:
            capabilities = receiver.custom_capabilities(probe=True)
        else:
            capabilities = _disabled_capabilities('disabled')
        lsta = _read_lsta(receiver, probes[11]) if probe_custom else _read_lsta(
            receiver, probes[11])
    else:
        capabilities = _disabled_capabilities('legacy')
        lsta = LstaStatus(False, 'legacy', detail='LSTA доступна только в GPA6')
    return DeviceSnapshot(info=info, dialect=dialect, config=config,
                          probes=probes, capabilities=capabilities,
                          read_at=time.time(), lsta=lsta)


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


def apply_target(snapshot, target, backup_dir=None, receiver_factory=None):
    """Backup and write with the existing Receiver.write transaction."""
    if isinstance(target, (lighting.DynamicLightingRecord,
                           lighting.DynamicReactionsRecord,
                           lighting.CustomAnimationRecord)):
        if not supports_layer(snapshot, target.config):
            raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
    before = _before_for(snapshot, target)
    if before is None:
        raise lighting.LightingError('rgb_unsupported', 'Нет исходной записи для безопасной записи.')
    directory = Path(backup_dir) if backup_dir is not None else backup_directory()
    lighting.backup(before, directory)
    factory = receiver_factory or lighting.Receiver
    with factory(before.device) as receiver:
        return receiver.write(before, target, backup_dir=directory)


def apply_preset(snapshot, targets, backup_dir=None, receiver_factory=None):
    """Apply a complete custom preset without carrying over old reactions."""
    if len(targets) != 2 or not all(supports_layer(snapshot, t.config) for t in targets):
        raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
    before = tuple(_before_for(snapshot, target) for target in targets)
    if any(record is None for record in before):
        raise lighting.LightingError('rgb_unsupported')
    directory = Path(backup_dir) if backup_dir is not None else backup_directory()
    for record in before:
        lighting.backup(record, directory)
    factory = receiver_factory or lighting.Receiver
    with factory(before[0].device) as receiver:
        return receiver.write_lighting_preset(before, targets, backup_dir=directory)
