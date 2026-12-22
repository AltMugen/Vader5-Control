"""Thin wrappers around the existing GTK-free analog/hardware modules.

The Qt bridge only calls these functions from explicit user actions.  Tests can
monkeypatch the module-level references or use synthetic transports; importing
this module performs no device/HID/SDL access.
"""
from . import compat

backend = compat.backend
device = compat.device
protocol = compat.protocol
input_settings = compat.input_settings
hardware_settings = compat.hardware_settings
motors = compat.motors


def build_stick_curve(center, end, power=1):
    return input_settings.build_stick_curve(center, end, power)


def build_trigger_curve(center, end):
    return input_settings.build_trigger_curve(center, end)


def read_input():
    return input_settings.read()


def backup_input(profile, directory):
    return input_settings.backup(profile, directory)


def apply_input(before, after, directory, allowed):
    return input_settings.apply(before, after, directory, allowed)


def read_hardware():
    return hardware_settings.read()


def apply_hardware(before, flags, sleep, directory):
    return hardware_settings.apply(before, flags, sleep, directory)


def read_motors():
    return motors.read()


def backup_motors(settings, directory):
    return motors.backup(settings, directory)


def apply_motors(before, after, directory):
    return motors.apply(before, after, directory)


def rumble(left, right, duration=.3):
    return backend.rumble(left, right, duration=duration)


def test_motors(left, right, trigger_left=0, trigger_right=0, duration=.3):
    return device.test_motors(left, right, trigger_left, trigger_right,
                              duration=duration)


def gpa6_input_available(snapshot):
    if snapshot is None or snapshot.dialect != 'gpa6' or snapshot.state_token is None:
        return False
    info = snapshot.info
    probe = snapshot.probes.get(5)
    return bool(snapshot.config and info.get('firmware_value') == 0x7228
                and info.get('device_type') == 130 and info.get('features') == 0x27
                and probe and not probe.disabled and not probe.error and probe.status == 0
                and probe.slot == snapshot.config.profile == snapshot.state_token[0]
                and isinstance(probe.total, int) and 32 <= probe.total <= 4096
                and isinstance(probe.crc, int))


def read_gpa6_input(snapshot, receiver_factory=None):
    """Only qualified, snapshot-scoped A3 mapping reads; no backup/write path."""
    from dataclasses import replace
    from . import model
    from .gpa6_input import parse_xmul
    if not gpa6_input_available(snapshot):
        raise protocol.DeviceError('input_format')
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        def check_scope():
            receiver.gpa6_identity()
            info = receiver.information()
            if (receiver.device != snapshot.config.device
                    or model.snapshot_key(replace(snapshot, info=info, dialect=info['dialect']))
                    != model.snapshot_key(snapshot)):
                raise protocol.DeviceError('rgb_profile')
            if receiver.gpa6_state() != snapshot.state_token:
                raise protocol.DeviceError('rgb_stale')
        check_scope()
        slot, fingerprint, raw = receiver.read_ram_gpa6(5, expected_slot=snapshot.config.profile)
        probe = snapshot.probes[5]
        if slot != probe.slot or fingerprint != (probe.slot, probe.total, probe.crc):
            raise protocol.DeviceError('rgb_stale')
        check_scope()
        if (receiver.gpa6_ram_info(5) != fingerprint
                or receiver.gpa6_state() != snapshot.state_token):
            raise protocol.DeviceError('rgb_stale')
        return parse_xmul(raw)
