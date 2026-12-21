"""Fail-closed controller and receiver update engine.

Controller order is always SI -> RF -> Main. Every phase calls the official
FirmwareConsole.exe only; no homemade flash writer exists here. After each
phase the device must reconnect and report the expected target versions.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import constants, planner


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class PhaseStage:
    phase: dict
    state: str
    progress: int | None = None
    detail: str = ''


class UpdaterEngine:
    def __init__(self, kit, platform, *, console_delay=5.0, transition_timeout=45,
                 reconnect_timeout=45, progress=None):
        self.kit = kit
        self.platform = platform
        self.console_delay = console_delay
        self.transition_timeout = transition_timeout
        self.reconnect_timeout = reconnect_timeout
        self.progress = progress or (lambda event: None)

    def emit(self, event):
        self.progress(event)

    def read_info(self):
        with self.platform.open_controller() as ctrl:
            return ctrl.info

    def plan_controller(self):
        info = self.read_info()
        return info, planner.plan_controller(info)

    def plan_receiver(self):
        info = self.read_info()
        return info, planner.plan_receiver(info)

    def _check_controller_precondition(self, info, phase):
        name = phase['name']
        if not info.is_vader5 or not info.cable:
            raise UpdateError('controller is not connected as wired DeviceType 130')
        if name == 'si':
            if info.main != constants.MAIN_LEGACY:
                raise UpdateError('SI phase requires legacy Main 7.1.5.4')
            if info.si not in constants.SI_LEGACY:
                raise UpdateError(f'SI phase is not applicable to SI {info.si_text}')
        elif name == 'rf':
            if info.main != constants.MAIN_LEGACY or info.si != constants.SI_TARGET:
                raise UpdateError('RF phase requires legacy Main 7.1.5.4 and SI 3.6.0.5')
            if info.rf == constants.RF_TARGET:
                raise UpdateError('RF is already at target')
        elif name == 'main':
            if info.main != constants.MAIN_LEGACY:
                raise UpdateError('Main phase requires legacy Main 7.1.5.4')
            if info.si != constants.SI_TARGET:
                raise UpdateError('refusing Main update before SI 3.6.0.5 is confirmed')
            if info.rf != constants.RF_TARGET:
                raise UpdateError('refusing Main update before RF 1.0.4.8 is confirmed')
        else:
            raise UpdateError(f'unknown phase {name}')

    def _check_receiver_precondition(self, info, phase):
        if not info.is_vader5 or not info.receiver:
            raise UpdateError('receiver phase requires dongle mode DeviceType 130')
        if info.dongle == constants.DONGLE_TARGET:
            raise UpdateError('receiver is already at target')

    @staticmethod
    def _target_predicate(phase_name):
        if phase_name == 'si':
            return lambda info: (info.main == constants.MAIN_LEGACY and
                                 info.si == constants.SI_TARGET)
        if phase_name == 'rf':
            return lambda info: (info.main == constants.MAIN_LEGACY and
                                 info.si == constants.SI_TARGET and
                                 info.rf == constants.RF_TARGET)
        if phase_name == 'main':
            return lambda info: (info.main == constants.MAIN_TARGET and
                                 info.si == constants.SI_TARGET and
                                 info.rf == constants.RF_TARGET and
                                 info.features == constants.FEATURE_GPA6_VADER)
        return lambda info: (info.dongle == constants.DONGLE_TARGET and info.receiver)

    def run_controller(self, *, dry_run=False):
        info = self.read_info()
        phases = planner.plan_controller(info)
        if dry_run or not phases:
            return info, phases
        completed = []
        for phase in phases:
            self._check_controller_precondition(info, phase)
            asset = self.kit.asset_path(phase)
            self.emit(PhaseStage(phase, 'switching_usb'))
            # Re-read identity on a fresh handle right before switching.
            with self.platform.open_controller() as live:
                self._check_controller_precondition(live.info, phase)
                live.send_switch(phase['chip_module'])
            if self.console_delay:
                self.platform.sleep(self.console_delay)
            bridge = None
            bridge_context = None
            try:
                if phase['transition'] == 'br23':
                    self.emit(PhaseStage(phase, 'awaiting_bootloader'))
                    transition = self.platform.wait_br23_transition(
                        timeout=self.transition_timeout)
                    port = transition.get('port')
                    repair_actions = self.platform.ensure_br23_storage(port)
                    if repair_actions:
                        self.emit(PhaseStage(phase, 'storage_repaired',
                                             detail=str(repair_actions)))
                    if getattr(self.platform, 'needs_bridge', False):
                        bridge_context = self.platform.start_bridge(
                            write=True, port=port)
                        bridge = bridge_context.__enter__()
                self.emit(PhaseStage(phase, 'upgrading', 0))
                self.platform.run_console(phase, asset, bridge=bridge)
            finally:
                if bridge_context is not None:
                    bridge_context.__exit__(None, None, None)
            self.emit(PhaseStage(phase, 'awaiting_reconnect'))
            new_info = self.platform.wait_controller_info(
                timeout=self.reconnect_timeout,
                predicate=self._target_predicate(phase['name']))
            try:
                planner.verify_after_controller_phase(
                    completed, phase['name'], new_info)
            except planner.PlanError as exc:
                raise UpdateError(str(exc)) from exc
            if phase['name'] == 'main':
                # Qualification also requires the exact 7.2.2.8 formats and
                # feature byte read back on a fresh GPA6 connection.
                if (new_info.features != constants.FEATURE_GPA6_VADER or
                        not new_info.gpa6):
                    raise UpdateError('Main 7.2.2.8 GPA6 identity/feature check failed')
            info = new_info
            completed.append(phase['name'])
            self.emit(PhaseStage(phase, 'phase_succeeded'))
        return info, phases

    def run_receiver(self, *, dry_run=False):
        info = self.read_info()
        phases = planner.plan_receiver(info)
        if dry_run or not phases:
            return info, phases
        for phase in phases:
            self._check_receiver_precondition(info, phase)
            asset = self.kit.asset_path(phase)
            self.emit(PhaseStage(phase, 'switching_usb'))
            with self.platform.open_controller() as live:
                self._check_receiver_precondition(live.info, phase)
                live.send_switch(phase['chip_module'])
            if self.console_delay:
                self.platform.sleep(self.console_delay)
            self.emit(PhaseStage(phase, 'upgrading', 0))
            self.platform.run_console(phase, asset, bridge=None)
            self.emit(PhaseStage(phase, 'awaiting_reconnect'))
            new_info = self.platform.wait_controller_info(
                timeout=self.reconnect_timeout,
                predicate=self._target_predicate('receiver'))
            try:
                planner.verify_after_receiver(new_info)
            except planner.PlanError as exc:
                raise UpdateError(str(exc)) from exc
            info = new_info
            self.emit(PhaseStage(phase, 'phase_succeeded'))
        return info, phases
