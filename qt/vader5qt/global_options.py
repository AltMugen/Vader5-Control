"""Guarded A0 globals for qualified Vader 5 Pro GPA6 (Main 7.2.2.8).

Firmware source: main/profile/global_config.h, protocol/option_commands.c,
protocol/profiles.c and control/sleep_policy.c. CURRENT_SETTINGS includes the
mode and slot before the 80-byte GlobalConfig. SAVE_LATER is not flash proof.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import time
from . import access_service, compat, model, service

protocol = compat.protocol
SLEEP_CHOICES = (0, 1, 5, 15, 60, 180, 255)


@dataclass(frozen=True)
class Option:
    key: int
    offset: int
    choices: tuple
    boolean: bool = False

    def known(self, value):
        if self.key == 0x20:  # every byte has a defined minute/default meaning
            return 0 <= value <= 255
        return value in self.choices

    def accepts(self, value):
        return (type(value) is bool if self.boolean else type(value) is int) and value in self.choices


# Put permission last so no remaining operation follows a permission revocation.
OPTIONS = {
    'quickSwitch': Option(0x14, 6, (False, True), True),
    'localMapping': Option(0x17, 42, (False, True), True),
    'autoCenter': Option(0x19, 41, (False, True), True),
    'sleepMinutes': Option(0x20, 5, SLEEP_CHOICES),
    'stickBits': Option(0x22, 45, (8, 9, 10, 11, 12)),
    'xinputHome': Option(0x26, 54, (False, True), True),
    'thirdParty': Option(0x25, 49, (False, True), True),
}


def qualifies(snapshot):
    """Custom LSTA extension distinguishes the firmware whose sleep semantics we know."""
    return bool(access_service.available(snapshot) and snapshot.lsta and snapshot.lsta.available
                and snapshot.lsta.supports_extensions)


def record_supported(snapshot):
    if not qualifies(snapshot):
        return False
    probe = snapshot.probes.get(1)
    return bool(probe and not probe.disabled and not probe.error and probe.status == 0
                and probe.slot == snapshot.config.profile and probe.total == 82)


def view(raw):
    if raw is None or len(raw) != 82:
        return {}
    result = {}
    for name, option in OPTIONS.items():
        value = raw[option.offset]
        known = option.known(value)
        result[name] = {'supported': known, 'raw': value,
                        'value': bool(value) if option.boolean and known else value}
    return result


def editable(snapshot):
    access = snapshot.info.get('access') if snapshot else None
    return bool(record_supported(snapshot) and snapshot.global_raw is not None and access is not None
                and not access.owner)


def _check_scope(receiver, snapshot, state, access_enabled, *, owner_free):
    info = access_service._scope(receiver, snapshot)
    actual = info['access']
    if owner_free and actual.owner:
        raise protocol.DeviceError('device_owned', actual.owner)
    if (actual.enabled != access_enabled or receiver.gpa6_state() != state
            or receiver.access_status() != actual):
        raise protocol.DeviceError('rgb_stale')
    return actual


def _settings(receiver, slot, state):
    # Unlike the older single-option writer, permit unknown raw boolean bytes
    # to be inspected and preserved. view()/apply() disable edits to them.
    read_slot, fingerprint, raw = receiver.read_ram_gpa6(1, expected_slot=slot)
    if (read_slot != slot or len(raw) != 82 or raw[1] != slot
            or access_service._global_crc(raw) != state[-1]):
        raise protocol.DeviceError('global_verify')
    if receiver.gpa6_state() != state or receiver.gpa6_ram_info(1) != fingerprint:
        raise protocol.DeviceError('rgb_stale')
    return raw, fingerprint


def read_from_receiver(receiver, snapshot):
    """Coherent whole settings record captured under the same A1/A3 scope."""
    if not record_supported(snapshot):
        return None
    state = snapshot.state_token
    access = snapshot.info['access']
    if _check_scope(receiver, snapshot, state, access.enabled, owner_free=False) != access:
        raise protocol.DeviceError('rgb_stale')
    raw, fingerprint = _settings(receiver, snapshot.config.profile, state)
    probe = snapshot.probes[1]
    if fingerprint != (probe.slot, probe.total, probe.crc) or bool(raw[49]) != access.enabled:
        raise protocol.DeviceError('rgb_stale')
    if _check_scope(receiver, snapshot, state, access.enabled, owner_free=False) != access:
        raise protocol.DeviceError('rgb_stale')
    return raw


def _backup(snapshot, raw, directory):
    root = service._scoped_backup_directory(snapshot, directory)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / f'global-before-options-{time.time_ns()}-profile{snapshot.config.profile+1}.bin'
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise protocol.DeviceError('rgb_verify', 'global backup mismatch')
    return path


@dataclass(frozen=True)
class GlobalWrite:
    snapshot: model.DeviceSnapshot
    confirmed: tuple
    backup: Path | None


class GlobalApplyError(model.UserError):
    def __init__(self, confirmed, total, uncertain, cause):
        self.confirmed = tuple(confirmed)
        self.total = total
        self.uncertain = uncertain
        self.cause = cause
        super().__init__(f'Общие настройки: проверено {len(self.confirmed)}/{total}. '
                         'Операция остановлена, возможна частичная запись. '
                         'Считайте устройство заново; не повторяйте запись вслепую. '
                         + model.describe_error(cause))


def apply(snapshot, changes, backup_dir=None, receiver_factory=None):
    """One explicit batch of byte-sized A0 options; verify exact RAM after each.

    Sequential, not atomic. Stop at first mismatch; never resend or roll back.
    No A7: each option schedules its own deferred GlobalConfig save.
    """
    if not editable(snapshot) or not isinstance(changes, dict) or set(changes) - set(OPTIONS):
        raise protocol.DeviceError('global_format')
    before = bytes(snapshot.global_raw)
    planned = []
    for name, option in OPTIONS.items():
        if name not in changes:
            continue
        value = changes[name]
        if not option.known(before[option.offset]) or not option.accepts(value):
            raise protocol.DeviceError('global_format')
        if before[option.offset] != int(value):
            planned.append((name, option, int(value)))
    if not planned:
        return GlobalWrite(snapshot, (), None)
    factory = receiver_factory or compat.lighting.Receiver
    state = snapshot.state_token
    slot = snapshot.config.profile
    confirmed = []
    uncertain = False
    with factory(snapshot.config.device) as receiver:
        current = read_from_receiver(receiver, snapshot)
        if current != before:
            raise protocol.DeviceError('rgb_stale')
        _check_scope(receiver, snapshot, state, bool(before[49]), owner_free=True)
        backup = _backup(snapshot, before, backup_dir)
        try:
            for name, option, value in planned:
                _check_scope(receiver, snapshot, state, bool(current[49]), owner_free=True)
                actual, fingerprint = _settings(receiver, slot, state)
                if actual != current:
                    raise protocol.DeviceError('rgb_stale')
                # Volatile claim and A1/A3 rechecked immediately before mutation.
                if (receiver.gpa6_ram_info(1) != fingerprint or
                        _check_scope(receiver, snapshot, state, bool(current[49]), owner_free=True).owner or
                        receiver.gpa6_state() != state):
                    raise protocol.DeviceError('rgb_stale')
                expected = bytearray(current)
                expected[option.offset] = value
                expected = bytes(expected)
                expected_state = state[:-1] + (access_service._global_crc(expected),)
                uncertain = True
                ack = receiver.request_gpa6_payload(0xa0, bytes((option.key, value)), 2, v21=False)
                if ack != bytes((0, option.key)):
                    raise protocol.DeviceError('global_verify')
                # All other global bytes and all mapping CRCs must match, even
                # for stick precision/auto-calibration. Any unexpected A1 stops.
                actual, _ = _settings(receiver, slot, expected_state)
                if actual != expected:
                    raise protocol.DeviceError('global_verify')
                _check_scope(receiver, snapshot, expected_state, bool(expected[49]), owner_free=True)
                current, state = expected, expected_state
                confirmed.append(name)
                uncertain = False
            probe_custom = any(not p.disabled for k, p in snapshot.probes.items() if k in model.CUSTOM_KINDS)
            fresh = service.collect_snapshot(receiver, probe_custom=probe_custom)
            if (model.snapshot_key(fresh) != model.snapshot_key(snapshot) or fresh.state_token != state
                    or fresh.global_raw != current or fresh.info['access'].owner):
                raise protocol.DeviceError('global_verify')
        except Exception as error:
            if confirmed or uncertain:
                raise GlobalApplyError(confirmed, len(planned), uncertain, error) from error
            raise
    return GlobalWrite(fresh, tuple(confirmed), backup)
