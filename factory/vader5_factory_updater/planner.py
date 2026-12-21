"""Fail-closed transition planning for Vader 5 Pro DeviceType 130.

The only proven forward controller path is SI -> RF -> Main. New Main 7.2.2.8
with old SI 3.5.1.7/3.5.1.8 is explicitly refused. The receiver is planned
separately.
"""
from __future__ import annotations

from . import constants


class PlanError(RuntimeError):
    pass


def _phase(name):
    for phase in constants.PHASES:
        if phase['name'] == name:
            return dict(phase)
    raise KeyError(name)


def plan_controller(info):
    """Return ordered controller phases for a verified device identity."""
    if not info.is_vader5:
        raise PlanError(f'expected Vader 5 Pro DeviceType 130, got {info.model}')
    if info.main not in (constants.MAIN_LEGACY, constants.MAIN_TARGET):
        raise PlanError(f'unsupported Main {info.main_text}; expected 7.1.5.4 or 7.2.2.8')
    if not info.cable:
        raise PlanError('controller update requires the wired USB cable connection; '
                        'update the receiver separately in dongle mode')

    phases = []
    if info.main == constants.MAIN_TARGET:
        if info.si != constants.SI_TARGET:
            raise PlanError(
                f'Main 7.2.2.8 with SI {info.si_text} is refused: update SI first on '
                'legacy Main 7.1.5.4')
        if info.rf != constants.RF_TARGET:
            raise PlanError(
                f'Main 7.2.2.8 with RF {info.rf_text} is not a supported input state')
        return phases

    # Main is legacy 7.1.5.4.
    if info.si not in constants.SI_LEGACY and info.si != constants.SI_TARGET:
        raise PlanError(
            f'unsupported SI {info.si_text}; expected 3.5.1.7, 3.5.1.8 or 3.6.0.5')
    if not constants.version_valid(info.rf):
        raise PlanError(f'invalid RF version {info.rf_text}')
    if info.rf > constants.RF_TARGET:
        raise PlanError(f'RF {info.rf_text} is newer than the verified target 1.0.4.8')

    if info.si != constants.SI_TARGET:
        phases.append(_phase('si'))
    if info.rf != constants.RF_TARGET:
        phases.append(_phase('rf'))
    phases.append(_phase('main'))
    return phases


def plan_receiver(info):
    """Return the separate receiver phase, or [] when already at 0.4.8.5."""
    if not info.is_vader5:
        raise PlanError(f'expected Vader 5 Pro DeviceType 130, got {info.model}')
    if not info.receiver:
        raise PlanError('receiver update requires the USB receiver in dongle mode, '
                        'not the wired controller')
    if info.main not in (constants.MAIN_LEGACY, constants.MAIN_TARGET):
        raise PlanError(f'unsupported Main {info.main_text}')
    if not info.dongle:
        raise PlanError('receiver version is unavailable in command-1 reply')
    if not constants.version_valid(info.dongle):
        raise PlanError(f'invalid receiver version {info.dongle_text}')
    if info.dongle > constants.DONGLE_TARGET:
        raise PlanError(
            f'receiver {info.dongle_text} is newer than the verified target 0.4.8.5')
    if info.dongle == constants.DONGLE_TARGET:
        return []
    return [dict(constants.RECEIVER_PHASE)]


def verify_after_controller_phase(state, phase_name, info):
    """Check target versions after a controller phase and before the next."""
    expected = {
        'si': (constants.MAIN_LEGACY, constants.SI_TARGET, None),
        'rf': (constants.MAIN_LEGACY, constants.SI_TARGET, constants.RF_TARGET),
        'main': (constants.MAIN_TARGET, constants.SI_TARGET, constants.RF_TARGET),
    }[phase_name]
    main, si, rf = expected
    if not info.is_vader5 or not info.cable:
        raise PlanError('controller did not return as wired DeviceType 130')
    if info.main != main:
        raise PlanError(f'after {phase_name}: Main {info.main_text}, expected '
                        f'{constants.version_string(main)}')
    if info.si != si:
        raise PlanError(f'after {phase_name}: SI {info.si_text}, expected '
                        f'{constants.version_string(si)}')
    if rf is not None and info.rf != rf:
        raise PlanError(f'after {phase_name}: RF {info.rf_text}, expected '
                        f'{constants.version_string(rf)}')
    if phase_name == 'main' and info.features != constants.FEATURE_GPA6_VADER:
        raise PlanError(f'after main: feature mask {info.features:#x}, expected 0x27')


def verify_after_receiver(info):
    if not info.is_vader5 or not info.receiver:
        raise PlanError('receiver did not return in dongle mode as DeviceType 130')
    if info.dongle != constants.DONGLE_TARGET:
        raise PlanError(f'receiver after update is {info.dongle_text}, expected 0.4.8.5')
