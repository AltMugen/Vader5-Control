"""PySide6 QObject bridge for the Qt Quick/QML UI.

No device access happens in the constructor or on page navigation.  Explicit
read/apply buttons run daemon workers and report through queued Qt signals.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot

from . import mapping_ui, global_options, access_service, compat, input_service, model, service, gpa6_vibration
from .i18n import translate as _translate
from .gpa6_input import edit_axes
from . import gpa6_stick_basic, gpa6_debounce, gpa6_rebound, gpa6_sticks, steam_sdl_fix, steam_sdl_windows, steam_sdl_channel

lighting = compat.lighting
codec = compat.dynamic_lighting
input_settings = compat.input_settings
hardware_settings = compat.hardware_settings
motors = compat.motors
backend = compat.backend


class Bridge(QObject):
    draftChanged = Signal()
    snapshotChanged = Signal()
    globalChanged = Signal()
    mappingChanged = Signal()
    mappingSourceSelected = Signal(int)
    presetChanged = Signal()
    tilesChanged = Signal()
    previewChanged = Signal()
    statusChanged = Signal()
    advancedChanged = Signal()
    inputChanged = Signal()
    debounceChanged = Signal()
    reboundChanged = Signal()
    stickSettingsChanged = Signal()
    hardwareChanged = Signal()
    motorChanged = Signal()
    testerChanged = Signal()  # full invalidation for lifecycle/language changes
    testerButtonsChanged = Signal()
    testerAxesChanged = Signal()
    testerMotionChanged = Signal()
    testerMetaChanged = Signal()
    experimentalChanged = Signal()
    languageChanged = Signal()
    reducedMotionChanged = Signal()
    steamFixChanged = Signal()
    _steamFixResult = Signal(object)

    _readResult = Signal(object)
    _applyResult = Signal(object)
    _jobResult = Signal(object)
    _accessRefreshResult = Signal(object)

    TESTER_PAGE = 4
    LIGHTING_PAGE = 1

    def __init__(self, parent=None, *, prefs_path=None, backup_dir=None, reader=None, steam_fix=None):
        super().__init__(parent)
        self.state = model.AppState()
        self._global_draft_source = None
        self._global_draft = {}
        self._mapping_source = None
        self._mapping_original = None
        self._mapping_draft = None
        self._mapping_armed = False
        self._mapping_record_cancel = None
        self._mapping_listen_cancel = None
        self.snapshotChanged.connect(self.mappingChanged.emit)
        self.snapshotChanged.connect(self.globalChanged.emit)
        self.snapshotChanged.connect(self.debounceChanged.emit)
        self.snapshotChanged.connect(self.reboundChanged.emit)
        for signal in (self.inputChanged, self.debounceChanged, self.reboundChanged, self.statusChanged, self.mappingChanged, self.motorChanged):
            signal.connect(self.stickSettingsChanged.emit)
        self._backup_dir = Path(backup_dir) if backup_dir is not None else None
        self._prefs_path = (Path(prefs_path) if prefs_path is not None
                            else self._default_prefs_path())
        self._linux_mode = ''
        self._steam_fix = steam_fix or steam_sdl_channel.ChannelSteamFix(
            'windows-x64' if sys.platform == 'win32' else 'linux-x86_64',
            steam_sdl_channel.Catalog(self._prefs_path.parent / 'steam-sdl-channel'))
        self._steam_fix_busy = False
        self._steam_fix_blocks = False
        self._steam_fix_state = {'state':'check','revision':'','running':False,'install':False,'restore':False,'message':''}
        self._steamFixResult.connect(self._steam_fix_done)
        self._library_dir = self._prefs_path.parent / 'lighting'
        self.state.saved_presets, self._invalid_presets = model.advanced_store.read_library(self._library_dir)
        self._prefs = {}
        try:
            loaded = json.loads(self._prefs_path.read_text(encoding='utf-8'))
            if isinstance(loaded, dict):
                self._prefs = loaded
        except (OSError, ValueError):
            self._prefs = {}
        self._experimental = self._prefs.get('experimental') is True
        self._language = 'en' if self._prefs.get('lang') == 'en' else 'ru'
        self._reduced_motion = self._prefs.get('reduced_motion') is True
        self._page = 0
        self._pending_job = None

        # SDL tester: only an explicit start opens the reader.  Polling is
        # driven by a Python QTimer, never by QML timers or page construction.
        self.reader = reader if reader is not None else input_service.backend.InputReader()
        self._access_refreshing = False
        self._tester_active = False
        self._tester_connecting = False
        self._tester_buttons = []
        self._tester_axes = [0.0] * 6
        self._tester_gyro = []
        self._tester_accel = []
        self._tester_battery = None
        self._tester_firmware = ''
        self._tester_last = '—'
        self._tester_axis_summary = 'LS —   RS —   LT —   RT —'
        self._tester_error = ''
        self._tester_timer = QTimer(self)
        self._tester_timer.setInterval(20)
        self._tester_timer.timeout.connect(self.pollTester)
        for signal in (self.testerButtonsChanged, self.testerAxesChanged,
                       self.testerMotionChanged, self.testerMetaChanged):
            self.testerChanged.connect(signal.emit)

        self._input_profiles = {}
        self._gpa6_input = None
        self._dbcf_draft = self._rbcf_draft = None
        self._stick_settings_failure = ""
        self._gpa6_axis_changes = {}
        self._gpa6_axis_write_section = ""
        self._input_originals = {}
        self._sticks_draft = None
        self._trigger_draft = None
        self._sticks_status = 'Считайте настройки геймпада для редактирования.'
        self._triggers_status = 'Считайте настройки геймпада для редактирования.'
        self._hardware_state = None
        self._hardware_flags = {}
        self._hardware_sleep = 0
        self._hardware_sleep_edit = False
        self._hardware_status = 'Считайте аппаратные настройки.'
        self._motor_config = None
        self._gpa6_motor = None
        self._gpa6_motor_changes = {}
        self._gpa6_hcfg_draft = None
        self._gpa6_hapt_draft = None
        self._gpa6_motor_write_enabled = False
        self._motor_gains = [0, 0, 0, 0]
        self._motor_enabled = [False, False]
        self._motor_triggers = [
            {'source': -1, 'fields': [0, 255, 1, 1], 'min': 0, 'max': 255,
             'filter': 1, 'press': 1} for _ in range(2)]
        self._motor_status = 'Считайте активный профиль, чтобы менять игровые эффекты.'
        self._rumble_levels = [30, 30, 0, 0]
        self._busy = False
        self._firmware_busy = False
        self._firmware_controller = None
        self._reading = False
        self._probe_custom = True
        self._status = 'Устройство ещё не читалось. Нажмите «Считать с устройства».'
        self._error = ''
        self._preview_playing = False
        self._preview_start = time.monotonic()
        self._battery_preview = None
        self._reaction_preview = 0
        self._advanced_visible = False
        self._preview_colors = model.preview_for(self.state, False, 0.35)
        self._draft_before_apply = None
        self._apply_kind = ''
        self._advanced_step = 0
        self._readResult.connect(self._on_read_finished)
        self._applyResult.connect(self._on_apply_finished)
        self._jobResult.connect(self._on_job_finished)
        self._accessRefreshResult.connect(self._on_access_refresh_finished)
        self._preview_timer = QTimer(self)
        self._preview_timer.setInterval(50)
        self._preview_timer.timeout.connect(self._on_preview_tick)

    # -- properties -------------------------------------------------------
    @Property(bool, notify=statusChanged)
    def busy(self):
        return self._busy or self._firmware_busy or self._access_refreshing or self._steam_fix_blocks

    @Property(bool, notify=statusChanged)
    def deviceOperationBusy(self):
        return self._busy or self._access_refreshing

    @Property(bool, notify=snapshotChanged)
    def snapshotFresh(self):
        return self.state.snapshot_fresh

    @Property(str, notify=snapshotChanged)
    def copySourceProfile(self):
        return self.state.previous_draft_label()

    @Property(bool, notify=snapshotChanged)
    def betaReadAvailable(self):
        snapshot = self.state.snapshot
        value = (snapshot.info or {}).get('firmware_value', 0) if snapshot else 0
        return bool(self.state.snapshot_fresh and snapshot and snapshot.dialect == 'legacy'
                    and 0x7141 <= value < 0x7200)

    @Property(str, notify=snapshotChanged)
    def betaReason(self):
        if not self.state.snapshot_fresh:
            return self._loc('Сначала считайте актуальное состояние устройства.')
        if not self.betaReadAvailable:
            if self.state.snapshot and self.state.snapshot.dialect == 'gpa6':
                return self._loc('GPA6: этот редактор пока использует формат 7.1. Запись отключена.')
            return self._loc('Формат этой прошивки пока не поддерживается редактором.')
        return ''

    @Property(bool, notify=snapshotChanged)
    def gpa6Input(self):
        return bool(self.state.snapshot and self.state.snapshot.dialect == 'gpa6')

    @Property(bool, notify=snapshotChanged)
    def inputReadAvailable(self):
        return self.betaReadAvailable or bool(self.state.snapshot_fresh and
            input_service.gpa6_input_available(self.state.snapshot))

    @Property('QVariantMap', notify=inputChanged)
    def gpa6InputData(self):
        if not self.inputReadAvailable or not self.gpa6Input or not self._gpa6_input:
            return {}
        snapshot, result = self._gpa6_input
        if snapshot != self.state.snapshot:
            return {}
        if self._gpa6_axis_changes:
            result = edit_axes(result, self._gpa6_axis_changes)
        views = [dict(curve.view(), tag=i + 1) for i, curve in enumerate(result.curves)]
        for i in range(2):
            views[i]['basic'] = gpa6_stick_basic.view(result.curves[i])
        return {'profile': snapshot.config.profile + 1,
                'sticks': views[:2], 'triggers': views[2:]}

    @Property('QVariantMap', notify=debounceChanged)
    def gpa6Debounce(self):
        snapshot = self.state.snapshot
        before = snapshot.dbcf if self.inputReadAvailable and self.gpa6Input else None
        if not isinstance(before, gpa6_debounce.DebounceConfig):
            return {'available': False}
        draft = self._dbcf_draft
        changed = draft is not None and draft[0] == snapshot
        checked = draft[1] if changed else before.enabled
        return {'available': True, 'checked': checked, 'changed': changed,
                'status': before.status, 'writable': before.status != gpa6_debounce.PENDING
                and self._gpa6_access_ok()}

    @Slot(bool)
    def setGpa6Debounce(self, checked):
        if self.busy or not self.gpa6Debounce.get('writable'):
            return
        snapshot = self.state.snapshot
        self._dbcf_draft = None if snapshot.dbcf.enabled == checked else (snapshot, checked)
        self.debounceChanged.emit()

    @Slot()
    def resetGpa6DebounceDraft(self):
        if not self.busy:
            self._dbcf_draft = None
            self.debounceChanged.emit()

    @Slot()
    def applyGpa6Debounce(self):
        state = self.gpa6Debounce
        if self.busy or not state.get('writable') or not state.get('changed'):
            return
        snapshot, checked = self._dbcf_draft

        def done(fresh):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                raise input_service.protocol.DeviceError('rgb_stale')
            self.state.apply_snapshot(fresh)
            # The write only changes DBCF, which is not part of XMUL or global CRCs.
            if self._gpa6_input and self._gpa6_input[0] == snapshot:
                self._gpa6_input = (fresh, self._gpa6_input[1])
            if self._gpa6_motor and self._gpa6_motor[0] == snapshot:
                self._gpa6_motor = (fresh, self._gpa6_motor[1])
            if self._mapping_source == snapshot:
                self._mapping_source = fresh
            if self._global_draft_source == snapshot:
                self._global_draft_source = fresh
            if self._rbcf_draft and self._rbcf_draft[0] == snapshot:
                self._rbcf_draft = (fresh, self._rbcf_draft[1])
            self._dbcf_draft = None
            self._status = self._loc('Текущее значение фильтра проверено; запись Flash не подтверждена.' if fresh.dbcf.route == 'native-live' else 'Фильтр стиков сохранён и проверен прошивкой.')
            self.snapshotChanged.emit(); self.inputChanged.emit(); self.motorChanged.emit()
            self.draftChanged.emit(); self.tilesChanged.emit(); self._refresh_preview()

        self._run_job('write_gpa6_dbcf', lambda: gpa6_debounce.apply(snapshot, checked, self._backup_dir),
                      done, self._loc('Сохранение фильтра стиков с резервной копией…'))

    @Property('QVariantMap', notify=reboundChanged)
    def gpa6Rebound(self):
        snapshot = self.state.snapshot
        before = snapshot.rbcf if self.inputReadAvailable and self.gpa6Input else None
        if not isinstance(before, gpa6_rebound.ReboundConfig):
            return {'available': False}
        draft = self._rbcf_draft
        changed = draft is not None and draft[0] == snapshot
        checked = draft[1] if changed else before.enabled
        return {'available': True, 'checked': checked, 'changed': changed,
                'status': before.status, 'writable': before.status != gpa6_rebound.PENDING
                and self._gpa6_access_ok()}

    @Slot(bool)
    def setGpa6Rebound(self, checked):
        if self.busy or not self.gpa6Rebound.get('writable'):
            return
        snapshot = self.state.snapshot
        self._rbcf_draft = None if snapshot.rbcf.enabled == checked else (snapshot, checked)
        self.reboundChanged.emit()

    @Slot()
    def resetGpa6ReboundDraft(self):
        if not self.busy:
            self._rbcf_draft = None
            self.reboundChanged.emit()

    @Slot()
    def applyGpa6Rebound(self):
        state = self.gpa6Rebound
        if self.busy or not state.get('writable') or not state.get('changed'):
            return
        snapshot, checked = self._rbcf_draft

        def done(fresh):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            self.state.apply_snapshot(fresh)
            # The write only changes RBCF, which is not part of XMUL or global CRCs.
            if self._gpa6_input and self._gpa6_input[0] == snapshot:
                self._gpa6_input = (fresh, self._gpa6_input[1])
            if self._gpa6_motor and self._gpa6_motor[0] == snapshot:
                self._gpa6_motor = (fresh, self._gpa6_motor[1])
            if self._mapping_source == snapshot:
                self._mapping_source = fresh
            if self._global_draft_source == snapshot:
                self._global_draft_source = fresh
            if self._dbcf_draft and self._dbcf_draft[0] == snapshot:
                self._dbcf_draft = (fresh, self._dbcf_draft[1])
            self._rbcf_draft = None
            self._status = self._loc('Текущее значение фильтра проверено; запись Flash не подтверждена.' if fresh.rbcf.route == 'native-live' else 'Подавление отскока сохранено и проверено прошивкой.')
            self.snapshotChanged.emit(); self.inputChanged.emit(); self.motorChanged.emit()
            self.draftChanged.emit(); self.tilesChanged.emit(); self._refresh_preview()

        self._run_job('write_gpa6_rbcf', lambda: gpa6_rebound.apply(snapshot, checked, self._backup_dir),
                      done, self._loc('Сохранение подавления отскока с резервной копией…'))

    @Property('QVariantMap', notify=stickSettingsChanged)
    def gpa6StickSettings(self):
        axis = self.gpa6AxisState
        jitter, rebound = self.gpa6Debounce, self.gpa6Rebound
        axes_changed = axis['section'] == 'sticks'
        jitter_changed = bool(jitter.get('changed'))
        rebound_changed = bool(rebound.get('changed'))
        changed = axes_changed or jitter_changed or rebound_changed
        # Other XMUL-based drafts cannot be safely rebased automatically
        # once axis writes replace the envelope. Ask to finish them first.
        other_pending = bool(axes_changed and (self.mappingState['pending'] or self.gpa6MotorPending
                             or self.gpa6SourcePending or self.gpa6HapticPending))
        writable = bool(changed and not self.busy and not other_pending
                        and (not axes_changed or axis['writable'])
                        and (not jitter_changed or jitter.get('writable'))
                        and (not rebound_changed or rebound.get('writable')))
        return {'changed': changed, 'writable': writable, 'axesChanged': axes_changed,
                'otherPending': other_pending, 'failureMessage': self._stick_settings_failure}

    @Slot()
    def resetGpa6StickSettings(self):
        if self.busy:
            return
        self._stick_settings_failure = ''
        self.resetGpa6Axes('sticks')
        self.resetGpa6DebounceDraft()
        self.resetGpa6ReboundDraft()

    @Slot()
    def applyGpa6StickSettings(self):
        state = self.gpa6StickSettings
        if not state['writable']:
            return
        self._stick_settings_failure = ''
        snapshot = self.state.snapshot
        mapping = self._gpa6_input[1] if self._gpa6_input and self._gpa6_input[0] == snapshot else None
        changes = {tag: dict(edit) for tag, edit in self._gpa6_axis_changes.items()} if state['axesChanged'] else {}
        jitter = self._dbcf_draft[1] if self.gpa6Debounce.get('changed') else None
        rebound = self._rbcf_draft[1] if self.gpa6Rebound.get('changed') else None

        def done(result):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            fresh = result.snapshot
            if fresh is None:
                self.invalidate_snapshot()
            else:
                self.state.apply_snapshot(fresh)
                if self._gpa6_input and self._gpa6_input[0] == snapshot:
                    self._gpa6_input = (fresh, result.mapping if 'axes' in result.completed else self._gpa6_input[1])
                if 'axes' in result.completed:
                    self._gpa6_axis_changes = {}
                    self._gpa6_axis_write_section = ''
                    # Other XMUL drafts were based on the old whole blob.
                    self._gpa6_motor = None
                    self._gpa6_motor_changes = {}
                    self._gpa6_hcfg_draft = self._gpa6_hapt_draft = None
                    self._gpa6_motor_write_enabled = False
                    self._clear_mapping()
                else:
                    if self._gpa6_motor and self._gpa6_motor[0] == snapshot:
                        self._gpa6_motor = (fresh, self._gpa6_motor[1])
                    if self._mapping_source == snapshot:
                        self._mapping_source = fresh
                    if self._gpa6_hapt_draft and self._gpa6_hapt_draft[0] == snapshot:
                        self._gpa6_hapt_draft = (fresh, *self._gpa6_hapt_draft[1:])
                if self._global_draft_source == snapshot:
                    self._global_draft_source = fresh
                for name, attr in (('jitter', '_dbcf_draft'), ('rebound', '_rbcf_draft')):
                    draft = getattr(self, attr)
                    if name in result.completed:
                        setattr(self, attr, None)
                    elif draft and draft[0] == snapshot:
                        setattr(self, attr, (fresh, draft[1]))

            names = {'axes': 'Кривые стиков', 'jitter': 'Фильтр дребезга',
                     'rebound': 'Фильтр отскока', 'preflight': 'Предварительная проверка', 'scope': 'Проверка профиля'}
            completed = ', '.join(self._loc(names[x]) for x in result.completed)
            parts = []
            if completed:
                parts.append(self._loc('Проверено:') + ' ' + completed + '.')
            if 'axes' in result.completed:
                parts.append(self._loc('Запрошено сохранение кривых; Flash не проверена.'))
            if any(name in result.completed and getattr(snapshot, attr).route == 'native-live'
                   for name, attr in (('jitter', 'dbcf'), ('rebound', 'rbcf'))):
                parts.append(self._loc('Текущее значение фильтра проверено; запись Flash не подтверждена.'))
            if result.failed:
                parts.append(self._loc('Не подтверждено:') + ' ' + self._loc(names[result.failed]) + '.')
                if result.remaining:
                    parts.append(self._loc('Не начато:') + ' ' + ', '.join(self._loc(names[x]) for x in result.remaining) + '.')
                parts.append(self._loc('Черновики сохранены. Повторите только после проверки.') if fresh is not None else
                             self._loc('Считайте устройство заново. Не повторяйте запись вслепую.'))
            self._status = ' '.join(parts)
            self._stick_settings_failure = self._status if result.failed else ''
            self._error = result.error
            self.snapshotChanged.emit(); self.inputChanged.emit(); self.motorChanged.emit()
            self.mappingChanged.emit(); self.draftChanged.emit(); self.tilesChanged.emit()
            self._refresh_preview()

        self._run_job('write_gpa6_sticks', lambda: gpa6_sticks.apply(snapshot, mapping, changes, jitter, rebound, self._backup_dir),
                      done, self._loc('Применение настроек стиков с резервными копиями…'))

    @Property(str, notify=inputChanged)
    def gpa6InputReason(self):
        if not self.inputReadAvailable:
            return self._loc('GPA6: считайте актуальный снимок поддерживаемой прошивки.')
        if not gpa6_vibration.editable(self.state.snapshot):
            return self._loc('GPA6: только чтение. Для записи нужна подтверждённая кастомная прошивка и чистая LSTA.')
        if not self._gpa6_access_ok():
            return self._loc('GPA6: для изменений разрешите сторонний доступ и освободите устройство.')
        return self._loc('GPA6: кривые XMUL v10. Запись только после явного подтверждения.')

    @staticmethod
    def _axis_section(tag):
        return 'sticks' if tag in (1, 2) else 'triggers' if tag in (3, 4) else ''

    @Property('QVariantMap', notify=inputChanged)
    def gpa6AxisState(self):
        section = next((self._axis_section(tag) for tag in self._gpa6_axis_changes), '')
        writable = bool(self.state.snapshot_fresh and self._gpa6_input and
                        self._gpa6_input[0] == self.state.snapshot and
                        gpa6_vibration.editable(self.state.snapshot) and self._gpa6_access_ok())
        return {'writable': writable, 'section': section, 'armed': self._gpa6_axis_write_section}

    def _axis_editable(self, section):
        state = self.gpa6AxisState
        return (not self.busy and state['writable'] and section in ('sticks', 'triggers')
                and state['section'] in ('', section))

    def _axis_mapping(self):
        before = self._gpa6_input[1]
        return edit_axes(before, self._gpa6_axis_changes) if self._gpa6_axis_changes else before

    def _edit_axis(self, tag, change):
        section = self._axis_section(tag)
        if not self._axis_editable(section):
            return
        before = self._gpa6_input[1]
        changes = {key: dict(item) for key, item in self._gpa6_axis_changes.items()}
        changes.setdefault(tag, {}).update(change)
        try:
            drafted = edit_axes(before, changes)
        except input_service.protocol.DeviceError:
            self._set_status('Недопустимые точки кривой.', 'input_format')
            self.inputChanged.emit()
            return
        if drafted.curves[tag-1] == before.curves[tag-1]:
            changes.pop(tag, None)
        self._gpa6_axis_changes = changes
        self.inputChanged.emit()

    @Slot(int, str, int)
    def setGpa6StickPercent(self, tag, field, value):
        if tag not in (1, 2) or not self._axis_editable('sticks'):
            return
        curve = self._axis_mapping().curves[tag-1]
        try:
            nodes = gpa6_stick_basic.edit_percent(curve.nodes, field, value)
        except ValueError:
            self._set_status('Значение выходит за границы существующих точек.', 'input_format')
            self.inputChanged.emit()
            return
        if nodes != curve.nodes:
            self._edit_axis(tag, {'nodes': nodes})

    @Slot(int, str)
    def selectGpa6StickPreset(self, tag, name):
        if tag not in (1, 2) or not self._axis_editable('sticks'):
            return
        curve = self._axis_mapping().curves[tag-1]
        try:
            nodes = gpa6_stick_basic.preset_nodes(curve.nodes, name)
        except ValueError:
            self._set_status('Уменьшите мёртвую зону для этого пресета.', 'input_format')
            self.inputChanged.emit()
            return
        if nodes != curve.nodes:
            self._edit_axis(tag, {'nodes': nodes})

    @Slot(int, int, str, int)
    def setGpa6AxisPoint(self, tag, index, axis, value):
        if not self._axis_editable(self._axis_section(tag)) or axis not in ('x', 'y') or not 0 <= value <= 255:
            return
        nodes = [list(n) for n in self._axis_mapping().curves[tag-1].nodes]
        if not 0 <= index < len(nodes):
            return
        nodes[index][0 if axis == 'x' else 1] = value
        self._edit_axis(tag, {'nodes': nodes})

    @Slot(int)
    def addGpa6AxisPoint(self, tag):
        if not self._axis_editable(self._axis_section(tag)):
            return
        nodes = list(self._axis_mapping().curves[tag-1].nodes)
        if not 2 <= len(nodes) < 4:
            return
        index = max(range(len(nodes)-1), key=lambda i: nodes[i+1][0] - nodes[i][0])
        a, b = nodes[index], nodes[index+1]
        nodes.insert(index+1, ((a[0]+b[0])//2, (a[1]+b[1])//2))
        self._edit_axis(tag, {'nodes': nodes})

    @Slot(int, int)
    def removeGpa6AxisPoint(self, tag, index):
        if not self._axis_editable(self._axis_section(tag)):
            return
        nodes = list(self._axis_mapping().curves[tag-1].nodes)
        if 0 < index < len(nodes)-1:
            del nodes[index]
            self._edit_axis(tag, {'nodes': nodes})

    @Slot(int, str, bool)
    def setGpa6AxisFlag(self, tag, flag, enabled):
        if tag in (1, 2) and flag in ('invertX', 'invertY', 'clamp'):
            self._edit_axis(tag, {flag: enabled})

    @Slot(str, bool)
    def armGpa6Axes(self, section, enabled):
        if self._axis_editable(section):
            self._gpa6_axis_write_section = section if enabled else ''
            self.inputChanged.emit()

    @Slot(str)
    def resetGpa6Axes(self, section):
        if not self.busy and self.gpa6AxisState['section'] == section:
            self._gpa6_axis_changes = {}
            self._gpa6_axis_write_section = ''
            self.inputChanged.emit()

    @Slot(str)
    def applyGpa6Axes(self, section):
        if not self._axis_editable(section) or self.gpa6AxisState['section'] != section:
            return
        self._gpa6_axis_write_section = ''
        self.inputChanged.emit()
        snapshot, before = self._gpa6_input
        changes = {tag: dict(edit) for tag, edit in self._gpa6_axis_changes.items()}

        def done(written):
            self.state.apply_snapshot(written.snapshot)
            self._gpa6_input = (written.snapshot, written.result)
            self._gpa6_axis_changes = {}
            self._gpa6_axis_write_section = ''
            self._gpa6_motor = None
            self._gpa6_motor_changes = {}
            self._gpa6_hcfg_draft = None
            self._gpa6_hapt_draft = None
            self._gpa6_motor_write_enabled = False
            self._status = 'Кривые записаны и проверены. A7 запрошен; Flash не проверена.'
            self.snapshotChanged.emit()
            self.inputChanged.emit()
            self.motorChanged.emit()
            self.draftChanged.emit()
            self.tilesChanged.emit()
            self._refresh_preview()

        self._run_job('write_gpa6_axes', lambda: gpa6_vibration.apply_axes(snapshot, before, changes, self._backup_dir),
                      done, 'Запись кривых с резервной копией и проверкой…')

    @staticmethod
    def _mapping_modules():
        # Core codec/transport is independently implemented in its branch.
        try:
            from . import gpa6_mapping, mapping_service
        except ImportError:
            return None, None
        return gpa6_mapping, mapping_service

    def _clear_mapping(self):
        if self._mapping_listen_cancel is not None:
            self._mapping_listen_cancel.set()
        if self._mapping_record_cancel is not None:
            self._mapping_record_cancel.set()
        self._mapping_source = self._mapping_original = self._mapping_draft = None
        self._mapping_armed = False
        self.mappingChanged.emit()

    @Property('QVariantMap', notify=mappingChanged)
    def mappingState(self):
        snapshot = self.state.snapshot
        _, service_module = self._mapping_modules()
        # Keep the editor discoverable before detection; hide it only after
        # a current, known non-GPA6 snapshot. No capability or write gate changes.
        detected = bool(snapshot and self.state.snapshot_fresh)
        visible = not detected or snapshot.dialect == 'gpa6'
        supported = bool(service_module and self.state.snapshot_fresh and service_module.mapping_available(snapshot))
        ready = bool(supported and self._mapping_source == snapshot and self._mapping_draft)
        writable = bool(ready and service_module.mapping_writable(snapshot))
        try:
            from . import macro_recording  # noqa: F401
            record_available = writable
        except ImportError:
            record_available = False
        return {'visible':visible,'detected':detected,'supported':supported,'ready':ready,'writable':writable,
                'pending': bool(ready and self._mapping_draft.raw != self._mapping_original.raw),
                'armed':bool(writable and self._mapping_armed),'length':len(self._mapping_draft.raw) if ready else 0,
                'recordAvailable':record_available,'recording':self._mapping_record_cancel is not None,
                'listenAvailable':record_available,'listening':self._mapping_listen_cancel is not None}

    @Property('QVariantMap', notify=mappingChanged)
    def mappingData(self):
        if not self.mappingState['ready']:
            return {}
        return mapping_ui.decorate(self._mapping_draft.view(), self._loc)

    @Property('QVariantMap', notify=mappingChanged)
    def mappingCatalog(self):
        return self._loc(mapping_ui.catalog())

    @Slot()
    def readMapping(self):
        if self.busy or not self.mappingState['supported']:
            return
        _, service_module = self._mapping_modules()
        snapshot = self.state.snapshot
        self._clear_mapping()
        def done(document):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                raise input_service.protocol.DeviceError('rgb_stale')
            self._mapping_source, self._mapping_original, self._mapping_draft = snapshot, document, document
            self.mappingChanged.emit()
            self._status = 'Маппинги и макросы считаны.'
        self._run_job('read_mapping', lambda:service_module.read_mapping(snapshot), done, 'Чтение маппингов активного профиля…')

    @Slot('QVariantMap')
    def editMapping(self, operation):
        if self.busy or not self.mappingState['writable']:
            return
        codec_module, _ = self._mapping_modules()
        try:
            operation = mapping_ui.normalize_qml(dict(operation))
            if operation.get('op')=='set_macro' and 'mode' in operation:
                current=self._mapping_draft.view()['layers'][operation['layer']]['macros'][operation['macro']]
                if (current['mode']==3)!=(operation['mode']==3):
                    raise model.UserError('Смена режима удержания требует подтверждения преобразования.')
            if operation.get('op') in ('add_activator','set_binding','add_binding','set_step','add_step'):
                layer = operation['layer']
                source_layer = self._mapping_draft.view()['layers'][layer]
                modes = {macro['id']:macro['mode'] for macro in source_layer['macros']}
                kind = 'step' if operation['op'] in ('set_step','add_step') else 'binding'
                if kind=='step' and source_layer['macros'][operation['macro']]['mode']==3 and (operation['event']!=0 or operation['action']['type'] in (42,43)):
                    raise model.UserError('Режим удержания допускает только нажатия без симуляции стиков.')
                if not mapping_ui.action_allowed(operation['action'],kind,operation.get('when',0),layer,modes):
                    raise model.UserError('Эта цель недоступна с выбранным событием.')
                # Current runtime handles only the first gesture of a kind in
                # one activator and shares one toggle latch across the source.
                if kind == 'binding':
                    acts=source_layer['activators']; event=operation['when']; op=operation['op']
                    if op=='add_activator' and any(a['source']==operation['source'] for a in acts):
                        raise model.UserError('Для кнопки уже есть активатор; добавьте событие к нему.')
                    if op in ('add_binding','set_binding'):
                        ai=operation['activator']; a=acts[ai]; bi=operation.get('binding',-1) if op=='set_binding' else -1
                        unchanged_event=bi>=0 and a['bindings'][bi]['when']==event
                        if not unchanged_event:
                            duplicate=(event in (1,2,3) and any(i!=bi and b['when']==event for i,b in enumerate(a['bindings'])))
                            duplicate=duplicate or (event==6 and any(b['when']==6 for j,other in enumerate(acts) if other['source']==a['source'] for i,b in enumerate(other['bindings']) if not(j==ai and i==bi)))
                            if duplicate: raise model.UserError('Повтор этого события на одной кнопке не поддерживается текущей прошивкой.')
            self._mapping_draft = codec_module.edit_mapping(self._mapping_draft, operation)
            self.mappingChanged.emit()
            self._set_status('Черновик изменён; запись на устройство не выполнялась.')
        except Exception as error:
            self._set_status(model.describe_error(error),model.describe_error(error))
            self.mappingChanged.emit()

    @Slot(int,int,int)
    def duplicateMappingMacro(self, source_layer, macro_index, target_layer):
        if self.busy or not self.mappingState['writable']:
            return
        try:
            layers = self._mapping_draft.view()['layers']
            if not(0<=source_layer<len(layers) and 0<=target_layer<len(layers) and 0<=macro_index<len(layers[source_layer]['macros'])):
                return
            self.editMapping(mapping_ui.copy_macro_operation(layers[source_layer]['macros'][macro_index],layers[target_layer],target_layer))
        except Exception as error:
            self._set_status(model.describe_error(error),model.describe_error(error))

    @Slot()
    def startMappingListen(self):
        if self.busy or not self.mappingState['listenAvailable']:
            return
        from . import macro_recording
        snapshot, document=self._mapping_source,self._mapping_draft
        event=threading.Event()
        self._mapping_listen_cancel=event
        self.mappingChanged.emit()
        def done(source):
            if not self.state.snapshot_fresh or self.state.snapshot!=snapshot or self._mapping_draft is not document:
                raise input_service.protocol.DeviceError('rgb_stale')
            if source is not None and type(source) is int and 0<=source<24:
                self.mappingSourceSelected.emit(source)
                self._status='Кнопка выбрана; маппинги не изменены.'
            else:
                self._status='Прослушивание завершено без выбора.'
        if not self._run_job('listen_mapping_source',lambda:macro_recording.listen(snapshot,cancel=event,duration=10.0),done,'Нажмите кнопку геймпада в течение 10 секунд…'):
            self._mapping_listen_cancel=None
            self.mappingChanged.emit()

    @Slot()
    def stopMappingListen(self):
        if self._mapping_listen_cancel is not None:
            self._mapping_listen_cancel.set()
            self._set_status('Остановка прослушивания…')

    def _macro_conversion(self, layer_index, macro_index, mode, interval):
        import hashlib
        if self.busy or not self.mappingState['writable']:
            raise model.UserError('Снимок устарел. Считайте устройство перед записью.')
        layers=self._mapping_draft.view()['layers']
        if not (0<=layer_index<len(layers) and 0<=macro_index<len(layers[layer_index]['macros']) and 0<=mode<=3):
            raise model.UserError('Некорректный макрос.')
        macro=layers[layer_index]['macros'][macro_index]
        if (macro['mode']==3)==(mode==3):
            raise model.UserError('Преобразование не требуется.')
        steps=mapping_ui.convert_hold_steps(macro['steps'],mode==3,interval)
        token=hashlib.sha256(self._mapping_draft.raw+f'{layer_index}:{macro_index}:{mode}:{interval}'.encode()).hexdigest()
        return macro,steps,token

    @Slot(int,int,int,int,result='QVariantMap')
    def previewMacroMode(self, layer_index, macro_index, mode, interval):
        try:
            macro,steps,token=self._macro_conversion(layer_index,macro_index,mode,interval)
            def rows(items):return [dict(step,label=mapping_ui.action_label(step['action'],self._loc)) for step in items]
            return {'valid':True,'token':token,'before':rows(macro['steps']),'after':rows(steps),'error':''}
        except Exception as error:
            return {'valid':False,'token':'','before':[],'after':[],'error':self._loc(str(error))}

    @Slot(int,int,int,int,str)
    def applyMacroModeConversion(self, layer_index, macro_index, mode, interval, token):
        try:
            macro,steps,expected=self._macro_conversion(layer_index,macro_index,mode,interval)
            if token!=expected:
                raise model.UserError('Черновик изменился. Откройте предпросмотр заново.')
            codec_module,_=self._mapping_modules()
            draft=self._mapping_draft
            for i in reversed(range(len(macro['steps']))):
                draft=codec_module.edit_mapping(draft,{'op':'remove_step','layer':layer_index,'macro':macro_index,'step':i})
            for i,step in enumerate(steps):
                draft=codec_module.edit_mapping(draft,{'op':'add_step','layer':layer_index,'macro':macro_index,'step':i,**step})
            draft=codec_module.edit_mapping(draft,{'op':'set_macro','layer':layer_index,'macro':macro_index,'mode':mode})
            self._mapping_draft=draft
            self._mapping_armed=False
            self.mappingChanged.emit()
            self._set_status('Режим и последовательность изменены в черновике.')
        except Exception as error:
            self._set_status(model.describe_error(error),model.describe_error(error))
            self.mappingChanged.emit()

    @Slot(int,int)
    def startMacroRecording(self, layer_index, macro_index):
        if self.busy or not self.mappingState['recordAvailable']:
            return
        from . import macro_recording
        codec_module, _ = self._mapping_modules()
        snapshot, document = self._mapping_source, self._mapping_draft
        layers = document.view()['layers']
        if not (0 <= layer_index < len(layers) and 0 <= macro_index < len(layers[layer_index]['macros'])):
            return
        macro=layers[layer_index]['macros'][macro_index]
        current = macro['steps']
        if len(current) >= 32:
            return
        event = threading.Event()
        self._mapping_record_cancel = event
        self._mapping_armed = False
        self.mappingChanged.emit()
        def done(steps):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot or self._mapping_draft is not document:
                raise input_service.protocol.DeviceError('rgb_stale')
            if not steps:
                self._status = 'Запись завершена: нет полных событий.'
                return
            if macro['mode']==3:
                # Official hold recordings retain unique press targets only.
                known={mapping_ui.action_identity(step['action']) for step in current if step['event']==0}
                steps=tuple(step for step in mapping_ui.convert_hold_steps(steps,True,50) if mapping_ui.action_identity(step['action']) not in known)
                steps=tuple(dict(step,time=i*50) for i,step in enumerate(steps))
            if len(current) + len(steps) > 32:
                raise model.UserError('Запись не добавлена: превышен лимит 32 шагов.')
            base = (current[-1]['time']+(50 if macro['mode']==3 else 0)) if current else 0
            draft = document
            for i, step in enumerate(steps):
                draft = codec_module.edit_mapping(draft, {'op':'add_step','layer':layer_index,'macro':macro_index,
                    'step':len(current)+i,'event':step['event'],'time':base+step['time'],'action':step['action']})
            self._mapping_draft = draft
            self.mappingChanged.emit()
            self._status = 'Запись добавлена в черновик; время приблизительное. Ничего не прошито.'
        if not self._run_job('record_mapping_macro',lambda:macro_recording.record(snapshot,cancel=event,duration=20.0),done,'Запись кнопок макроса…'):
            self._mapping_record_cancel = None
            self.mappingChanged.emit()

    @Slot()
    def stopMacroRecording(self):
        if self._mapping_record_cancel is not None:
            self._mapping_record_cancel.set()
            self._set_status('Остановка записи событий…')

    @Slot(bool)
    def armMapping(self, enabled):
        if not self.busy and self.mappingState['writable']:
            self._mapping_armed=bool(enabled)
            self.mappingChanged.emit()

    @Slot()
    def resetMappingDraft(self):
        if not self.busy and self.mappingState['ready']:
            self._mapping_draft=self._mapping_original
            self._mapping_armed=False
            self.mappingChanged.emit()

    @Slot()
    def applyMapping(self):
        state=self.mappingState
        if self.busy or not state['writable'] or not state['pending']:
            return
        snapshot,before,after=self._mapping_source,self._mapping_original,self._mapping_draft
        self._mapping_armed=False
        self.mappingChanged.emit()
        _, service_module=self._mapping_modules()
        def done(written):
            if self.state.snapshot != snapshot or not self.state.snapshot_fresh:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            self._on_read_finished({'ok':True,'snapshot':written.snapshot})
            self._mapping_source,self._mapping_original,self._mapping_draft=written.snapshot,written.document,written.document
            self.mappingChanged.emit()
            self._status='Маппинги записаны и проверены в RAM. Запрошено сохранение; Flash не проверена.'
            self.statusChanged.emit()
        self._run_job('apply_mapping',lambda:service_module.apply_mapping(snapshot,before,after,self._backup_dir,allow_unpatched=True), done,'Запись маппингов с резервной копией и проверкой…')

    def _clear_legacy_settings(self):
        self._clear_mapping()
        self._global_draft_source = None
        self._global_draft = {}
        self._input_profiles.clear()
        self._gpa6_input = None
        self._gpa6_axis_changes = {}
        self._gpa6_axis_write_section = ""
        self._sticks_draft = None
        self._trigger_draft = None
        self._hardware_state = None
        self._hardware_flags = {}
        self._hardware_sleep = 0
        self._hardware_sleep_edit = False
        self._motor_config = None
        self._gpa6_motor = None
        self._gpa6_motor_changes = {}
        self._gpa6_hcfg_draft = None
        self._gpa6_hapt_draft = None
        self._gpa6_motor_write_enabled = False
        self._motor_gains = [0, 0, 0, 0]
        self._motor_enabled = [False, False]
        self._motor_triggers = [{'source': -1, 'fields': [0, 255, 1, 1],
                                 'min': 0, 'max': 255, 'filter': 1, 'press': 1} for _ in range(2)]
        self._sticks_status = self._triggers_status = 'Считайте настройки геймпада для редактирования.'
        self._hardware_status = 'Считайте аппаратные настройки.'
        self._motor_status = 'Считайте активный профиль, чтобы менять игровые эффекты.'
        self.inputChanged.emit()
        self.hardwareChanged.emit()
        self.motorChanged.emit()

    def invalidate_snapshot(self):
        self._dbcf_draft = self._rbcf_draft = None
        self.state.invalidate_snapshot()
        self._clear_legacy_settings()
        self.snapshotChanged.emit()
        self.statusChanged.emit()

    def firmware_busy_changed(self, active):
        active = bool(active)
        if active == self._firmware_busy:
            return
        self._firmware_busy = active
        if active:
            self._stop_tester()
            self.invalidate_snapshot()
        else:
            self._status = 'Внешняя операция завершена. Считайте устройство для обновления снимка.'
        self.statusChanged.emit()

    @Slot(bool, result=bool)
    def requestClose(self, detached=False):
        if self._busy or self._steam_fix_blocks or (self._firmware_busy and not detached):
            self._set_status('Дождитесь завершения операции перед закрытием окна.')
            return False
        self.shutdown()
        return True

    @Slot()
    def copyPreviousProfileDraft(self):
        if self.busy:
            return
        self._guard(self.state.copy_previous_profile_draft,
                    'Черновик скопирован в активный профиль. Запись не выполнялась.')
        if not self._error:
            self._after_draft_change(tiles=True)


    @Property(bool, notify=statusChanged)
    def reading(self):
        return self._reading

    @Property(bool, notify=statusChanged)
    def probeCustom(self):
        return self._probe_custom

    @Property(str, notify=statusChanged)
    def status(self):
        return self._loc(self._status)

    @Property(str, notify=statusChanged)
    def error(self):
        return self._loc(self._error)

    @Property('QVariantMap', notify=draftChanged)
    def draft(self):
        return self._loc(model.draft_map(self.state))

    @Property(str, notify=draftChanged)
    def selectedKind(self):
        return self.state.selected_kind

    @Property(str, notify=draftChanged)
    def previewKind(self):
        return self.state.preview_kind

    @Property('QVariantMap', notify=draftChanged)
    def quick(self):
        return self._loc(self.state.quick_map())

    @Property('QVariantMap', notify=draftChanged)
    def ltcDraft(self):
        return self._loc(model.ltc_map(self.state))

    @Property('QVariantMap', notify=draftChanged)
    def ltrxDraft(self):
        return self._loc(model.ltrx_map(self.state))

    @Property('QVariantMap', notify=draftChanged)
    def animationDraft(self):
        return self._loc(model.animation_map(self.state))

    @Property(str, notify=draftChanged)
    def advancedFilePath(self):
        return self.state.advanced_file

    @Property(int, notify=advancedChanged)
    def advancedStep(self):
        return self._advanced_step

    @Property('QVariantMap', notify=snapshotChanged)
    def snapshot(self):
        return self._loc(model.snapshot_summary(self.state.snapshot, self.state))

    @Property('QVariantMap', notify=globalChanged)
    def globalOptions(self):
        snapshot = self.state.snapshot
        visible = bool(global_options.record_supported(snapshot) and snapshot.global_raw is not None)
        current = bool(visible and self.state.snapshot_fresh)
        writable = bool(current and global_options.editable(snapshot))
        access = snapshot.info.get('access') if snapshot else None
        values = global_options.view(snapshot.global_raw) if visible else {}
        draft = self._global_draft if current and self._global_draft_source == snapshot else {}
        for name, value in values.items():
            value['changed'] = name in draft
            value['value'] = draft.get(name, value['value'])
        return {'visible': visible, 'writable': writable, 'fresh': current,
                'claimed': bool(access and access.owner), 'values': values, 'pending': bool(draft)}

    def _set_global_option(self, name, value):
        if self.busy or not self.globalOptions['writable'] or name not in global_options.OPTIONS:
            return
        snapshot = self.state.snapshot
        option = global_options.OPTIONS[name]
        if not option.known(snapshot.global_raw[option.offset]) or not option.accepts(value):
            return
        if self._global_draft_source != snapshot:
            self._global_draft_source = snapshot
            self._global_draft = {}
        if int(value) == snapshot.global_raw[option.offset]:
            self._global_draft.pop(name, None)
        else:
            self._global_draft[name] = value
        self.globalChanged.emit()

    @Slot(str, bool)
    def setGlobalBool(self, name, value):
        self._set_global_option(name, value)

    @Slot(str, int)
    def setGlobalValue(self, name, value):
        self._set_global_option(name, value)

    @Slot()
    def resetGlobalOptions(self):
        if not self.busy:
            self._global_draft_source = None
            self._global_draft = {}
            self.globalChanged.emit()

    @Slot()
    def applyGlobalOptions(self):
        if self.busy or not self.globalOptions['writable'] or not self.globalOptions['pending']:
            return
        snapshot = self.state.snapshot
        changes = dict(self._global_draft)

        def done(written):
            if self.state.snapshot != snapshot or not self.state.snapshot_fresh:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            self._on_read_finished({'ok': True, 'snapshot': written.snapshot})
            self._status = 'Общие настройки проверены в RAM. Запись во флеш отложена; постоянное сохранение не подтверждено.'

        self._run_job('write_global_options', lambda: global_options.apply(snapshot, changes, self._backup_dir),
                      done, 'Запись общих настроек и проверка каждой опции…')

    @Property('QVariantMap', notify=snapshotChanged)
    def thirdParty(self):
        snapshot = self.state.snapshot
        access = (snapshot.info.get('access') if snapshot else None)
        supported = access_service.available(snapshot)
        current = bool(self.state.snapshot_fresh and supported)
        return {'visible': bool(snapshot and (snapshot.dialect == 'gpa6' or access_service.legacy_available(snapshot))),
                'legacy':bool(snapshot and snapshot.dialect=='legacy'),
                'supported': current,
                'enabled': bool(access and access.enabled),
                'claimed': bool(access and access.owner),
                'writable': bool(current and access and not access.owner)}

    @Slot(bool)
    def applyThirdParty(self, enabled):
        if self.busy or not self.thirdParty['writable']:
            return
        snapshot = self.state.snapshot
        if enabled == snapshot.info['access'].enabled:
            return

        def done(fresh):
            if self.state.snapshot != snapshot or not self.state.snapshot_fresh:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            self._on_read_finished({'ok': True, 'snapshot': fresh})
            self._status = ('Доступ изменён и проверен обратным чтением.' if snapshot.dialect=='legacy' else
                            'Доступ проверен в RAM. Запись во флеш отложена прошивкой; постоянное сохранение не подтверждено.')

        self._run_job('third_party', lambda: access_service.apply(
            snapshot, enabled, self._backup_dir), done,
            'Изменение доступа и проверка обратным чтением…')

    @Property('QVariantList', notify=snapshotChanged)
    def capabilities(self):
        return self._loc(model.capability_rows(self.state.snapshot))

    @Property('QVariantList', notify=tilesChanged)
    def presetTiles(self):
        return self._loc(model.preset_tiles(self.state))

    def _tiles(self, category):
        return self._loc([tile for tile in model.preset_tiles(self.state)
                          if tile['category'] == category])

    @Property('QVariantList', notify=tilesChanged)
    def stockTiles(self):
        return self._tiles('stock')

    @Property('QVariantList', notify=tilesChanged)
    def localTiles(self):
        return self._tiles('local')

    @Property('QVariantList', notify=tilesChanged)
    def oursTiles(self):
        return self._tiles('ours')

    @Property(bool, notify=snapshotChanged)
    def kind8Available(self):
        return self.state._capability_available('ltc')

    @Property(bool, notify=snapshotChanged)
    def kind9Available(self):
        return self.state._capability_available('ltrx')

    @Property(bool, notify=snapshotChanged)
    def kind10Available(self):
        return self.state._capability_available('animation')

    @Property(bool, notify=snapshotChanged)
    def extensionsSupported(self):
        return model.snapshot_supports_extensions(self.state.snapshot)

    @Property('QVariantMap', notify=presetChanged)
    def presetFile(self):
        result = model.preset_file_map(self.state.preset_file)
        result['selected'] = self.state.selected_preset or ''
        if self._invalid_presets:
            result['warnings'] = list(result['warnings']) + self._invalid_presets
        return result

    @Property('QVariantList', notify=previewChanged)
    def previewColors(self):
        return list(self._preview_colors)

    @Property(int, notify=previewChanged)
    def batteryPreview(self):
        if self._battery_preview is not None:
            return self._battery_preview
        level = model.snapshot_battery(self.state)
        return 65 if level is None else round(level * 100)

    @Property(bool, notify=previewChanged)
    def batteryEstimated(self):
        return self._battery_preview is None and model.snapshot_battery(self.state) is not None

    @Slot(int)
    def setBatteryPreview(self, level):
        self._battery_preview = None if level < 0 else min(100, level)
        self._refresh_preview()

    @Slot(bool)
    def setAdvancedVisible(self, visible):
        self._advanced_visible = visible
        if visible and self._advanced_step:
            self.setAdvancedStep(self._advanced_step)
        else:
            self.state.set_preview_kind(self.state.selected_kind)
            self._refresh_preview()

    @Slot(int)
    def previewReaction(self, slot):
        if 0 <= slot < codec.REACTION_SLOTS:
            self._reaction_preview = slot
            self._refresh_preview()

    @Slot(str)
    def setBatteryColor(self, value):
        self._edit(lambda: self.state.set_charge_palette(value))

    @Slot()
    def resetBatteryPalette(self):
        self._edit(self.state.set_charge_palette)

    @Property(bool, notify=previewChanged)
    def previewPlaying(self):
        return self._preview_playing

    @Property('QVariantList', notify=languageChanged)
    def effects(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.EFFECTS])

    @Property('QVariantList', notify=languageChanged)
    def transitions(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.TRANSITIONS])

    @Property('QVariantList', notify=languageChanged)
    def chargeModes(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.CHARGE_MODES])

    @Property('QVariantList', notify=languageChanged)
    def chargeLayouts(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.CHARGE_LAYOUTS])

    @Property('QVariantList', notify=languageChanged)
    def ltcAxes(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.LTC_AXES])

    @Property('QVariantList', notify=languageChanged)
    def reactionKinds(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.REACTION_KINDS])

    @Property('QVariantList', notify=languageChanged)
    def steps(self):
        return self._loc([{'key': key, 'label': label} for key, label in model.LTCF_STEPS])

    @Property('QVariantList', constant=True)
    def reactionButtons(self):
        return [{'name': name, 'bit': bit} for name, bit in codec.REACTION_BUTTONS]

    @Property(bool, notify=statusChanged)
    def canApplySelected(self):
        return not self.busy and self.state.can_apply_selected()

    @Property(bool, notify=statusChanged)
    def canApplyStandard(self):
        return not self.busy and self.state.can_apply_for('standard')

    @Property(bool, notify=statusChanged)
    def canApplyLtc(self):
        return not self.busy and self.state.can_apply_for('ltc')

    @Property(bool, notify=statusChanged)
    def canApplyLtrx(self):
        return not self.busy and self.state.can_apply_for('ltrx')

    @Property(bool, notify=statusChanged)
    def canApplyAnimation(self):
        return not self.busy and self.state.can_apply_for('animation')

    @Property(bool, notify=statusChanged)
    def canApply(self):
        return self.canApplySelected

    @Property(bool, notify=snapshotChanged)
    def hasSnapshot(self):
        return self.state.snapshot is not None

    # -- experimental / page -------------------------------------------------
    @staticmethod
    def _default_prefs_path():
        config = (os.environ.get('APPDATA') if os.name == 'nt'
                  else os.environ.get('XDG_CONFIG_HOME'))
        fallback = 'AppData/Roaming' if os.name == 'nt' else '.config'
        return Path(config or Path.home() / fallback) / 'vader5-control' / 'preferences.json'

    @Property(bool, notify=experimentalChanged)
    def experimental(self):
        return self._experimental

    @Property(str, notify=languageChanged)
    def language(self):
        return self._language

    @Property(bool, notify=reducedMotionChanged)
    def reducedMotion(self):
        return self._reduced_motion

    @Slot(bool)
    def setReducedMotion(self, enabled):
        value = enabled is True
        if value == self._reduced_motion and self._prefs.get('reduced_motion') is value:
            return
        self._reduced_motion = value
        self._prefs['reduced_motion'] = value
        self._save_prefs()
        self.reducedMotionChanged.emit()

    def _save_prefs(self):
        try:
            self._prefs_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._prefs_path.with_name(self._prefs_path.name + '.tmp')
            temp.write_text(json.dumps(self._prefs, ensure_ascii=False, indent=2),
                            encoding='utf-8')
            temp.replace(self._prefs_path)
        except OSError:
            pass

    def _loc(self, value):
        if self._language != 'en':
            return value
        if isinstance(value, str):
            return _translate(value, 'en')
        if isinstance(value, dict):
            return {key: self._loc(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._loc(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self._loc(item) for item in value)
        return value

    @Slot(str)
    def setLanguage(self, language):
        value = 'en' if language == 'en' else 'ru'
        if value == self._language and self._prefs.get('lang') == value:
            return
        self._language = value
        self._prefs['lang'] = value
        self._save_prefs()
        self.languageChanged.emit()
        # Re-read translated labels/maps in QML after switching language.
        for signal in (self.statusChanged, self.snapshotChanged, self.draftChanged,
                       self.presetChanged, self.tilesChanged, self.advancedChanged,
                       self.inputChanged, self.hardwareChanged, self.motorChanged,
                       self.testerChanged, self.experimentalChanged):
            signal.emit()

    @Slot(bool)
    def setExperimental(self, enabled):
        value = enabled is True
        if value == self._experimental and self._prefs.get('experimental') is value:
            return
        self._experimental = value
        if not value:
            # Hide the beta editor without discarding its local draft. Do not
            # carry an armed write or a listening/recording subscription across.
            self._mapping_armed = False
            self.stopMappingListen()
            self.stopMacroRecording()
            self.mappingChanged.emit()
        self._prefs['experimental'] = value
        self._save_prefs()
        self.experimentalChanged.emit()
        self.statusChanged.emit()

    # -- SDL tester -----------------------------------------------------------
    @Property(bool, notify=testerMetaChanged)
    def testerRunning(self):
        return self._tester_active

    @Property(bool, notify=testerMetaChanged)
    def testerConnecting(self):
        return self._tester_connecting

    @Property('QVariantList', notify=testerButtonsChanged)
    def testerButtons(self):
        return list(self._tester_buttons)

    @Property('QVariantList', notify=testerAxesChanged)
    def testerAxes(self):
        return list(self._tester_axes)

    @Property('QVariantList', notify=testerAxesChanged)
    def testerTriggers(self):
        axes = self._tester_axes
        lt = max(0.0, float(axes[4])) * 100.0 if len(axes) > 4 else 0.0
        rt = max(0.0, float(axes[5])) * 100.0 if len(axes) > 5 else 0.0
        return [round(lt, 1), round(rt, 1)]

    @Property('QVariantList', notify=testerMotionChanged)
    def testerGyro(self):
        return list(self._tester_gyro)

    @Property('QVariantList', notify=testerMotionChanged)
    def testerAccel(self):
        return list(self._tester_accel)

    @Property(bool, notify=testerMotionChanged)
    def testerHasGyro(self):
        return len(self._tester_gyro) == 3

    @Property(bool, notify=testerMotionChanged)
    def testerHasAccel(self):
        return len(self._tester_accel) == 3

    @Property(str, notify=testerMetaChanged)
    def testerBattery(self):
        return '' if self._tester_battery is None else str(self._tester_battery) + '%'

    @Property(str, notify=testerMetaChanged)
    def testerFirmware(self):
        return self._tester_firmware

    @Property(str, notify=testerButtonsChanged)
    def testerLast(self):
        return self._loc(self._tester_last)

    @Property(str, notify=testerAxesChanged)
    def testerAxisSummary(self):
        return self._loc(self._tester_axis_summary)

    @Property(str, notify=testerMetaChanged)
    def testerError(self):
        return self._loc(self._tester_error)

    @Slot()
    def toggleTester(self):
        if self._tester_active or getattr(self.reader, 'pad', None) is not None or getattr(self.reader, 'waiting', False):
            self.stopTester()
        else:
            self.startTester()

    @Slot()
    def startTester(self):
        if self.busy:
            return
        self._stop_tester(refresh=False)
        self._tester_error = ''
        self._tester_last = 'Подключение…'
        self._tester_connecting = True
        self._tester_active = True
        self._status = 'Подключение…'
        self.testerChanged.emit()
        self.statusChanged.emit()
        try:
            self.reader.start(wait=False)
        except Exception as error:
            text = model.describe_error(error)
            self._stop_tester()
            self._tester_error = text
            self.testerMetaChanged.emit()
            self._set_status(text, text)
            return
        self._tester_timer.start()

    @Slot()
    def stopTester(self):
        self._stop_tester()
        self.statusChanged.emit()

    def _stop_tester(self, *, refresh=True):
        was_active = self._tester_active or self._tester_connecting
        if getattr(self, '_tester_timer', None) is not None:
            self._tester_timer.stop()
        should_close = (was_active or
                        getattr(self.reader, 'pad', None) is not None or
                        getattr(self.reader, 'waiting', False))
        if should_close and getattr(self, 'reader', None) is not None:
            try:
                self.reader.close()
            except Exception as error:
                self._tester_error = model.describe_error(error)
        self._tester_active = False
        self._tester_connecting = False
        self._tester_buttons = []
        self._tester_axes = [0.0] * 6
        self._tester_gyro = []
        self._tester_accel = []
        self._tester_battery = None
        self._tester_firmware = ''
        self._tester_last = '—'
        self._tester_axis_summary = 'LS —   RS —   LT —   RT —'
        if was_active:
            self.testerChanged.emit()
        if should_close and refresh:
            self._refresh_access_after_tester()

    def _refresh_access_after_tester(self):
        snapshot = self.state.snapshot
        if self.busy or not self.state.snapshot_fresh or not access_service.available(snapshot):
            return
        self._access_refreshing = True
        self._status = self._loc('Проверка доступа после тестера…')
        self.statusChanged.emit()
        self.snapshotChanged.emit(); self.inputChanged.emit(); self.motorChanged.emit()
        def work():
            try:
                result = service.refresh_volatile_access(snapshot)
                payload = {'before': snapshot, 'snapshot': result}
            except Exception as error:
                payload = {'before': snapshot, 'error': model.describe_error(error)}
            self._accessRefreshResult.emit(payload)
        threading.Thread(target=work, name='vader5-tester-access-refresh', daemon=True).start()

    @Slot(object)
    def _on_access_refresh_finished(self, payload):
        self._access_refreshing = False
        before = payload['before']
        if not self.state.snapshot_fresh or self.state.snapshot is not before:
            self.statusChanged.emit()
            return
        if 'error' in payload:
            self.invalidate_snapshot()
            self._set_status(self._loc('Не удалось проверить доступ после тестера. Считайте устройство заново.'), payload['error'])
            return
        fresh = payload['snapshot']
        # Service proved the same identity/profile/A1/LSTA. Rebind the exact
        # snapshot-scoped drafts without reconstructing or dropping them.
        self.state.snapshot = fresh
        for attribute in ('_gpa6_input', '_gpa6_motor', '_dbcf_draft', '_rbcf_draft', '_gpa6_hapt_draft'):
            draft = getattr(self, attribute)
            if draft and draft[0] is before:
                setattr(self, attribute, (fresh, *draft[1:]))
        if self._mapping_source is before:
            self._mapping_source = fresh
        if self._global_draft_source is before:
            self._global_draft_source = fresh
        access = fresh.info.get('access')
        if access and access.owner:
            self._status = self._loc('Устройство ещё занято внешней программой. После освобождения обновите доступ.')
        elif access and not access.enabled:
            self._status = self._loc('Сторонний доступ выключен.')
        else:
            self._status = self._loc('Тестер остановлен. Настройки снова доступны.')
        self._error = ''
        self.snapshotChanged.emit(); self.inputChanged.emit(); self.motorChanged.emit()
        self.hardwareChanged.emit(); self.draftChanged.emit(); self.tilesChanged.emit()
        self.statusChanged.emit()

    @Slot()
    def reconnectTester(self):
        if self.busy:
            return
        self._stop_tester(refresh=False)
        self.startTester()

    @Property('QVariantMap', notify=steamFixChanged)
    def steamFix(self):
        return {**self._steam_fix_state, 'linux': sys.platform.startswith('linux'), 'windows': sys.platform == 'win32' and isinstance(self._steam_fix, (steam_sdl_windows.WindowsSteamFix, steam_sdl_channel.ChannelSteamFix)), 'busy': self._steam_fix_busy}

    @Slot()
    def refreshSteamFix(self):
        self._steam_fix_job('check')

    @Slot(bool)
    def startupSteamFix(self, automatic):
        self._steam_fix_job('startup-network' if automatic else 'startup-offline')

    @Slot(str)
    def applySteamFix(self, action):
        if action in ('install', 'restore') and self._steam_fix_state.get(action):
            self._steam_fix_job(action)

    def _steam_fix_job(self, action):
        if not (self.steamFix['linux'] or self.steamFix['windows']) or self._steam_fix_busy:
            return
        # Startup policy discovery and local inspection do not touch the pad
        # or Steam files, and must not lock hardware while DNS is slow.
        blocking = not action.startswith('startup-')
        if blocking and self.busy:
            return
        self._steam_fix_busy = True
        self._steam_fix_blocks = blocking
        self.steamFixChanged.emit();self.statusChanged.emit()
        def worker():
            try:
                if action in ('check','startup-network','startup-offline'):
                    if isinstance(self._steam_fix, steam_sdl_channel.ChannelSteamFix):
                        value = self._steam_fix.refresh(network=action!='startup-offline',download=action=='check')
                    else:
                        value = self._steam_fix.inspect()
                else:
                    value = self._steam_fix.apply(action)
                if action == 'restore' and sys.platform.startswith('linux'):
                    value = {**value, 'message': 'Фикс Vader5 отключён; его SDL больше не загружается.'}
            except (OSError, ValueError, RuntimeError) as error:
                value = self._steam_fix.inspect()
                value = {**value, 'message': str(error) if isinstance(error,steam_sdl_fix.FixError) else ('Не удалось изменить SDL Steam. Ничего не повторяйте вслепую.' if sys.platform == 'win32' else 'Не удалось изменить ярлык Steam.')}
            self._steamFixResult.emit(value)
        threading.Thread(target=worker, name='vader5-steam-sdl', daemon=True).start()

    @Slot(object)
    def _steam_fix_done(self, state):
        self._steam_fix_busy = False
        self._steam_fix_blocks = False
        self._steam_fix_state = state
        self.steamFixChanged.emit();self.statusChanged.emit()

    @Property(str, notify=statusChanged)
    def linuxMode(self):
        return self._linux_mode

    @Slot()
    def refreshLinuxMode(self):
        if not sys.platform.startswith("linux") or self.busy:
            return
        try:
            self._linux_mode = input_service.backend.mode() or 'off'
        except (OSError, subprocess.SubprocessError):
            self._linux_mode = 'unknown'
        self.statusChanged.emit()

    @Slot(str)
    def launchLinuxMode(self, mode):
        if not sys.platform.startswith("linux") or self.busy or mode not in ('native', 'padctl'):
            return
        from .firmware import find_linux_terminal
        try:
            if input_service.backend.steam_running():
                raise RuntimeError('Перед переключением закройте Steam.')
            cli = Path.home() / '.local/bin/vader5'
            if not cli.is_file() or not os.access(cli, os.X_OK):
                raise RuntimeError('Установите Linux-драйвер через install.sh.')
            if mode == 'padctl' and not shutil.which('padctl'):
                raise RuntimeError('Padctl не установлен.')
            unit = 'padctl' if mode == 'padctl' else 'vader5-rumble'
            check = input_service.backend.run(
                ['systemctl', '--user', 'show', '-p', 'LoadState', '--value', unit])
            if check.returncode or check.stdout.strip() != 'loaded':
                raise RuntimeError(f'Недоступна служба {unit}. Проверьте установку.')

            terminal = (['ghostty', '--wait-after-command=true', '-e']
                        if shutil.which('ghostty') else find_linux_terminal())
            if not terminal:
                raise RuntimeError('Не найден терминал. Введите vader5 ' + mode)
            self._stop_tester(refresh=False)
            if self._firmware_controller is None:
                raise RuntimeError('Не подключён координатор операций.')
            self._firmware_controller._launch_external(tuple([*terminal, str(cli), mode]), False, len(terminal))
            self._linux_mode = ''
            self._set_status('После переключения переподключите геймпад и проверьте режим.')
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self._set_status(str(error), str(error))

    @Slot(int)
    def setPage(self, page):
        page = int(page)
        previous = self._page
        self._page = page
        if page != self.LIGHTING_PAGE:
            self._preview_timer.stop()
        elif previous != page and self._preview_playing:
            self._refresh_preview()
            self._preview_timer.start()
        if self._tester_active and page != self.TESTER_PAGE:
            self._stop_tester()
            self.statusChanged.emit()

    @Slot()
    def pollTester(self):
        if not self._tester_active:
            return
        try:
            sample = self.reader.poll()
        except Exception as error:
            text = model.describe_error(error)
            self._stop_tester()
            self._tester_error = text
            self.testerMetaChanged.emit()
            self._set_status(text, text)
            return
        if sample:
            old_meta = (self._tester_connecting, self._tester_battery,
                        self._tester_firmware, self._tester_error)
            old_buttons = (self._tester_buttons, self._tester_last)
            old_axes = self._tester_axes
            old_motion = (self._tester_gyro, self._tester_accel)
            self._tester_connecting = False
            buttons = sorted(str(name) for name in sample.get('pressed', ()))
            self._tester_buttons = buttons
            raw_axes = list(sample.get('axes', [0.0] * 6))
            if len(raw_axes) < 6:
                raw_axes.extend([0.0] * (6 - len(raw_axes)))
            self._tester_axes = [float(v) for v in raw_axes[:6]]
            motion = sample.get('motion') or {}
            gyro = motion.get('gyro')
            accel = motion.get('accel')
            self._tester_gyro = [float(v) for v in gyro] if gyro is not None else []
            self._tester_accel = [float(v) for v in accel] if accel is not None else []
            self._tester_battery = sample.get('battery')
            self._tester_firmware = sample.get('firmware') or ''
            axes = self._tester_axes
            axes_changed = old_axes != axes
            if axes_changed or old_meta[0]:
                self._tester_axis_summary = (
                    'LS %.2f, %.2f   RS %.2f, %.2f   LT %.0f%%   RT %.0f%%'
                    % (axes[0], axes[1], axes[2], axes[3],
                       max(0.0, axes[4]) * 100, max(0.0, axes[5]) * 100))
                axes_changed = True
            self._tester_last = ('Нажато: ' + ', '.join(name.upper() for name in buttons)
                                 if buttons else 'Подключён')
            self._tester_error = ''
            # Update every field before notifying any binding so the UI sees
            # one coherent sample. No rounding/deadband: even tiny changes
            # retain the existing 20 ms polling cadence and full precision.
            if old_buttons != (buttons, self._tester_last):
                self.testerButtonsChanged.emit()
            if axes_changed:
                self.testerAxesChanged.emit()
            if old_motion != (self._tester_gyro, self._tester_accel):
                self.testerMotionChanged.emit()
            if old_meta != (self._tester_connecting, self._tester_battery,
                            self._tester_firmware, self._tester_error):
                self.testerMetaChanged.emit()
        elif (getattr(self.reader, 'pad', None) is None and
              not getattr(self.reader, 'waiting', False)):
            self._stop_tester()
            self._set_status('Тестер остановлен: геймпад не подключён.')

    @Slot()
    def startInputReader(self):
        self.startTester()

    @Slot()
    def stopInputReader(self):
        self.stopTester()

    @Slot()
    def toggleReader(self):
        self.toggleTester()

    @Slot()
    def reconnectInput(self):
        self.reconnectTester()

    @Slot()
    def shutdown(self):
        if self._mapping_listen_cancel is not None:
            self._mapping_listen_cancel.set()
        if self._mapping_record_cancel is not None:
            self._mapping_record_cancel.set()
        self._stop_tester(refresh=False)
        self._preview_timer.stop()

    # -- input / hardware / motor settings properties ------------------------
    @Property('QVariantMap', notify=inputChanged)
    def sticksDraft(self):
        if self._sticks_draft is None:
            return {'ready': False}
        return {
            'ready': True,
            'left': self._copy_stick(self._sticks_draft[0]),
            'right': self._copy_stick(self._sticks_draft[1]),
        }

    @staticmethod
    def _copy_stick(value):
        return {'center': int(value.get('center', 0)),
                'end': int(value.get('end', 0)),
                'shape': int(value.get('shape', 0)),
                'edge': int(value.get('edge', 0)),
                'points': [int(v) for v in value.get('points', ())],
                'type': int(value.get('type', 0))}

    @Property('QVariantMap', notify=inputChanged)
    def triggersDraft(self):
        if self._trigger_draft is None:
            return {'ready': False}
        return {
            'ready': True,
            'left': {'kind': self._trigger_draft[0].get('kind', 0),
                     'fields': list(self._trigger_draft[0].get('fields', []))},
            'right': {'kind': self._trigger_draft[1].get('kind', 0),
                      'fields': list(self._trigger_draft[1].get('fields', []))},
        }

    @Property('QVariantMap', notify=inputChanged)
    def triggerDraft(self):
        return self.triggersDraft

    @Property(bool, notify=inputChanged)
    def sticksReady(self):
        return self._input_profiles.get('sticks') is not None

    @Property(bool, notify=inputChanged)
    def triggersReady(self):
        return self._input_profiles.get('trigger_curves') is not None

    @Property(bool, notify=inputChanged)
    def sticksEditable(self):
        return bool(input_service.backend.WINDOWS) and not self.gpa6Input

    @Property(bool, notify=inputChanged)
    def triggersEditable(self):
        return not self.gpa6Input

    @Property(str, notify=inputChanged)
    def sticksStatus(self):
        return self._loc(self._sticks_status)

    @Property(str, notify=inputChanged)
    def triggersStatus(self):
        return self._loc(self._triggers_status)

    @Property('QVariantList', notify=hardwareChanged)
    def hardwareFlags(self):
        state = self._hardware_state
        labels = {
            'quick_switch': 'Быстрое переключение профилей Fn + ABXY',
            'mapping': 'Переназначения в прошивке',
            'debounce': 'Подавление мелкого дрожания стиков',
            'auto_center': 'Автокалибровка центра стиков',
            'rebound': 'Подавление отскока стиков',
        }
        rows = []
        for key in input_service.hardware_settings.FLAGS:
            supported = bool(state is not None and state.supported(key))
            checked = bool(self._hardware_flags.get(
                key, state.enabled(key) if state is not None else False))
            rows.append({'key': key, 'label': labels.get(key, key),
                         'supported': supported, 'checked': checked})
        return self._loc(rows)

    @Property(bool, notify=hardwareChanged)
    def hardwareAvailable(self):
        return self._hardware_state is not None

    @Property(int, notify=hardwareChanged)
    def hardwareSleep(self):
        return self._hardware_sleep

    @Property(bool, notify=hardwareChanged)
    def hardwareSleepEdit(self):
        return self._hardware_sleep_edit

    @Property(str, notify=hardwareChanged)
    def hardwareStatus(self):
        return self._loc(self._hardware_status)

    @Property(str, notify=hardwareChanged)
    def hardwareSleepNote(self):
        if self._hardware_state is not None and self._hardware_state.sleep == 0:
            return self._loc('Геймпад вернул 0: этот ответ не различает выключенный сон и '
                             'заводской таймер. Для явной настройки включите изменение таймера.')
        return self._loc('Таймер для обычного подключения. При потере связи прошивка может '
                         'использовать отдельный таймер выключения.')

    @Property(bool, notify=motorChanged)
    def motorReady(self):
        return self._motor_config is not None

    @Property(int, notify=motorChanged)
    def motorProfile(self):
        return 0 if self._motor_config is None else self._motor_config.profile % 4 + 1

    @Property('QVariantList', notify=motorChanged)
    def motorGains(self):
        return [int(v) for v in self._motor_gains]

    @Property('QVariantList', notify=motorChanged)
    def motorEnabled(self):
        return [bool(v) for v in self._motor_enabled]

    @Property('QVariantList', notify=motorChanged)
    def motorTriggers(self):
        return [{'source': int(t.get('source', -1)),
                 'fields': [int(v) for v in t.get('fields', [])],
                 'min': int(t.get('fields', [0])[0]) if t.get('fields') else 0,
                 'max': int(t.get('fields', [0, 255])[1]) if len(t.get('fields', [])) > 1 else 0,
                 'filter': int(t.get('fields', [0, 0, 1])[2]) if len(t.get('fields', [])) > 2 else 0,
                 'press': int(t.get('fields', [0, 0, 0, 1])[3]) if len(t.get('fields', [])) > 3 else 0}
                for t in self._motor_triggers]

    @Property('QVariantList', notify=languageChanged)
    def motorSources(self):
        return self._loc(['Канал триггера', 'Основные моторы: левый первым',
                          'Основные моторы: правый первым', 'Выключен'])

    @Property(str, notify=motorChanged)
    def motorStatus(self):
        return self._loc(self._motor_status)

    @Property('QVariantList', notify=motorChanged)
    def rumbleLevels(self):
        return [int(v) for v in self._rumble_levels]

    @Property('QVariantMap', notify=inputChanged)
    def inputState(self):
        return {'sticksReady': self.sticksReady,
                'triggersReady': self.triggersReady,
                'sticksEditable': self.sticksEditable,
                'triggersEditable': self.triggersEditable,
                'sticksStatus': self._sticks_status,
                'triggersStatus': self._triggers_status}

    @Property('QVariantMap', notify=hardwareChanged)
    def hardwareState(self):
        return {'ready': self.hardwareAvailable,
                'sleep': self._hardware_sleep,
                'sleepEdit': self._hardware_sleep_edit,
                'flags': {row['key']: row['checked'] for row in self.hardwareFlags}}

    @Property('QVariantMap', notify=motorChanged)
    def motorDraft(self):
        return {'ready': self.motorReady, 'profile': self.motorProfile,
                'gains': self.motorGains, 'enabled': self.motorEnabled,
                'triggers': self.motorTriggers}

    # -- status helpers ---------------------------------------------------
    def _set_status(self, message, error=''):
        self._status = message
        self._error = error
        self.statusChanged.emit()

    def _guard(self, action, success_message=None):
        try:
            result = action()
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка: {text}', text)
            return None
        self._error = ''
        if success_message is not None:
            self._status = success_message
        self.statusChanged.emit()
        return result

    def _after_draft_change(self, *, tiles=False, preset=False):
        self.draftChanged.emit()
        self.snapshotChanged.emit()
        self.statusChanged.emit()
        if tiles:
            self.tilesChanged.emit()
        if preset:
            self.presetChanged.emit()
        self._refresh_preview()

    def _edit(self, action):
        if self.busy:
            return False
        self._guard(action)
        if self._error:
            return False
        if self._advanced_visible and self._advanced_step == 4 and self.state.preview_kind == 'ltc':
            self.state.preview_kind = 'ltrx'
        self._after_draft_change()
        return True

    def _refresh_preview(self):
        state = self.state
        slot = self._reaction_preview if self._advanced_visible and self._advanced_step == 4 else None
        if self._preview_playing:
            if state.preview_kind == 'standard':
                speed = max(0.1, state.draft.period / 10.0)
            elif state.preview_kind == 'animation':
                speed = max(0.4, state.animation_draft.interval / 5.0)
            elif state.preview_kind == 'ltc':
                speed = max(0.8, state.ltc_draft.refresh_ms / 25.0)
            else:
                speed = 1.8
            elapsed = time.monotonic() - self._preview_start
            cycle = (elapsed / speed) % 1.0
            if state.preview_kind == 'ltrx' and slot is None:
                enabled = [i for i, reaction in enumerate(state.ltrx_draft.slots)
                           if reaction.kind != codec.REACTION_OFF and reaction.button_mask]
                if enabled:
                    slot = enabled[int(elapsed / speed) % len(enabled)]
        else:
            cycle = 0.0 if state.preview_kind == 'standard' and state.draft.effect == 'frames' else 0.35
        battery = (self._battery_preview / 100 if self._battery_preview is not None
                   else model.snapshot_battery(state))
        self._preview_colors = model.preview_for(state, self._preview_playing, cycle,
                                                  battery=battery, slot=slot)
        self.previewChanged.emit()

    def _on_preview_tick(self):
        if not self._preview_playing or self._page != self.LIGHTING_PAGE:
            self._preview_timer.stop()
            return
        self._refresh_preview()

    # -- overview / read actions -----------------------------------------
    @Slot(bool)
    def setProbeCustom(self, enabled):
        if self.busy:
            return
        self._probe_custom = bool(enabled)
        self.statusChanged.emit()

    @Slot()
    def readDevice(self):
        self._stop_tester(refresh=False)
        if self.busy:
            return
        self.invalidate_snapshot()
        self._busy = True
        self._reading = True
        self._error = ''
        self._status = 'Чтение с устройства (только явная команда, асинхронно)…'
        self._preview_playing = False
        self._preview_timer.stop()
        self.statusChanged.emit()
        self.previewChanged.emit()
        probe = self._probe_custom

        def work():
            try:
                snapshot = service.read_device_snapshot(probe_custom=probe)
                payload = {'ok': True, 'snapshot': snapshot}
            except Exception as error:
                payload = {'ok': False, 'error': model.describe_error(error)}
            self._readResult.emit(payload)

        threading.Thread(target=work, name='vader5-read', daemon=True).start()

    @Slot(object)
    def _on_read_finished(self, payload):
        self._busy = False
        self._reading = False
        if not payload.get('ok'):
            self.invalidate_snapshot()
            self._set_status(f'Не удалось считать устройство: {payload.get("error", "")}',
                             payload.get('error', ''))
            return
        self._battery_preview = None
        self._stick_settings_failure = ''
        old_key = self.state.draft_key
        self._clear_mapping()
        self._global_draft_source = None
        self._global_draft = {}
        fresh = self.state.apply_snapshot(payload['snapshot'])
        self._gpa6_input = self._gpa6_motor = None
        self._dbcf_draft = self._rbcf_draft = None
        self._gpa6_axis_changes = {}
        self._gpa6_axis_write_section = ""
        self._gpa6_motor_changes = {}
        self._gpa6_hcfg_draft = None
        self._gpa6_hapt_draft = None
        self._gpa6_motor_write_enabled = False
        self.inputChanged.emit()
        self.motorChanged.emit()
        if old_key != self.state.draft_key:
            self._clear_legacy_settings()
        if fresh:
            self._advanced_step = self.state.detail_step_for_selection()
            self.advancedChanged.emit()
        if fresh:
            self._status = ('Снимок активного профиля обновлён; черновики привязаны к этому профилю.')
        else:
            self._status = ('Снимок активного профиля обновлён; изменения этого профиля сохранены в черновике.')
        self._error = ''
        self.statusChanged.emit()
        self.snapshotChanged.emit()
        self.draftChanged.emit()
        self.tilesChanged.emit()
        self._refresh_preview()

    @Slot()
    def takeSnapshotIntoDraft(self):
        if self.busy:
            return
        self._guard(self.state.take_snapshot_into_draft,
                    'Стандартный черновик заменён данными снимка устройства.')
        if self._error:
            return
        self._after_draft_change(tiles=True)

    @Slot(str)
    def takeSnapshotIntoAdvanced(self, kind):
        if self.busy:
            return
        actions = {
            'ltc': (self.state.take_snapshot_into_ltc, 'Черновик LTCF заменён данными снимка.'),
            'ltrx': (self.state.take_snapshot_into_ltrx, 'Черновик LTRX заменён данными снимка.'),
            'animation': (self.state.take_snapshot_into_animation, 'Черновик LANT заменён данными снимка.'),
        }
        item = actions.get(kind)
        if item is None:
            return
        self._guard(item[0], item[1])
        if self._error:
            return
        self._after_draft_change(tiles=True)

    @Slot()
    def restoreOriginalPreset1(self):
        if self.busy:
            return
        self._guard(self.state.restore_original_preset1,
                    'В черновик возвращён исходный снимок профиля 1 (пресет 1).')
        if self._error:
            return
        self._after_draft_change(tiles=True)

    # -- Presets page -----------------------------------------------------
    @Slot(str)
    def selectMode(self, mode_id):
        if self.busy:
            return
        self._guard(lambda: self.state.select_mode(mode_id))
        if self._error:
            return
        self._advanced_step = self.state.detail_step_for_selection()
        self.advancedChanged.emit()
        self._status = 'Режим выбран в черновик. Применение — только по кнопке.'
        self._error = ''
        self._after_draft_change(tiles=True, preset=True)

    @Slot(str)
    def setQuickColor(self, value):
        self._edit(lambda: self.state.set_quick_color(value))

    @Slot(float)
    def setQuickBrightness(self, value):
        self._edit(lambda: self.state.set_quick_brightness(value))

    @Slot(float)
    def setQuickSpeed(self, value):
        self._edit(lambda: self.state.set_quick_speed(value))

    @Property(int, notify=previewChanged)
    def reactionPreviewSlot(self):
        return self._reaction_preview

    @Slot()
    def prepareAdvancedForSelection(self):
        if self.busy:
            return
        self._reaction_preview = self.state._active_reaction_slot()[0]
        self.setAdvancedStep(self.state.detail_step_for_selection())

    @Slot()
    def convertStandardDetails(self):
        if self.busy or self.state.selected_kind != 'standard' or self.state.draft.effect not in ('per_led', 'frames'):
            return
        result = self._guard(self.state.prepare_advanced_for_selection)
        if self._error or result is None:
            return
        self.setAdvancedStep(int(result))
        self._after_draft_change()

    @Slot(int)
    def setAdvancedStep(self, step):
        step = max(0, min(6, int(step)))
        self._advanced_step = step
        mapping = {1: 'ltc', 2: 'ltc', 3: 'ltc', 4: 'ltrx',
                   5: 'animation', 6: 'standard'}
        self.state.set_preview_kind(mapping.get(step, self.state.selected_kind))
        self.advancedChanged.emit()
        self.draftChanged.emit()
        self._refresh_preview()

    @Slot(str, result=bool)
    def hasLightingPreset(self, name):
        try:
            key = model.advanced_store.preset_key(name)
            return (self._library_dir / (key + '.json')).exists()
        except ValueError:
            return False

    @Slot(str, bool, result=bool)
    def saveLightingPreset(self, name, overwrite):
        if self.busy:
            return False
        kind = self.state.preview_kind if self._advanced_visible else self.state.selected_kind
        self._guard(lambda: self.state.save_named(self._library_dir, name, kind, overwrite))
        if self._error:
            return False
        self._status = 'Пресет сохранён на компьютере. Геймпад не изменён.'
        self._after_draft_change(tiles=True, preset=True)
        return True

    # -- local preset files ----------------------------------------------
    @Slot(str)
    def loadPresetFile(self, path):
        if self.busy:
            return
        try:
            catalog = self.state.load_preset_file(path)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка файла пресетов: {text}', text)
            return
        self._error = ''
        count = len(catalog.presets)
        if count:
            self._status = f'Загружен локальный файл пресетов: доступно {count}.'
            if catalog.warnings:
                self._status += f' Пропущено записей: {len(catalog.warnings)}.'
        else:
            self._status = 'В файле нет корректных пресетов.'
        self.statusChanged.emit()
        self.presetChanged.emit()
        self.tilesChanged.emit()

    @Slot()
    def loadSelectedPreset(self):
        if self.busy:
            return
        self._guard(lambda: self.state.load_preset(),
                    'Пресет загружен в черновик. Снимок устройства не изменён.')
        if self._error:
            return
        self._after_draft_change(tiles=True, preset=True)

    @Slot(str)
    def selectPreset(self, name):
        if self.busy:
            return
        if self.state.preset_file is None:
            return
        if name in self.state.preset_file.presets:
            self.state.selected_preset = name
            self.presetChanged.emit()

    @Slot(str, str)
    def savePresetFile(self, path, name):
        if self.busy:
            return
        try:
            self.state.save_current_preset(path, name)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Не удалось сохранить пресет: {text}', text)
            return
        self._set_status(f'Черновик сохранён в локальный файл пресетов: {path}')
        self.presetChanged.emit()
        self.tilesChanged.emit()

    @Slot(str)
    def saveAdvancedFile(self, path):
        if self.busy:
            return
        try:
            saved = self.state.save_advanced_file(path)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Не удалось сохранить расширенный черновик: {text}', text)
            return
        self._set_status(f'Расширенный черновик сохранён локально: {saved}')
        self.draftChanged.emit()
        self.statusChanged.emit()

    @Slot(str)
    def loadAdvancedFile(self, path):
        if self.busy:
            return
        try:
            self.state.load_advanced_file(path)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Не удалось загрузить расширенный черновик: {text}', text)
            return
        self._error = ''
        if self.state.selected_kind not in ('standard', 'ltc', 'ltrx', 'animation'):
            self.state.preview_kind = 'standard'
        self._status = 'Локальный расширенный черновик загружен; снимок устройства не изменён.'
        self._after_draft_change(tiles=True)

    @Slot(str, result=str)
    def localPath(self, path):
        if isinstance(path, str) and path.startswith('file:'):
            local = QUrl(path).toLocalFile()
            if local:
                return local
        return path

    # -- standard draft editing ------------------------------------------
    @Slot(str)
    def setEffect(self, effect):
        self._edit(lambda: self.state.set_effect(effect))

    @Slot(float)
    def setBrightness(self, value):
        self._edit(lambda: self.state.set_brightness(value))

    @Slot(float)
    def setPeriod(self, value):
        self._edit(lambda: self.state.set_period(value))

    @Slot(str)
    def setTransition(self, transition):
        self._edit(lambda: self.state.set_transition(transition))

    @Slot(int, str)
    def setColor(self, index, value):
        self._edit(lambda: self.state.set_color(index, value))

    @Slot()
    def addColor(self):
        self._edit(self.state.add_color)

    @Slot()
    def removeColor(self):
        self._edit(self.state.remove_color)

    @Slot(int)
    def rotateColors(self, step):
        self._edit(lambda: self.state.rotate_colors(step))

    @Slot(int)
    def setFrameIndex(self, index):
        self._edit(lambda: self.state.set_frame_index(index))

    @Slot(int, int, str)
    def setFrameColor(self, frame, channel, value):
        self._edit(lambda: self.state.set_frame_color(frame, channel, value))

    @Slot(str)
    def fillFrame(self, value):
        self._edit(lambda: self.state.fill_frame(value))

    @Slot()
    def addFrameCopy(self):
        self._edit(self.state.add_frame_copy)

    @Slot()
    def deleteFrame(self):
        self._edit(self.state.delete_frame)

    @Slot(int)
    def moveFrame(self, step):
        self._edit(lambda: self.state.move_frame(step))

    # -- LTCF advanced editing -------------------------------------------
    @Slot(int, str)
    def setLtcBackground(self, index, value):
        self._edit(lambda: self.state.set_ltc_background(index, value))

    @Slot(str)
    def setLtcDotColor(self, value):
        self._edit(lambda: self.state.set_ltc_dot_color(value))

    @Slot(int)
    def setLtcDotBrightness(self, value):
        self._edit(lambda: self.state.set_ltc_dot_brightness(value))

    @Slot(int, int)
    def setLtcMask(self, index, value):
        self._edit(lambda: self.state.set_ltc_mask(index, value))

    @Slot(int)
    def setLtcMaskAll(self, value):
        self._edit(lambda: self.state.set_ltc_mask_all(value))

    @Slot(int)
    def setLtcBrightnessAll(self, value):
        self._edit(lambda: self.state.set_ltc_brightness_all(value))

    @Slot(str, int)
    def setLtcScalar(self, key, value):
        self._edit(lambda: self.state.set_ltc_scalar(key, value))

    @Slot(str, int)
    def setLtcCharge(self, key, value):
        self._edit(lambda: self.state.set_ltc_charge(key, value))

    @Slot(int, int)
    def setLtcBandMv(self, index, value):
        self._edit(lambda: self.state.set_ltc_band_mv(index, value))

    @Slot(int, str)
    def setLtcBandColor(self, index, value):
        self._edit(lambda: self.state.set_ltc_band_color(index, value))

    @Slot(bool)
    def setLtcChargeHasBackground(self, enabled):
        self._edit(lambda: self.state.set_ltc_charge_has_background(enabled))

    @Slot(int, str)
    def setLtcChargeBackground(self, index, value):
        self._edit(lambda: self.state.set_ltc_charge_background(index, value))

    @Slot()
    def ltcStaticOnly(self):
        self._edit(self.state.ltc_static_only)

    @Slot()
    def resetLtc(self):
        self._edit(self.state.reset_ltc)

    @Slot(str)
    def applyLtcMiniPreset(self, name):
        self._edit(lambda: self.state.apply_ltc_mini_preset(name))

    # -- LTRX advanced editing -------------------------------------------
    @Slot(int, int)
    def setReactionKind(self, slot, kind):
        self._edit(lambda: self.state.set_reaction_kind(slot, kind))

    @Slot(int, int)
    def toggleReactionButton(self, slot, bit):
        self._edit(lambda: self.state.toggle_reaction_button(slot, bit))

    @Slot(int, str)
    def setReactionColor(self, slot, value):
        self._edit(lambda: self.state.set_reaction_color(slot, value))

    @Slot(int, int)
    def setReactionBrightness(self, slot, value):
        self._edit(lambda: self.state.set_reaction_brightness(slot, value))

    @Slot(int, int)
    def setReactionDuration(self, slot, value):
        self._edit(lambda: self.state.set_reaction_duration(slot, value))

    @Slot(int)
    def clearReactionSlot(self, slot):
        self._edit(lambda: self.state.clear_reaction_slot(slot))

    @Slot(int)
    def reactionExample(self, slot):
        self._edit(lambda: self.state.reaction_example(slot))

    @Slot()
    def resetLtrx(self):
        self._edit(self.state.reset_ltrx)

    # -- LANT advanced editing -------------------------------------------
    @Slot(int, int)
    def selectAnimationCell(self, frame, led):
        if self.busy:
            return
        self.state.select_animation_cell(frame, led)
        self._after_draft_change()

    @Slot(int, int, str)
    def setAnimationColor(self, frame, led, value):
        self._edit(lambda: self.state.set_animation_color(frame, led, value))

    @Slot(int)
    def setAnimationInterval(self, value):
        self._edit(lambda: self.state.set_animation_interval(value))

    @Slot(int, int)
    def setAnimationMask(self, index, value):
        self._edit(lambda: self.state.set_animation_mask(index, value))

    @Slot(int)
    def setAnimationMaskAll(self, value):
        self._edit(lambda: self.state.set_animation_mask_all(value))

    @Slot(int)
    def setAnimationBrightnessAll(self, value):
        self._edit(lambda: self.state.set_animation_brightness_all(value))

    @Slot()
    def addAnimationFrame(self):
        self._edit(self.state.add_animation_frame)

    @Slot()
    def deleteAnimationFrame(self):
        self._edit(self.state.delete_animation_frame)

    @Slot(str)
    def fillAnimationFrame(self, value):
        self._edit(lambda: self.state.fill_animation_frame(value))

    @Slot()
    def resetAnimation(self):
        self._edit(self.state.reset_animation)

    # -- preview ----------------------------------------------------------
    @Slot()
    def togglePreview(self):
        self._preview_playing = not self._preview_playing
        if self._preview_playing:
            self._preview_start = time.monotonic()
            if self._page == self.LIGHTING_PAGE:
                self._preview_timer.start()
        else:
            self._preview_timer.stop()
        self._refresh_preview()
        self.statusChanged.emit()

    # -- apply ------------------------------------------------------------
    @Slot(str)
    def applyKind(self, kind):
        self._stop_tester()
        if self.busy:
            return
        if not self.state.snapshot_fresh:
            self._set_status('Снимок устарел. Считайте устройство перед записью.')
            return
        paired = kind == 'selected' and self.state.paired_preset()
        if kind == 'selected':
            kind = self.state.selected_kind
        if kind not in ('standard', 'ltc', 'ltrx', 'animation'):
            return
        try:
            target = self.state.paired_targets() if paired else self.state.build_target_for(kind)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Применение недоступно: {text}', text)
            return
        snapshot = self.state.snapshot
        self._draft_before_apply = {
            'standard': self.state.draft,
            'ltc': self.state.ltc_draft,
            'ltrx': self.state.ltrx_draft,
            'animation': self.state.animation_draft,
        }
        self._apply_kind = kind
        self._busy = True
        labels = {'standard': 'штатная LGHT v2', 'ltc': 'LTCF (kind 8)',
                  'ltrx': 'LTRX (kind 9)', 'animation': 'LANT (kind 10)'}
        self._status = f'Запись {labels[kind]} и проверка обратным чтением…'
        self._error = ''
        self._preview_playing = False
        self._preview_timer.stop()
        self.previewChanged.emit()
        self.statusChanged.emit()

        def work():
            try:
                result = (service.apply_preset(snapshot, target, self._backup_dir, with_snapshot=True)
                          if paired else service.apply_target(snapshot, target, self._backup_dir, with_snapshot=True))
                payload = {'ok': True, 'result': result}
            except Exception as error:
                message = model.describe_error(error)
                if paired:
                    message += ' Перед повторной записью считайте настройки заново.'
                payload = {'ok': False, 'error': message}
            self._applyResult.emit(payload)

        threading.Thread(target=work, name='vader5-apply', daemon=True).start()

    @Slot()
    def applyDraft(self):
        self.applyKind('selected')

    @Slot(object)
    def _on_apply_finished(self, payload):
        self._busy = False
        kind = self._apply_kind
        if not payload.get('ok'):
            self.invalidate_snapshot()
            message = payload.get('error', '')
            self._set_status('Запись не подтверждена. Считайте устройство заново. ' + message, message)
            return
        result = payload['result']
        records = result.records
        paired = isinstance(records, tuple)
        before = self._draft_before_apply or {}
        if kind == 'standard' and self.state.draft == before.get('standard'):
            self.state.draft_dirty = False
        if (paired or kind == 'ltc') and self.state.ltc_draft == before.get('ltc'):
            self.state.ltc_dirty = False
        if (paired or kind == 'ltrx') and self.state.ltrx_draft == before.get('ltrx'):
            self.state.ltrx_dirty = False
        if kind == 'animation' and self.state.animation_draft == before.get('animation'):
            self.state.animation_dirty = False
        self.state.apply_snapshot(result.snapshot)
        self._gpa6_input = self._gpa6_motor = None
        self._gpa6_axis_changes = {}
        self._gpa6_axis_write_section = ""
        self._gpa6_motor_changes = {}
        self._gpa6_hcfg_draft = None
        self._gpa6_hapt_draft = None
        self._gpa6_motor_write_enabled = False
        self.inputChanged.emit()
        self.motorChanged.emit()
        self._status = ('Запись и сохранение подтверждены LSTA.' if result.persistence_verified else
                        'Запись подтверждена обратным чтением; постоянное сохранение не подтверждено.')
        self._error = ''
        self.statusChanged.emit()
        self.snapshotChanged.emit()
        self.draftChanged.emit()
        self.tilesChanged.emit()
        self._refresh_preview()

    # -- asynchronous pad operations -----------------------------------------
    def _backup_directory(self):
        return self._backup_dir if self._backup_dir is not None else service.backup_directory()

    def _run_job(self, kind, work, done, message=''):
        if self.busy:
            return False
        self._stop_tester()
        if self.busy:  # an access refresh is running; never queue a blind write
            return False
        self._busy = True
        self._error = ''
        if message:
            self._status = message
        self._pending_job = (kind, done)
        self.statusChanged.emit()

        def runner():
            try:
                payload = {'ok': True, 'kind': kind, 'result': work()}
            except Exception as error:
                payload = {'ok': False, 'kind': kind,
                           'error': model.describe_error(error)}
            self._jobResult.emit(payload)

        threading.Thread(target=runner, name='vader5-' + kind, daemon=True).start()
        return True

    @Slot(object)
    def _on_job_finished(self, payload):
        self._busy = False
        pending = self._pending_job
        self._pending_job = None
        if pending and pending[0] == 'record_mapping_macro':
            self._mapping_record_cancel = None
            self.mappingChanged.emit()
        if pending and pending[0] == 'listen_mapping_source':
            self._mapping_listen_cancel = None
            self.mappingChanged.emit()
        if not payload.get('ok'):
            self.invalidate_snapshot()
            text = payload.get('error', '')
            self._set_status(text, text)
            return
        try:
            if pending is not None and pending[1] is not None:
                pending[1](payload.get('result'))
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(text, text)
            return
        self.statusChanged.emit()

    # -- sticks / trigger curves --------------------------------------------
    @staticmethod
    def _normalize_input_kind(kind):
        value = str(kind)
        if value in ('sticks', 'stick', 'стики'):
            return 'sticks'
        if value in ('trigger_curves', 'triggers', 'trigger', 'триггеры'):
            return 'trigger_curves'
        return None

    def _populate_input(self, kind, profile, message=None):
        number = profile.profile % 4 + 1
        if kind == 'sticks':
            draft = []
            for side in range(2):
                value = profile.stick(side)
                draft.append({'center': int(value['center']),
                              'end': int(value['end']),
                              'shape': int(value['shape']),
                              'edge': int(value['edge']),
                              'points': [int(v) for v in value['points']],
                              'type': int(value['type'])})
            self._sticks_draft = draft
            self._sticks_status = message or (
                f'Считан профиль {number}. Исходные настройки сохранены для отката.')
        else:
            draft = []
            for side in range(2):
                value = profile.trigger(side)
                draft.append({'kind': int(value[0]),
                              'fields': [int(v) for v in value[1:]]})
            self._trigger_draft = draft
            self._triggers_status = message or (
                f'Считан профиль {number}. Исходные настройки сохранены для отката.')
        self.inputChanged.emit()

    def _rebase_motors(self, source):
        current = self._motor_config
        if current is None:
            return
        if (current.device, current.profile) != (source.device, source.profile):
            return
        try:
            self._motor_config = input_service.motors.Settings(
                current.device, current.profile, source.raw)
        except Exception:
            pass
        self.motorChanged.emit()

    def _rebase_input_profiles(self, source):
        identity = (source.device, source.profile)
        for kind, before in tuple(self._input_profiles.items()):
            if before is not None and (before.device, before.profile) == identity:
                try:
                    self._input_profiles[kind] = input_service.input_settings.Profile(
                        *identity, source.raw)
                except Exception:
                    pass
        self._rebase_motors(source)

    @Slot(str)
    def readInput(self, kind):
        if self.gpa6Input:
            if not self.inputReadAvailable or self._normalize_input_kind(kind) is None:
                self._set_status(self.gpa6InputReason, self.gpa6InputReason)
                return
            if self.busy:
                return
            snapshot = self.state.snapshot
            self._gpa6_input = None
            self._gpa6_axis_changes = {}
            self._gpa6_axis_write_section = ""
            self.inputChanged.emit()

            def done(result):
                if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                    raise input_service.protocol.DeviceError('rgb_stale')
                self._gpa6_input = (snapshot, result)
                self.inputChanged.emit()
                self._status = 'Кривые XMUL считаны.'

            self._run_job('read_gpa6_input', lambda: input_service.read_gpa6_input(snapshot),
                          done, 'Чтение настроек активного профиля…')
            return
        if self.state.snapshot is not None and not self.betaReadAvailable:
            self._set_status(self.betaReason, self.betaReason)
            return
        normalized = self._normalize_input_kind(kind)
        if normalized is None:
            self._set_status('Ошибка: неизвестный раздел настроек.', 'input_format')
            return
        directory = self._backup_directory

        def work():
            return input_service.read_input()

        def done(profile):
            input_service.backup_input(profile, directory())
            self._input_originals.setdefault((profile.device, profile.profile), profile)
            self._input_profiles[normalized] = profile
            self._populate_input(normalized, profile)
            self._status = 'Настройки активного профиля считаны.'

        self._run_job('read_input:' + normalized, work, done,
                      'Чтение настроек активного профиля…')

    @Slot()
    def readSticks(self):
        self.readInput('sticks')

    @Slot()
    def readTriggers(self):
        self.readInput('trigger_curves')

    @Slot()
    def readTriggerCurves(self):
        self.readInput('trigger_curves')

    @Slot(str)
    def applyInput(self, kind):
        if self.gpa6Input:
            self._set_status(self.gpa6InputReason, self.gpa6InputReason)
            return
        self._stop_tester()
        if self.busy:
            return
        normalized = self._normalize_input_kind(kind)
        if normalized is None:
            self._set_status('Ошибка: неизвестный раздел настроек.', 'input_format')
            return
        if normalized == 'sticks' and not self.sticksEditable:
            return
        before = self._input_profiles.get(normalized)
        if before is None:
            return
        try:
            if normalized == 'sticks':
                if self._sticks_draft is None:
                    raise input_service.protocol.DeviceError('input_format')
                values = []
                for side in range(2):
                    draft = self._sticks_draft[side]
                    values.append({
                        'center': int(draft['center']),
                        'end': int(draft['end']),
                        'edge': int(before.stick(side)['edge']),
                        'shape': int(draft['shape']),
                        'points': tuple(int(v) for v in draft['points']),
                    })
                after = before.changed_sticks(values)
            else:
                if self._trigger_draft is None:
                    raise input_service.protocol.DeviceError('input_format')
                values = []
                for side in range(2):
                    fields = tuple(int(v) for v in self._trigger_draft[side]['fields'])
                    original = tuple(int(v) for v in before.trigger(side)[1:])
                    kind_byte = 3 if fields != original else int(before.trigger(side)[0])
                    values.append((kind_byte, *fields))
                after = before.changed_triggers(values)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка: {text}', text)
            return
        if normalized == 'sticks':
            allowed = input_service.input_settings.STICK_OFFSETS
        else:
            allowed = input_service.input_settings.TRIGGER_OFFSETS
        directory = self._backup_directory

        def work():
            return input_service.apply_input(before, after, directory(), allowed)

        def done(profile):
            self._rebase_input_profiles(profile)
            self._input_profiles[normalized] = profile
            message = 'Применено и проверено обратным чтением.'
            self._populate_input(normalized, profile, message)
            self._status = 'Настройки применены и проверены обратным чтением.'

        self._run_job('apply_input:' + normalized, work, done,
                      'Запись настроек и проверка обратным чтением…')

    @Slot(str)
    def restoreInput(self, kind):
        if self.gpa6Input:
            self._set_status(self.gpa6InputReason, self.gpa6InputReason)
            return
        self._stop_tester()
        if self.busy:
            return
        normalized = self._normalize_input_kind(kind)
        if normalized is None:
            self._set_status('Ошибка: неизвестный раздел настроек.', 'input_format')
            return
        if normalized == 'sticks' and not self.sticksEditable:
            return
        before = self._input_profiles.get(normalized)
        if before is None:
            return
        original = self._input_originals.get((before.device, before.profile))
        if original is None:
            return
        if normalized == 'sticks':
            allowed = input_service.input_settings.STICK_OFFSETS
        else:
            allowed = input_service.input_settings.TRIGGER_OFFSETS
        directory = self._backup_directory

        def work():
            current = input_service.read_input()
            if (current.device, current.profile) != (original.device, original.profile):
                raise input_service.protocol.DeviceError('rgb_profile')
            raw = bytearray(current.raw)
            for index in allowed:
                raw[index] = original.raw[index]
            target = input_service.input_settings.Profile(
                current.device, current.profile, bytes(raw))
            return input_service.apply_input(current, target, directory(), allowed)

        def done(profile):
            self._rebase_input_profiles(profile)
            self._input_profiles[normalized] = profile
            message = 'Исходные настройки возвращены и проверены обратным чтением.'
            self._populate_input(normalized, profile, message)
            self._status = message

        self._run_job('restore_input:' + normalized, work, done,
                      'Возврат исходных настроек и проверка обратным чтением…')

    @Slot(str)
    def applyInputSettings(self, kind):
        self.applyInput(kind)

    @Slot(str)
    def restoreInputSettings(self, kind):
        self.restoreInput(kind)

    @Slot(str)
    def readInputSettings(self, kind):
        self.readInput(kind)

    @Slot()
    def applySticks(self):
        self.applyInput('sticks')

    @Slot()
    def applyTriggers(self):
        self.applyInput('trigger_curves')

    @Slot()
    def restoreSticks(self):
        self.restoreInput('sticks')

    @Slot()
    def restoreTriggers(self):
        self.restoreInput('trigger_curves')

    @Slot(int, str, int)
    def setStickField(self, side, field, value):
        if self._sticks_draft is None or side not in (0, 1):
            return
        draft = self._sticks_draft[side]
        value = int(value)
        if field in ('center', 'end'):
            draft[field] = max(-128, min(127, value))
        elif field == 'shape':
            draft['shape'] = 1 if value else 0
        elif field == 'edge':
            draft['edge'] = max(-128, min(127, value))
        else:
            return
        self.inputChanged.emit()

    @Slot(int, int, int)
    def setStickPoint(self, side, index, value):
        if self._sticks_draft is None or side not in (0, 1) or not 0 <= index <= 8:
            return
        self._sticks_draft[side]['points'][index] = max(-50, min(205, int(value)))
        self.inputChanged.emit()

    @Slot(int, int, int)
    def setTriggerField(self, side, index, value):
        if self._trigger_draft is None or side not in (0, 1) or not 0 <= index <= 5:
            return
        self._trigger_draft[side]['fields'][index] = max(0, min(255, int(value)))
        self.inputChanged.emit()

    @Slot(int, int, float, result='QVariantList')
    def buildStickCurve(self, center, full, power=1.0):
        try:
            return list(input_service.build_stick_curve(int(center), int(full), float(power)))
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка: {text}', text)
            return []

    @Slot(int, int, result='QVariantList')
    def buildTriggerCurve(self, center, full):
        try:
            return list(input_service.build_trigger_curve(int(center), int(full)))
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка: {text}', text)
            return []

    @Slot(int, int, int, float, result=bool)
    def setStickTemplate(self, side, center, full, power=1.0):
        if self._sticks_draft is None or side not in (0, 1):
            return False
        points = self.buildStickCurve(center, full, power)
        if not points:
            return False
        self._sticks_draft[side]['points'] = [int(v) for v in points]
        self.inputChanged.emit()
        return True

    @Slot(int, int, int, result=bool)
    def setTriggerTemplate(self, side, center, full):
        if self._trigger_draft is None or side not in (0, 1):
            return False
        values = self.buildTriggerCurve(center, full)
        if not values:
            return False
        self._trigger_draft[side]['fields'] = [int(v) for v in values[1:]]
        self.inputChanged.emit()
        return True

    # -- hardware settings ---------------------------------------------------
    def _populate_hardware(self, state):
        self._hardware_state = state
        self._hardware_flags = {
            key: state.enabled(key)
            for key in input_service.hardware_settings.FLAGS}
        self._hardware_sleep = int(state.sleep)
        self._hardware_sleep_edit = False
        self.hardwareChanged.emit()

    @Slot()
    def readHardware(self):
        if self.state.snapshot is not None and not self.betaReadAvailable:
            self._set_status(self.betaReason, self.betaReason)
            return
        def work():
            return input_service.read_hardware()

        def done(state):
            self._populate_hardware(state)
            self._hardware_status = 'Аппаратные настройки считаны.'
            self.hardwareChanged.emit()
            self._status = self._hardware_status

        self._run_job('read_hardware', work, done,
                      'Чтение аппаратных настроек…')

    @Slot()
    def readHardwareSettings(self):
        self.readHardware()

    @Slot()
    def applyHardware(self):
        self._stop_tester()
        if self.busy:
            return
        before = self._hardware_state
        if before is None:
            return
        flags = {
            key: bool(self._hardware_flags.get(key, before.enabled(key)))
            for key in input_service.hardware_settings.FLAGS
            if before.supported(key)
        }
        sleep = int(self._hardware_sleep) if self._hardware_sleep_edit else None
        directory = self._backup_directory

        def work():
            return input_service.apply_hardware(before, flags, sleep, directory())

        def done(state):
            self._populate_hardware(state)
            self._hardware_status = 'Применено и проверено обратным чтением.'
            self.hardwareChanged.emit()
            self._status = self._hardware_status

        self._run_job('apply_hardware', work, done,
                      'Запись аппаратных настроек и проверка обратным чтением…')

    @Slot(str, bool)
    def setHardwareFlag(self, key, checked):
        state = self._hardware_state
        if state is None or key not in input_service.hardware_settings.FLAGS:
            return
        if not state.supported(key):
            return
        self._hardware_flags[key] = bool(checked)
        self.hardwareChanged.emit()

    @Slot(int)
    def setHardwareSleep(self, value):
        self._hardware_sleep = max(0, min(254, int(value)))
        self.hardwareChanged.emit()

    @Slot(bool)
    def setHardwareSleepEdit(self, enabled):
        self._hardware_sleep_edit = bool(enabled)
        self.hardwareChanged.emit()

    # -- vibration / motors --------------------------------------------------
    def _populate_motors(self, settings):
        self._motor_config = settings
        self._motor_gains = [int(v) for v in settings.gains]
        self._motor_enabled = [bool(v) for v in settings.enabled]
        triggers = []
        for values in settings.trigger_settings:
            first = int(values[0])
            source = (0, 1, 2, 255).index(first) if first in (0, 1, 2, 255) else -1
            fields = [int(v) for v in values[1:5]]
            triggers.append({'source': source, 'fields': fields,
                             'min': fields[0], 'max': fields[1],
                             'filter': fields[2], 'press': fields[3]})
        self._motor_triggers = triggers
        self.motorChanged.emit()

    @Property(bool, notify=snapshotChanged)
    def gpa6MotorReadAvailable(self):
        return self.gpa6Input and self.inputReadAvailable

    def _gpa6_access_ok(self):
        snapshot = self.state.snapshot
        access = (snapshot.info or {}).get('access') if snapshot else None
        return bool(access and access.enabled and not access.owner and not self._tester_active and not self._access_refreshing)

    @Property(bool, notify=motorChanged)
    def gpa6MotorWritable(self):
        return bool(self.state.snapshot_fresh and self._gpa6_motor and
                    self._gpa6_motor[0] == self.state.snapshot and
                    gpa6_vibration.editable(self.state.snapshot) and self._gpa6_access_ok())

    @Property(bool, notify=snapshotChanged)
    def gpa6TestAvailable(self):
        return bool(self.gpa6MotorReadAvailable and self._gpa6_access_ok())

    @Property(bool, notify=motorChanged)
    def gpa6MotorPending(self):
        return bool(self.gpa6MotorWritable and self._gpa6_motor_changes)

    @Property(bool, notify=motorChanged)
    def gpa6MotorWriteEnabled(self):
        return self._gpa6_motor_write_enabled

    @Slot(bool)
    def setGpa6MotorWriteEnabled(self, enabled):
        # Session-only explicit opt-in. Firmware 7.2 can switch profiles in
        # the narrow window between a host's final check and A4 commit.
        if self.busy or not self.gpa6MotorWritable:
            return
        self._gpa6_motor_write_enabled = bool(enabled)
        self.motorChanged.emit()

    @Property(str, notify=motorChanged)
    def gpa6MotorReason(self):
        if not self.gpa6MotorReadAvailable:
            return self._loc('GPA6: считайте актуальный снимок поддерживаемой прошивки.')
        if not gpa6_vibration.editable(self.state.snapshot):
            return self._loc('GPA6: только чтение. Для записи нужна подтверждённая кастомная прошивка и чистая LSTA.')
        if not self._gpa6_access_ok():
            return self._loc('GPA6: для изменений разрешите сторонний доступ и освободите устройство.')
        return self._loc('GPA6: кривые XMUL и режимы триггерной вибрации HAPT.')

    @Property('QVariantList', notify=motorChanged)
    def gpa6MotorRows(self):
        if not self._gpa6_motor or self._gpa6_motor[0] != self.state.snapshot or not self.state.snapshot_fresh:
            return []
        result = self._gpa6_motor[1]
        rows = []
        for i, curve in enumerate(result.mapping.motors):
            row = curve.view()
            row.update(self._gpa6_motor_changes.get(curve.tag, {}))
            row['editable'] = self.gpa6MotorWritable and curve.available
            row['changed'] = curve.tag in self._gpa6_motor_changes
            row['hapticMode'] = result.haptics[i][0] if result.haptics is not None else -1
            row['preset'] = result.haptics[i][1] if result.haptics and result.haptics[i][1] is not None else -1
            row['overrideMode'] = result.haptics[i][2] if result.haptics is not None else -1
            record = result.haptic_record
            names = ('Off', 'Program', 'Wave', 'Stream', 'Effect') if i < 2 else ('Off', 'Wave', 'Stream')
            def name(value):
                return names[value] if 0 <= value < len(names) else self._loc('Неизвестный режим') + f' ({value})'
            row['storedModeName'] = name(row['hapticMode']) if record else ''
            row['effectiveModeName'] = name(record.effective(i)) if record else ''
            row['hapticEditable'] = bool(i < 2 and self.gpa6MotorWritable and not self.gpa6MotorPending
                and not self.gpa6SourcePending and not self.gpa6HapticPending
                and gpa6_vibration.haptic_mode_editable(self.state.snapshot, result, i))
            rows.append(row)
        return rows

    @Property(bool, notify=motorChanged)
    def gpa6HapticPending(self):
        return bool(self._gpa6_hapt_draft and self._gpa6_hapt_draft[0] == self.state.snapshot
                    and self.state.snapshot_fresh)

    @Slot(int, int, result=bool)
    def selectGpa6HapticMode(self, side, mode):
        if self.busy or not self.gpa6MotorWritable or self.gpa6SourcePending or self.gpa6MotorPending or self.gpa6HapticPending:
            return False
        snapshot, before = self._gpa6_motor
        if mode not in (0, 2) or not gpa6_vibration.haptic_mode_editable(snapshot, before, side) or before.haptic_record.modes[side][0] == mode:
            return False
        self._gpa6_hapt_draft = (snapshot, side, mode)
        self.motorChanged.emit()
        return True

    @Slot()
    def cancelGpa6HapticMode(self):
        if not self.busy:
            self._gpa6_hapt_draft = None
            self.motorChanged.emit()

    @Slot()
    def applyGpa6HapticMode(self):
        if self.busy or not self.gpa6MotorWritable or not self.gpa6HapticPending:
            return
        snapshot, side, mode = self._gpa6_hapt_draft
        before = self._gpa6_motor[1]
        self._gpa6_hapt_draft = None
        self.motorChanged.emit()

        def done(written):
            if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                self.invalidate_snapshot()
                raise input_service.protocol.DeviceError('rgb_stale')
            self.state.apply_snapshot(written.snapshot)
            if self._gpa6_input and self._gpa6_input[0] == snapshot:
                self._gpa6_input = (written.snapshot, self._gpa6_input[1])
            if self._mapping_source == snapshot:
                self._mapping_source = written.snapshot
            if self._global_draft_source == snapshot:
                self._global_draft_source = written.snapshot
            if self._dbcf_draft and self._dbcf_draft[0] == snapshot:
                self._dbcf_draft = (written.snapshot, self._dbcf_draft[1])
            if self._rbcf_draft and self._rbcf_draft[0] == snapshot:
                self._rbcf_draft = (written.snapshot, self._rbcf_draft[1])
            self._gpa6_motor = (written.snapshot, written.result)
            self._status = self._loc('Режим триггера проверен в RAM. Прошивка сохраняет его через 30 секунд; Flash не проверена.')
            self.snapshotChanged.emit(); self.motorChanged.emit(); self.inputChanged.emit()
            self.mappingChanged.emit(); self.hardwareChanged.emit(); self.draftChanged.emit(); self.tilesChanged.emit()
            self._refresh_preview()

        self._run_job('write_gpa6_haptic_mode',
            lambda: gpa6_vibration.apply_haptic_mode(snapshot, before, side, mode, self._backup_dir),
            done, self._loc('Запись режима триггера с резервной копией…'))

    def _set_gpa6_motor_field(self, tag, field, value):
        if self.busy or not self.gpa6MotorWritable or self.gpa6SourcePending or self.gpa6HapticPending:
            return
        curve = next((row for row in self._gpa6_motor[1].mapping.motors if row.tag == tag), None)
        if curve is None or not curve.available or (field == 'enabled' and tag not in (8, 9)):
            return
        if field == 'saturation' and (not curve.can_saturate or not curve.saturation_min <= value <= 100):
            return
        original = curve.view()[field]
        edit = self._gpa6_motor_changes.setdefault(tag, {})
        if value == original:
            edit.pop(field, None)
            if not edit:
                self._gpa6_motor_changes.pop(tag, None)
        else:
            edit[field] = value
        self.motorChanged.emit()

    @Slot(int, int)
    def setGpa6MotorStrength(self, tag, value):
        if 0 <= value <= 100:
            self._set_gpa6_motor_field(tag, 'strength', value)

    @Slot(int, int)
    def setGpa6MotorSaturation(self, tag, value):
        self._set_gpa6_motor_field(tag, 'saturation', value)

    @Slot(int, bool)
    def setGpa6MotorEnabled(self, tag, enabled):
        self._set_gpa6_motor_field(tag, 'enabled', enabled)

    @Slot()
    def resetGpa6MotorDraft(self):
        if not self.busy:
            self._gpa6_motor_changes.clear()
            self._gpa6_hcfg_draft = None
            self._gpa6_hapt_draft = None
            self.motorChanged.emit()

    @Slot()
    def applyGpa6Motors(self):
        if self.busy or not self.gpa6MotorPending or self.gpa6SourcePending or self.gpa6HapticPending:
            return
        self._gpa6_motor_write_enabled = False
        self.motorChanged.emit()
        snapshot, before = self._gpa6_motor
        changes = {tag: dict(edit) for tag, edit in self._gpa6_motor_changes.items()}

        def done(written):
            self.state.apply_snapshot(written.snapshot)
            self._gpa6_input = None
            self._gpa6_axis_changes = {}
            self._gpa6_axis_write_section = ""
            self._gpa6_motor = (written.snapshot, written.result)
            self._gpa6_motor_changes = {}
            self._gpa6_hcfg_draft = None
            self._gpa6_hapt_draft = None
            self._gpa6_motor_write_enabled = False
            self._status = 'Кривые вибрации записаны и проверены. A7 запрошен; Flash не проверена.'
            self.snapshotChanged.emit()
            self.inputChanged.emit()
            self.motorChanged.emit()
            self.draftChanged.emit()
            self.tilesChanged.emit()
            self._refresh_preview()

        self._run_job('write_gpa6_motors',
                      lambda: gpa6_vibration.apply_motors(snapshot, before, changes, self._backup_dir),
                      done, 'Запись кривых вибрации с резервной копией и проверкой…')

    @Property(bool, notify=motorChanged)
    def gpa6SourceAvailable(self):
        return bool(self.state.snapshot_fresh and self._gpa6_motor and
                    self._gpa6_motor[0] == self.state.snapshot and
                    gpa6_vibration.hcfg_qualifies(self.state.snapshot) and
                    self._gpa6_motor[1].source is not None)

    @Property(int, notify=motorChanged)
    def gpa6SourcePolicy(self):
        if not self.gpa6SourceAvailable:
            return -1
        return self._gpa6_hcfg_draft if self._gpa6_hcfg_draft is not None else self._gpa6_motor[1].source.policy

    @Property(int, notify=motorChanged)
    def gpa6SourceStoredPolicy(self):
        return self._gpa6_motor[1].source.policy if self.gpa6SourceAvailable else -1

    @Property(bool, notify=motorChanged)
    def gpa6SourcePending(self):
        return bool(self.gpa6SourceAvailable and self._gpa6_hcfg_draft is not None)

    @Property(bool, notify=motorChanged)
    def gpa6SourceWritable(self):
        return bool(self.gpa6SourceAvailable and self.gpa6MotorWritable and not self._gpa6_motor_changes and not self.gpa6HapticPending)

    @Property(bool, notify=motorChanged)
    def gpa6FourTestAvailable(self):
        return bool(self.gpa6SourceAvailable and self.gpa6TestAvailable)

    @Slot(int)
    def setGpa6SourcePolicy(self, policy):
        if self.busy or not self.gpa6SourceWritable or not 0 <= policy <= 3:
            return
        self._gpa6_hcfg_draft = None if policy == self.gpa6SourceStoredPolicy else policy
        self.motorChanged.emit()

    @Slot()
    def resetGpa6SourceDraft(self):
        if self.busy:
            return
        self._gpa6_hcfg_draft = None
        self._gpa6_hapt_draft = None
        self.motorChanged.emit()

    @Slot()
    def applyGpa6Source(self):
        if self.busy or not self.gpa6SourceWritable or not self.gpa6SourcePending:
            return
        snapshot, before = self._gpa6_motor
        policy = self._gpa6_hcfg_draft
        self._gpa6_motor_write_enabled = False
        self.motorChanged.emit()

        def done(written):
            self.state.apply_snapshot(written.snapshot)
            # HCFG has independent storage; A1 and XMUL digest verified unchanged.
            # Preserve unrelated drafts on the exact same scoped snapshot.
            if self._gpa6_input and self._gpa6_input[0] == snapshot:
                self._gpa6_input = (written.snapshot, self._gpa6_input[1])
            if self._mapping_source == snapshot:
                self._mapping_source = written.snapshot
            if self._global_draft_source == snapshot:
                self._global_draft_source = written.snapshot
            self._gpa6_motor = (written.snapshot, written.result)
            self._gpa6_hcfg_draft = None
            self._gpa6_hapt_draft = None
            self._status = self._loc('Источник вибрации сохранён прошивкой; активный профиль проверен. Flash отдельно не проверена.')
            self.snapshotChanged.emit(); self.motorChanged.emit(); self.inputChanged.emit(); self.mappingChanged.emit(); self.hardwareChanged.emit(); self.draftChanged.emit(); self.tilesChanged.emit()
            self._refresh_preview()

        self._run_job('write_gpa6_hcfg', lambda: gpa6_vibration.apply_source(snapshot, before, policy, self._backup_dir),
                      done, self._loc('Запись источника вибрации с резервной копией…'))

    @Slot()
    def testGpa6Vibration(self):
        if self.busy or not self.gpa6TestAvailable or self.gpa6SourcePending or self.gpa6HapticPending:
            return
        try:
            blocked = input_service.backend.active('padctl') or input_service.backend.steam_running()
        except Exception:
            blocked = True  # unknown ownership is not permission to rumble
        if blocked:
            self._set_status(model.ERROR_MESSAGES['motor_hint'], model.ERROR_MESSAGES['motor_hint'])
            return
        snapshot = self.state.snapshot
        four = self.gpa6FourTestAvailable
        levels = tuple(self._rumble_levels if four else self._rumble_levels[:2])
        before = self._gpa6_motor[1] if four else None

        def done(_result):
            self._status = self._loc('Команда четырёх каналов отправлена, нулевой сигнал отправлен; фактическое движение не проверено.') if four else 'Команда L/R отправлена и остановлена; фактическое движение не проверено.'

        self._run_job('test_gpa6_vibration', lambda: gpa6_vibration.pulse_four(snapshot, before, *levels) if four else gpa6_vibration.pulse(snapshot, *levels),
                      done, self._loc('Короткий тест четырёх каналов…') if four else 'Короткий тест игрового отклика L/R…')

    @Slot()
    def readMotors(self):
        if self.gpa6Input:
            if self.busy or not self.gpa6MotorReadAvailable:
                return
            snapshot = self.state.snapshot
            self._gpa6_motor = None
            self._gpa6_motor_changes.clear()
            self._gpa6_hcfg_draft = None
            self._gpa6_hapt_draft = None
            self._gpa6_motor_write_enabled = False
            self.motorChanged.emit()

            def done(result):
                if not self.state.snapshot_fresh or self.state.snapshot != snapshot:
                    raise input_service.protocol.DeviceError('rgb_stale')
                self._gpa6_motor = (snapshot, result)
                self._status = 'Кривые вибрации XMUL считаны.'
                self.motorChanged.emit()

            self._run_job('read_gpa6_motors', lambda: gpa6_vibration.read_motors(snapshot),
                          done, 'Чтение кривых вибрации XMUL…')
            return
        if self.state.snapshot is not None and not self.betaReadAvailable:
            self._set_status(self.betaReason, self.betaReason)
            return
        directory = self._backup_directory

        def work():
            return input_service.read_motors()

        def done(settings):
            input_service.backup_motors(settings, directory())
            self._populate_motors(settings)
            self._motor_status = (
                f'Параметры активного профиля · {settings.profile % 4 + 1}')
            self.motorChanged.emit()
            self._status = 'Параметры моторов считаны.'

        self._run_job('read_motors', work, done,
                      'Чтение параметров моторов…')

    @Slot()
    def readMotorSettings(self):
        self.readMotors()

    @Slot()
    def applyMotors(self):
        if self.gpa6Input:
            self.applyGpa6Motors()
            return
        self._stop_tester()
        if self.busy:
            return
        before = self._motor_config
        if before is None:
            return
        try:
            triggers = []
            for trigger in self._motor_triggers:
                selected = int(trigger.get('source', -1))
                if selected < 0 or selected >= 4:
                    raise input_service.protocol.DeviceError('motor_format')
                fields = [int(v) for v in trigger.get('fields', [])]
                if len(fields) != 4:
                    raise input_service.protocol.DeviceError('motor_format')
                triggers.append(((0, 1, 2, 255)[selected], *fields))
            after = before.changed(
                tuple(round(v) for v in self._motor_gains),
                tuple(bool(v) for v in self._motor_enabled),
                triggers)
        except Exception as error:
            text = model.describe_error(error)
            self._set_status(f'Ошибка: {text}', text)
            return
        directory = self._backup_directory

        def work():
            return input_service.apply_motors(before, after, directory())

        def done(settings):
            self._rebase_input_profiles(settings)
            self._populate_motors(settings)
            self._motor_status = 'Настройки моторов применены и считаны обратно.'
            self.motorChanged.emit()
            self._status = self._motor_status

        self._run_job('apply_motors', work, done,
                      'Запись настроек моторов и проверка обратным чтением…')

    @Slot()
    def applyMotorSettings(self):
        self.applyMotors()

    @Slot(int, int)
    def setMotorGain(self, index, value):
        if not 0 <= index <= 3:
            return
        self._motor_gains[index] = max(0, min(100, int(value)))
        self.motorChanged.emit()

    @Slot(int, bool)
    def setMotorEnabled(self, index, value):
        if not 0 <= index <= 1:
            return
        self._motor_enabled[index] = bool(value)
        self.motorChanged.emit()

    @Slot(int, str, int)
    def setMotorTrigger(self, index, field, value):
        if not 0 <= index <= 1:
            return
        trigger = self._motor_triggers[index]
        value = int(value)
        if field == 'source':
            if -1 <= value <= 3:
                trigger['source'] = value
        elif field in ('min', 'max', 'filter', 'press'):
            pos = ('min', 'max', 'filter', 'press').index(field)
            value = max(0, min(255, value))
            trigger['fields'][pos] = value
            trigger[field] = value
        else:
            return
        self.motorChanged.emit()

    @Slot()
    def linkTriggerEffects(self):
        if self._motor_config is None:
            return
        self._motor_enabled = [True, True]
        for index, trigger in enumerate(self._motor_triggers):
            trigger['source'] = index + 1
            fields = [0, 255, 1, 1]
            trigger['fields'] = fields
            trigger['min'], trigger['max'] = 0, 255
            trigger['filter'], trigger['press'] = 1, 1
        self.motorChanged.emit()

    @Slot(int, int)
    def setRumbleLevel(self, index, value):
        if not 0 <= index <= 3:
            return
        self._rumble_levels[index] = max(0, min(100, int(value)))
        self.motorChanged.emit()

    @Slot()
    def testGripMotors(self):
        if self.gpa6Input:
            self.testGpa6Vibration()
            return
        self._stop_tester()
        levels = tuple(round(v * 2.55) for v in self._rumble_levels[:2])

        def done(result):
            self._status = 'Тестовый импульс моторов отправлен.'

        self._run_job('test_grip_motors',
                      lambda: input_service.rumble(*levels), done,
                      'Тестовый импульс моторов…')

    @Slot()
    def testAllMotors(self):
        if self.gpa6Input:
            self._set_status('GPA6: независимая проверка четырёх моторов пока не поддерживается.')
            return
        self._stop_tester()
        if self.busy:
            return
        try:
            blocked = (input_service.backend.active('padctl') or
                       input_service.backend.steam_running())
        except Exception:
            blocked = False
        if blocked:
            text = model.ERROR_MESSAGES['motor_hint']
            self._set_status(text, text)
            return
        levels = tuple(round(v * 2.55) for v in self._rumble_levels)

        def done(result):
            self._status = 'Тестовый импульс четырёх моторов отправлен.'

        self._run_job('test_all_motors',
                      lambda: input_service.test_motors(*levels), done,
                      'Тестовый импульс четырёх моторов…')
