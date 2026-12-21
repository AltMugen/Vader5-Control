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
