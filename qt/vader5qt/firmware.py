"""Detachable firmware page controller for Vader5 Control (Qt Quick/QML).

The controller integrates the local command line tool
``flydigi-vader-5-pro-flasher`` as an external process.  It never bundles,
downloads or searches ``PATH`` for the flasher: the user explicitly picks a
local executable and a local image.

Safety boundaries
-----------------
* Read-only operations (``inspect``, ``verify`` and ``flash --dry-run``) are
  started asynchronously through ``QProcess`` with an argument list.  No shell
  is involved, so paths are never interpreted by ``sh``/``cmd``.
* Real flashing is never performed by the application in the background.  It
  is started only by an explicit ``startFlash()`` command after both ``verify``
  and ``flash --dry-run`` succeeded for the exact selected binary/image/target.
  The command is opened in a visible interactive terminal (or a new Windows
  console) where the CLI itself performs its native typed confirmation.  On
  Linux ``main`` is wrapped with ``sudo --`` inside that terminal.
* Links-only mode disables all local process launching and exposes the
  upstream GitHub links instead.

PySide6 is the primary Qt binding.  A PyQt6 fallback exists only so the
offline tests can run in environments where PySide6 is not installed.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import secrets
import re
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import threading
import tempfile
import time

from . import native_flasher as native
from . import portable_appimage, device_lock

try:
    from PySide6.QtCore import (Property, QObject, QTimer, QUrl, QProcess,
                                Signal)
    from PySide6.QtCore import Slot
except ImportError:  # pragma: no cover - exercised only without PySide6
    from PyQt6.QtCore import (QObject, QProcess, QTimer, QUrl,
                              pyqtProperty as Property,
                              pyqtSignal as Signal, pyqtSlot as Slot)


PROJECT_URL = 'https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher'
RELEASES_URL = PROJECT_URL + '/releases/latest'
README_URL = PROJECT_URL + '#readme'
FIRMWARE_URL = 'https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw'

TARGETS = ('main', 'rf', 'dongle')
ACTIONS = ('inspect', 'verify', 'dry-run', 'flash')
ACTION_LABELS = {
    'inspect': 'inspect',
    'verify': 'verify',
    'dry-run': 'dry run',
    'flash': 'прошивка',
}

BINARY_STEM = 'flydigi-vader-5-pro-flasher'
MAX_IMAGE_SIZE = 1024 * 1024
MAX_BINARY_SIZE = 256 * 1024 * 1024
MAX_JOURNAL_ENTRIES = 100
MAX_JOURNAL_TEXT = 20000
MAX_LIVE_OUTPUT = 200000

# Terminal emulators known to accept the program and its arguments directly.
# The argument list is passed to Popen without a shell.
LINUX_TERMINALS = (
    ('x-terminal-emulator', ('-e',)),
    ('gnome-terminal', ('--',)),
    ('konsole', ('-e',)),
    ('ghostty', ('--gtk-single-instance=false', '-e')),
    ('xfce4-terminal', ('-x',)),
    ('mate-terminal', ('-x',)),
    ('kitty', ()),
    ('foot', ()),
    ('alacritty', ('-e',)),
    ('wezterm', ('start', '--')),
    ('xterm', ('-e',)),
)


class FirmwareError(RuntimeError):
    """User-facing validation or launch error (Russian message)."""


@dataclass(frozen=True)
class FlashLaunch:
    """Prepared detached launch.  ``argv`` is always an argument list."""
    argv: tuple
    new_console: bool
    platform: str
    uses_sudo: bool
    command_start: int = 0


def _platform_name():
    return sys.platform


def _which(name):
    return shutil.which(name)


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _byte_value(data):
    """Convert QByteArray/bytes from either Qt binding to bytes."""
    if data is None:
        return b''
    if isinstance(data, bytes):
        return data
    if isinstance(data, bytearray):
        return bytes(data)
    inner = getattr(data, 'data', None)
    if callable(inner):
        value = inner()
        if isinstance(value, (bytes, bytearray)):
            return bytes(value)
    return bytes(data)


def _resolve_local(path):
    if not isinstance(path, str) or not path.strip():
        raise FirmwareError('Путь к локальному файлу не указан.')
    text = path.strip()
    if '\x00' in text:
        raise FirmwareError('Некорректный путь к файлу.')
    if text.startswith('file:'):
        local = QUrl(text).toLocalFile()
        if not local:
            raise FirmwareError('Некорректная ссылка на локальный файл.')
        text = local
    expanded = os.path.abspath(os.path.expanduser(text))
    try:
        expanded = str(Path(expanded).resolve(strict=True))
        info = os.stat(expanded)
    except (OSError,ValueError,RuntimeError) as error:
        raise FirmwareError(f'Файл недоступен: {error}') from error
    if not stat.S_ISREG(info.st_mode):
        raise FirmwareError('Нужен обычный локальный файл, а не каталог или устройство.')
    return expanded, info


def validate_binary(path, platform_name=None):
    """Validate and fingerprint an explicitly selected local flasher binary."""
    platform_name = platform_name or _platform_name()
    resolved, info = _resolve_local(path)
    name = os.path.basename(resolved)
    lower = name.lower()
    is_windows = platform_name.startswith('win')
    if is_windows:
        if not lower.endswith('.exe'):
            raise FirmwareError('На Windows бинарник прошивальщика должен быть .exe.')
        base = lower[:-4]
    else:
        base = lower
    allowed = base == BINARY_STEM or (
        base.startswith(BINARY_STEM) and base[len(BINARY_STEM)] in ('_', '-', '.'))
    if not allowed:
        raise FirmwareError(
            f'Имя бинарника должно начинаться с «{BINARY_STEM}» '
            '(официальный локальный CLI).')
    if info.st_size <= 0:
        raise FirmwareError('Выбранный бинарник пуст.')
    if info.st_size > MAX_BINARY_SIZE:
        raise FirmwareError('Выбранный бинарник слишком большой.')
    if not is_windows:
        if not (info.st_mode & 0o111):
            raise FirmwareError('Бинарник не является исполняемым файлом (нужен chmod +x).')
        if not os.access(resolved, os.X_OK):
            raise FirmwareError('Нет прав на выполнение выбранного бинарника.')
    return {
        'path': resolved,
        'name': name,
        'size': info.st_size,
        'sha256': _sha256_file(resolved),
    }


def validate_image(path):
    """Validate and fingerprint an explicitly selected local firmware image."""
    resolved, info = _resolve_local(path)
    if info.st_size <= 0:
        raise FirmwareError('Выбранный образ прошивки пуст.')
    if info.st_size > MAX_IMAGE_SIZE:
        raise FirmwareError(
            f'Образ слишком большой для F5 (допустимо до {MAX_IMAGE_SIZE} байт).')
    return {
        'path': resolved,
        'name': os.path.basename(resolved),
        'size': info.st_size,
        'sha256': _sha256_file(resolved),
    }


def build_cli_args(action, target='', image_path=''):
    """Build the flasher argument list (no shell, no extra flags)."""
    if action not in ACTIONS:
        raise FirmwareError(f'Неизвестное действие: {action!r}.')
    if action == 'inspect':
        return ['inspect']
    if target not in TARGETS:
        raise FirmwareError('Цель должна быть main, rf или dongle.')
    if not isinstance(image_path, str) or not image_path or '\x00' in image_path:
        raise FirmwareError('Не указан локальный образ прошивки.')
    if action == 'verify':
        return ['verify', target, image_path]
    if action == 'dry-run':
        return ['flash', '--dry-run', target, image_path]
    return ['flash', target, image_path]


def format_command(argv, platform_name=None):
    """Human-readable command for the journal only; never executed."""
    platform_name = platform_name or _platform_name()
    args = [str(item) for item in argv]
    if platform_name.startswith('win'):
        return subprocess.list2cmdline(args)
    return shlex.join(args)


def build_flash_command(binary_path, target, image_path, *,
                        platform_name=None, which=None):
    """Return (argv, uses_sudo) for the real flash process inside a terminal."""
    platform_name = platform_name or _platform_name()
    which = which or _which
    args = build_cli_args('flash', target, image_path)
    uses_sudo = platform_name.startswith('linux') and target == 'main'
    if uses_sudo:
        sudo_path = which('sudo')
        if not sudo_path:
            raise FirmwareError(
                'Для прошивки Main на Linux нужен sudo, но утилита sudo не найдена.')
        return [sudo_path, '--', binary_path, *args], True
    return [binary_path, *args], False


def find_linux_terminal(which=None):
    """Pick an installed visible terminal emulator without a shell."""
    which = which or _which
    for name, prefix in LINUX_TERMINALS:
        executable = which(name)
        if executable:
            return [executable, *prefix]
    return None


def prepare_flash_launch(binary_path, target, image_path, *,
                         platform_name=None, which=None):
    platform_name = platform_name or _platform_name()
    which = which or _which
    command, uses_sudo = build_flash_command(
        binary_path, target, image_path,
        platform_name=platform_name, which=which)
    if platform_name.startswith('win'):
        return FlashLaunch(tuple(command), True, platform_name, uses_sudo)
    if platform_name.startswith('linux'):
        terminal = find_linux_terminal(which=which)
        if not terminal:
            raise FirmwareError(
                'Не найден видимый эмулятор терминала '
                '(x-terminal-emulator, gnome-terminal, konsole, xfce4-terminal, '
                'xterm и др.). Прошивка не запущена.')
        return FlashLaunch(tuple(terminal + command), False, platform_name, uses_sudo, len(terminal))
    raise FirmwareError('Поддерживаются только Linux и Windows.')


def _spawn_detached(argv, new_console):
    """Start the visible terminal/console detached, without a shell."""
    args = [str(item) for item in argv]
    if not args:
        raise FirmwareError('Пустая команда запуска терминала.')
    kwargs = {
        'shell': False,
        'stdin': None,
        'stdout': None,
        'stderr': None,
    }
    if _platform_name().startswith('win'):
        flags = getattr(subprocess, 'CREATE_NEW_CONSOLE', 0x00000010)
        kwargs['creationflags'] = flags if new_console else 0
    else:
        kwargs['start_new_session'] = True
    process = subprocess.Popen(args, **kwargs)

    # Reap the child when the terminal closes; this performs no I/O or writes.
    def reap():
        try:
            process.wait()
        except Exception:
            pass

    try:
        threading.Thread(target=reap, name='vader5-flasher-reap', daemon=True).start()
    except RuntimeError:
        # Popen succeeded. Never signal a launch failure after this point.
        pass
    return process.pid


class FirmwareController(QObject):
    """QObject exposed to QML as ``firmware``.

    All process work is explicit.  Construction performs no file access,
    process launch or device query.
    """
    stateChanged = Signal()
    selectionChanged = Signal()
    journalChanged = Signal()
    outputChanged = Signal()
    nativePlanChanged = Signal()
    nativeTerminalFinished = Signal(str,int)
    loaderPrepared = Signal(object)
    backupLoaderPrepared = Signal(object)
    compatibleSourcePrepared = Signal(object)
    loaderRetrying = Signal(int,int)
    siBackupChanged = Signal()

    def __init__(self, parent=None, *, terminal_state_dir=None):
        super().__init__(parent)
        config = (os.environ.get('LOCALAPPDATA') if os.name == 'nt' else os.environ.get('XDG_CONFIG_HOME'))
        fallback = 'AppData/Local' if os.name == 'nt' else '.config'
        self._terminal_dir = (Path(terminal_state_dir) if terminal_state_dir is not None else
                              Path(config or Path.home() / fallback) / 'vader5-control' / 'active-terminal')
        self._bridge = None
        self._external = False
        self._binary = None
        self._native_files = {}
        self._compatible_requested=False
        self._compatible_source=None
        self._compatible_loading=False
        self._compatible_status=''
        self.compatibleSourcePrepared.connect(self._finish_compatible_source)

        self._loader_cache = self._terminal_dir.parent / "si-tools"
        self._loader_preparing = False
        self.loaderPrepared.connect(self._finish_loader_preparation)
        self.backupLoaderPrepared.connect(self._finish_backup_loader)
        self._backup_loader = None
        self._backup_loading = False
        self._loader_cancel = None
        self._loader_retry_attempt = 0
        self._loader_retry_total = 3
        self.loaderRetrying.connect(self._loader_retry_progress)
        self._si_backup_pending = None
        self._si_backup_status = ''
        self._si_backup_output = ''
        self._si_backup_log = ''
        self._si_backup_name = 'SI-backup-'+secrets.token_hex(5)+'.bin'
        self.stateChanged.connect(self.siBackupChanged.emit)
        self.nativePlanChanged.connect(self.siBackupChanged.emit)
        self._admin_restart_callback = None
        self._admin_restarting = False
        self._admin_restart_status = ''
        self._native_identity = None
        self._native_inspected_at = 0.0
        self._native_dry = None
        self._native_chain = []
        self._native_stage = None
        self._native_completed = {}
        self._native_verified_hashes = set()
        self._native_pending_flash = None
        self._native_pending_backup = None
        self._si_prewrite_result = ''
        self._native_retry_identity = None
        self._native_retry_new_port = False
        self._native_retry_check = False
        self._si_postwrite_result = ''
        self._native_postflight = None
        self._native_uncertain = False
        self._native_message = ''
        self._native_staging = None
        self._external_output = ''
        self._native_fresh_timer = QTimer(self)
        self._native_fresh_timer.setSingleShot(True)
        self._native_fresh_timer.timeout.connect(self.nativePlanChanged.emit)
        self.stateChanged.connect(self.nativePlanChanged.emit)
        self.selectionChanged.connect(self._native_selection_changed)
        # Auto-select only the exactly pinned, locally installed artifact.
        candidate = native.bundled_binary_path(_platform_name())
        if candidate.is_file():
            try:
                binary = validate_binary(str(candidate), _platform_name())
                if native.binary_pinned(binary, _platform_name()):
                    self._binary = binary
            except FirmwareError:
                pass
        self._image = None
        self._target = 'main'
        self._links_only = False
        self._busy = False
        self._operation = ''
        self._status = ('Прошивка: выберите доверенный локальный бинарник '
                        'flydigi-vader-5-pro-flasher и локальный образ .bin.')
        self._error = ''
        self._preflight_error = ''
        self._verify_key = None
        self._dry_key = None
        self._active_action = ''
        self._active_key = None
        self._active_command = []
        self._live_output = ''
        self._last_output = ''
        self._last_exit_code = -1
        self._last_action = ''
        self._journal = []
        self._process = None
        self._process_rgb_lock = None
        self._cancel_requested = False
        self._timed_out = False
        self._start_error = ''
        self._timeout = QTimer(self)
        self._timeout.setSingleShot(True)
        self._timeout.timeout.connect(self._on_timeout)
        self._external_timer = QTimer(self)
        self._external_timer.setInterval(500)
        self._external_timer.timeout.connect(self._poll_external)
        if self._terminal_dir.exists():
            self._external = self._busy = True
            self._operation = 'external'
            self._status = 'Внешняя операция ещё не подтверждена. Настройки заблокированы.'
            self._external_timer.start()
            self._poll_external()

    def _native_selection_changed(self):
        self._admin_restart_status=''
        self._compatible_requested=False;self._compatible_source=None;self._compatible_status=''
        self._native_identity = None
        self._native_dry = None
        self._native_completed.clear()
        self._native_verified_hashes.clear()
        self._native_message = 'Повторно выполните inspect.'
        self.nativePlanChanged.emit()

    def _native_fresh_identity(self):
        if self._native_identity is None or time.monotonic() - self._native_inspected_at > native.FRESH_SECONDS:
            return None
        return self._native_identity

    def _compatible_context(self,identity):
        target=self._native_files.get('si-target')
        return bool(target and target.sha256 in (native.FACTORY_SI3605_HASH,native.FACTORY_SI3518_HASH)
                    and identity and identity.kind=='rf' and identity.main=='7.1.5.4'
                    and identity.si=='3.6.0.5' and identity.version=='1.0.4.8'
                    and not self._native_uncertain and not self._native_postflight
                    and (self._native_completed.get('si') or (None,None,None))[2]!='done')

    def _native_plan(self,identity):
        return native.make_plan(self._native_files,identity,self._native_completed,
                                compatible_restore=bool(self._compatible_requested and self._compatible_source and self._compatible_context(identity)))

    @Slot(bool)
    def setCompatibleSI(self,enabled):
        if self._busy or self._external or self._pad_busy() or self._loader_preparing or self._backup_loading or self._compatible_loading or self._native_postflight:
            return
        if not enabled:
            self._compatible_requested=False;self._compatible_source=None;self._compatible_status=''
            self._native_dry=None;self.nativePlanChanged.emit();return
        if not self._compatible_context(self._native_fresh_identity()):return
        self._compatible_requested=True;self._compatible_source=None;self._native_dry=None
        self._native_completed.pop('si',None)
        target=self._native_files['si-target']
        if target.sha256==native.FACTORY_SI3605_HASH:
            try:
                self._compatible_source=native.classify_compatible_reference(target.path)
                self._compatible_status='Заводской эталон SI 3.6.0.5 проверен.'
            except (OSError,native.PlanError) as error:
                self._compatible_requested=False
                self._compatible_status='Не удалось подготовить заводской эталон SI: '+str(error)
            self.nativePlanChanged.emit();return
        self._compatible_loading=True;self._compatible_status='Загрузка заводского эталона SI 3.6.0.5…'
        cancel=threading.Event();self._loader_cancel=cancel;self._loader_retry_attempt=0
        self.nativePlanChanged.emit()
        def work():
            try:
                from . import firmware_catalog as catalog
                asset=catalog.factory_si_mirror()
                read=catalog.retry_read(catalog.fetch,cancel,self.loaderRetrying.emit)
                download=catalog.download(asset,self._terminal_dir.parent/'firmware-source-reference',read)
                catalog._check_cancel(cancel)
                result=native.classify_compatible_reference(download['path'])
                self.compatibleSourcePrepared.emit(result)
            except Exception as error:self.compatibleSourcePrepared.emit(str(error))
        threading.Thread(target=work,daemon=True).start()

    @Slot(object)
    def _finish_compatible_source(self,result):
        cancelled=bool(self._loader_cancel and self._loader_cancel.is_set())
        self._loader_cancel=None;self._loader_retry_attempt=0;self._compatible_loading=False
        if not cancelled and isinstance(result,native.FirmwareFile) and self._compatible_requested:
            self._compatible_source=result;self._compatible_status='Заводской эталон SI 3.6.0.5 проверен.'
        else:
            self._compatible_requested=False;self._compatible_source=None
            self._compatible_status='Загрузка заводского эталона SI отменена.' if cancelled else 'Не удалось подготовить заводской эталон SI: '+str(result)
        self._native_dry=None;self.nativePlanChanged.emit()

    @Property('QVariantMap', notify=nativePlanChanged)
    def nativePlan(self):
        identity = self._native_fresh_identity()
        stages, missing, warnings = self._native_plan(identity)
        if identity and identity.kind == 'dongle' and self._native_completed:
            # Show prior verified stages even after changing attachments.
            old = []
            for chip in ('rf','si','main'):
                role = 'si-target' if chip == 'si' else chip
                f = self._native_files.get(role)
                if f and chip in self._native_completed and not any(s['chip']==chip for s in stages):
                    old.append({'chip':chip,'current':f.version,'target':f.version,'status':self._native_completed[chip][2],
                                'path':f.path,'required':True,'reason':'Previous wired inspect or native completion; SI match means reported version only'})
            stages = old + stages
        warnings=[w for w in warnings if w!='SI: isolated USB bus on Linux; Windows hardware not yet tested. No automatic retry.']
        stage = native.next_stage(stages)
        pinned = native.binary_pinned(self._binary,_platform_name())
        supported = native.platform_supported(_platform_name())
        busy = self._busy or self._pad_busy() or bool(self._native_chain) or self._loader_preparing or self._backup_loading or self._compatible_loading or self._admin_restarting
        can_inspect = bool(pinned and supported and not busy and not self._links_only)
        ready = bool(stage and not missing and not any(s["status"]=="blocked" for s in stages)
                     and not self._native_uncertain and not self._native_postflight
                     and (not self._compatible_requested or (self._compatible_source is not None and self._compatible_context(identity))))
        dry = bool(ready and self._native_dry == self._native_key(identity,stage))
        warning = '' if supported else 'Встроенный native Go CLI доступен только для Linux/Windows x86-64.'
        first_unfinished = next((s for s in stages if s['status'] not in ('matched','done')), None)
        si_context = bool(supported and 'si-target' in self._native_files and first_unfinished
                          and first_unfinished['chip']=='si' and first_unfinished['status']!='blocked')
        si_notice = ('Переход 3.5.1.7/3.5.1.8 → 3.6.0.5 на Windows пока не проверен.'
                     if _platform_name().startswith('win') else
                     'Если контроллер не переходит в режим прошивки, попробуйте другой USB-порт.')
        si_confirmation = ('Переход 3.5.1.7/3.5.1.8 → 3.6.0.5 на Windows пока не проверен.'
                           if _platform_name().startswith('win') else
                           'Для SI требуется sudo и свободная USB-шина. Если контроллер не переходит в режим прошивки, попробуйте другой USB-порт.')
        admin_needed=bool(_platform_name().startswith('win') and not self._windows_si_admin() and
                          (si_context or self._native_message==self._si_admin_message()))
        if self._native_uncertain and not (self._si_prewrite_result or self._si_postwrite_result):
            warnings.append('Предыдущая операция завершилась неоднозначно. Не повторяйте запись вслепую; inspect и новая осознанная группировка обязательны.')
        if self._native_postflight:
            warnings.append('После терминала требуется повторный inspect до следующего этапа.')
        return {'files':[dict(self._native_files[r].view(),verified=(self._native_files[r].family!='custom-local' or self._native_files[r].sha256 in self._native_verified_hashes))
                         for r in native.ROLE_ORDER if r in self._native_files],
                'stages':stages,'missing':missing,'warnings':warnings,
                'ready':ready,'inspected':identity is not None,'binaryPinned':pinned,
                'platformSupported':supported,'platformWarning':warning,
                'siNotice':si_notice if si_context and not admin_needed else '', 'siConfirmationNotice':si_confirmation,
                'siAdminNeeded':admin_needed,'adminRestartAvailable':self._admin_restart_callback is not None,
                'retryStep':bool(self._native_retry_identity), 'uncertain':self._native_uncertain,
                'adminRestartStatus':self._admin_restart_status,'siPrewriteResult':self._si_prewrite_result,'siPostwriteResult':self._si_postwrite_result,
                'compatibleEligible':self._compatible_context(identity),'compatibleEnabled':self._compatible_requested,
                'compatibleLoading':self._compatible_loading,'compatibleStatus':self._compatible_status,
                'compatibleReady':bool(self._compatible_source),'compatibleSource':self._compatible_source.name if self._compatible_source else '',
                'nextChip':stage['chip'] if stage else '',
                'dryRunReady':dry,'canInspect':can_inspect,
                'canDryRun':bool(can_inspect and ready),'canFlash':bool(can_inspect and dry and not (admin_needed and stage and stage['chip']=='si')),
                'busy':busy,'message':self._native_message,
                'selectionLocked':bool(self._native_postflight) or self._loader_preparing or self._backup_loading or self._compatible_loading,
                'loaderPreparing':self._loader_preparing,
                'loaderRetryAttempt':self._loader_retry_attempt if self._loader_preparing or self._compatible_loading else 0,
                'loaderRetryTotal':self._loader_retry_total,
                'loaderCancelling':bool((self._loader_preparing or self._compatible_loading) and self._loader_cancel and self._loader_cancel.is_set()),
                'loaderReady': 'loader' in self._native_files,
                'device':({'location':identity.location,'kind':identity.kind,'main':identity.main,
                           'si':identity.si,'version':identity.version,'crc':identity.crc} if identity else {})}

    def _native_key(self, identity, stage):
        if not identity or not stage or not self._binary:
            return None
        return (self._binary['sha256'],identity.key(),stage['chip'],
                tuple((r,f.sha256,f.path) for r,f in sorted(self._native_files.items())),
                (self._compatible_source.sha256,self._compatible_source.path) if self._compatible_requested and self._compatible_source else None)

    def _native_reset(self, *, files=False):
        self._native_retry_identity=None
        self._native_retry_new_port=False
        self._native_retry_check=False
        self._si_prewrite_result=''
        self._si_postwrite_result=''
        self._admin_restart_status=''
        self._compatible_requested=False;self._compatible_source=None;self._compatible_status=''
        self._native_identity = None
        self._native_dry = None
        self._native_stage = None
        self._native_chain = []
        self._native_completed.clear()
        self._native_verified_hashes.clear()
        self._native_postflight = None
        if files:
            self._native_uncertain = False

    @Slot('QVariantList')
    def addFirmwareFiles(self, paths):
        if self._busy or self._pad_busy() or self._loader_preparing or self._compatible_loading or self._links_only or self._native_postflight:
            return
        try:
            files = native.group_files(self._native_files,[self.localPath(p) for p in paths])
            files.pop("si-source",None)
            if "loader" in files:
                loader=files.pop("loader")
                if loader.path!=str((self._loader_cache/"br23loader.bin").resolve()):
                    with open(loader.path,"rb") as stream:
                        native.cache_loader(stream.read(native.LOADER_SIZE+1),self._loader_cache)
            if "si-target" in files:
                loader=native.cached_loader(self._loader_cache)
                if loader is not None: files["loader"]=loader
            self._native_files=files
        except (native.PlanError,FirmwareError,TypeError,OSError) as error:
            self._native_message = str(error)
            self._set_status(str(error),str(error))
            return
        self._native_reset()
        self._native_message = 'Файлы распознаны по SHA-256. Выполните inspect.'
        self.nativePlanChanged.emit()

    @Slot(str)
    def removeFirmwareFile(self,path):
        if self._busy or self._pad_busy() or self._loader_preparing or self._compatible_loading or self._native_postflight:
            return
        try:
            local=Path(self.localPath(path))
            if not local.is_absolute():return
            target=os.path.normcase(str(local.resolve(strict=False)))
        except (OSError,ValueError,RuntimeError,TypeError,FirmwareError):
            return
        roles=[]
        for r,f in self._native_files.items():
            try:
                if os.path.normcase(str(Path(f.path).resolve(strict=False)))==target:roles.append(r)
            except (OSError,ValueError,RuntimeError):
                pass
        if not roles:return
        for role in roles:
            del self._native_files[role]
        if "si-target" not in self._native_files:
            self._native_files.pop("loader",None)
        self._native_reset()
        self.nativePlanChanged.emit()

    @Slot()
    def clearFirmwareFiles(self):
        if self._busy or self._pad_busy() or self._loader_preparing or self._compatible_loading or self._native_postflight:
            return
        self._native_files.clear()
        self._native_reset(files=True)
        self._native_message = ''
        self.nativePlanChanged.emit()

    @Slot(int,int)
    def _loader_retry_progress(self,attempt,total):
        if self._loader_cancel is not None and not self._loader_cancel.is_set():
            self._loader_retry_attempt=attempt;self._loader_retry_total=total
            self.nativePlanChanged.emit();self.siBackupChanged.emit()

    @Slot()
    def cancelSILoader(self):
        if self._loader_cancel is not None and (self._loader_preparing or self._backup_loading or self._compatible_loading):
            self._loader_cancel.set();self._loader_retry_attempt=0
            self.nativePlanChanged.emit();self.siBackupChanged.emit()

    @Slot()
    def prepareSILoader(self):
        if self._busy or self._pad_busy() or self._loader_preparing or self._backup_loading or self._compatible_loading or self._native_postflight or self._links_only:
            return
        if "si-target" not in self._native_files:
            return
        self._loader_preparing=True
        cancel=threading.Event();self._loader_cancel=cancel;self._loader_retry_attempt=0
        self._native_message="Подготовка служебного компонента SI…"
        self.nativePlanChanged.emit()
        def work():
            try:
                result=native.cached_loader(self._loader_cache) or native.download_loader(self._loader_cache,cancel=cancel,progress=self.loaderRetrying.emit)
                self.loaderPrepared.emit(result)
            except Exception as error:
                self.loaderPrepared.emit(str(error))
        threading.Thread(target=work,daemon=True).start()

    @Slot(object)
    def _finish_loader_preparation(self,result):
        cancelled=bool(self._loader_cancel and self._loader_cancel.is_set())
        self._loader_cancel=None;self._loader_retry_attempt=0
        self._loader_preparing=False
        if cancelled:
            self._native_message='Загрузка служебного компонента SI отменена.'
            self._set_status(self._native_message,self._native_message)
        elif isinstance(result,native.FirmwareFile) and "si-target" in self._native_files:
            self._native_files["loader"]=result
            self._native_dry=None
            self._native_message="Служебный компонент SI проверен. Выполните проверку без записи."
            self._set_status(self._native_message)
        else:
            self._native_message="Не удалось подготовить служебный компонент SI: "+str(result)
            self._set_status(self._native_message,self._native_message)
        self.nativePlanChanged.emit()

    @staticmethod
    def _windows_si_admin():
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError):
            return False

    @staticmethod
    def _si_admin_message():
        return 'SI требует прав администратора. Устройство не переключено в BR23.'

    @Slot(str)
    def restartAsAdministrator(self, mode):
        if not (_platform_name().startswith('win') and not self._windows_si_admin()
                and self._admin_restart_callback and mode in ('automatic','manual','backup')
                and not (self._busy or self._external or self._pad_busy() or self._native_chain
                         or self._loader_preparing or self._backup_loading or self._compatible_loading or self._native_postflight
                         or self._native_uncertain or self._admin_restarting or self._links_only)):
            return
        if mode=='backup':
            if not self.siBackup['adminNeeded']:return
        elif not self.nativePlan['siAdminNeeded']:return
        self._admin_restarting=True;self._admin_restart_status=''
        self.nativePlanChanged.emit();self.siBackupChanged.emit()
        try:
            if not self._admin_restart_callback(mode):
                self._admin_restart_status='Перезапуск отменён. Устройство и выбранные файлы не изменены.'
        except (OSError,ValueError,RuntimeError) as error:
            self._admin_restart_status='Не удалось перезапустить приложение: '+str(error)
        finally:
            self._admin_restarting=False
            self.nativePlanChanged.emit();self.siBackupChanged.emit()


    @Property('QVariantMap', notify=siBackupChanged)
    def siBackup(self):
        identity=self._native_fresh_identity()
        allowed=bool(identity and identity.kind=='rf' and identity.version=='1.0.4.8' and
                     ((identity.main=='7.1.5.4' and identity.si in ('3.5.1.7','3.5.1.8','3.6.0.5')) or
                      (identity.main=='7.2.2.8' and identity.si=='3.6.0.5')))
        blocked=bool(self._busy or self._pad_busy() or self._loader_preparing or self._backup_loading or
                     self._native_postflight or self._native_uncertain or self._links_only or self._compatible_loading or self._admin_restarting)
        return {'supported':allowed,'current':bool(identity and identity.main=='7.2.2.8'),
                'device':f'{identity.main} / SI {identity.si} / RF {identity.version}' if identity else '',
                'loader':self._backup_loader.path if self._backup_loader else '',
                'name':self._si_backup_name,'directory':str(self._terminal_dir.parent/'si-backups'),
                'ready':allowed and bool(self._backup_loader) and not blocked and native.binary_pinned(self._binary,_platform_name()),
                'busy':blocked,'canInspect':bool(self.nativePlan['canInspect'] and not self._backup_loading),'loading':self._backup_loading,'status':self._si_backup_status,
                'loaderRetryAttempt':self._loader_retry_attempt if self._backup_loading else 0, 'loaderRetryTotal':self._loader_retry_total,
                'loaderCancelling':bool(self._backup_loading and self._loader_cancel and self._loader_cancel.is_set()),
                'output':self._si_backup_output,'log':self._si_backup_log,'adminRestartAvailable':self._admin_restart_callback is not None,
                'adminRestartStatus':self._admin_restart_status,'adminNeeded':_platform_name().startswith('win') and not self._windows_si_admin()}

    def _set_backup_status(self,message):
        self._si_backup_status=message
        self.siBackupChanged.emit()

    @Slot(str)
    def importBackupLoader(self,path):
        if self.siBackup['busy']: return
        try:
            with open(self.localPath(path),'rb') as stream:
                self._backup_loader=native.cache_loader(stream.read(native.LOADER_SIZE+1),self._loader_cache)
            self._set_backup_status('Служебный компонент SI проверен.')
        except (OSError,native.PlanError,FirmwareError) as error:
            self._backup_loader=None
            self._set_backup_status('Не удалось подготовить служебный компонент SI: '+str(error))

    @Slot()
    def prepareBackupLoader(self):
        if self.siBackup['busy']:return
        self._backup_loading=True
        cancel=threading.Event();self._loader_cancel=cancel;self._loader_retry_attempt=0
        self._set_backup_status('Подготовка служебного компонента SI…')
        def work():
            try:
                result=native.cached_loader(self._loader_cache) or native.download_loader(self._loader_cache,cancel=cancel,progress=self.loaderRetrying.emit)
                self.backupLoaderPrepared.emit(result)
            except Exception as error:
                self.backupLoaderPrepared.emit(str(error))
        threading.Thread(target=work,daemon=True).start()
        self.nativePlanChanged.emit()

    @Slot(object)
    def _finish_backup_loader(self,result):
        cancelled=bool(self._loader_cancel and self._loader_cancel.is_set())
        self._loader_cancel=None;self._loader_retry_attempt=0
        self._backup_loading=False
        self._backup_loader=result if not cancelled and isinstance(result,native.FirmwareFile) else None
        self._set_backup_status('Загрузка служебного компонента SI отменена.' if cancelled else 'Служебный компонент SI проверен.' if self._backup_loader else 'Не удалось подготовить служебный компонент SI: '+str(result))
        self.nativePlanChanged.emit()

    @Slot(str,bool)
    def startSIBackup(self,filename,current_confirmed):
        view=self.siBackup
        if not view['ready'] or (view['current'] and not current_confirmed): return
        self._si_backup_log=self._si_backup_output=''
        if view['adminNeeded']:
            self._set_backup_status(self._si_admin_message());return
        # All backups are private files in our own directory. No path traversal,
        # replacement, arbitrary output paths or automatic fallback.
        import re
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}\.bin',filename) or '..' in filename:
            self._set_backup_status('Укажите новое имя файла .bin (латинские буквы, цифры, дефис).');return
        directory=self._terminal_dir.parent/'si-backups'
        output=directory/filename
        try:
            self._check_appimage_staging(directory)
            self._native_check_artifacts(check_files=False)
            native.verify_files({'loader': self._backup_loader})
            directory.mkdir(mode=0o700,parents=True,exist_ok=True)
            if directory.is_symlink() or output.is_symlink():
                raise FirmwareError('Резервная копия уже существует или путь небезопасен.')
            if output.exists():
                raise FirmwareError('Файл уже существует. Выберите другое имя для резервной копии SI. Исходный файл не изменён.')
            if os.name!='nt' and directory.stat().st_mode & 0o077:
                raise FirmwareError('Каталог резервных копий должен быть приватным (0700).')
            name=_platform_name()
            if name.startswith('linux'):
                sudo=_which('sudo');terminal=find_linux_terminal()
                if not sudo or not terminal:raise FirmwareError('Для SI необходим sudo и видимый терминал.')
                start=len(terminal);console=False
            elif name.startswith('win'):
                sudo=None;terminal=[];start=0;console=True
            else:raise FirmwareError('Unsupported native platform')
            self._check_appimage_staging()
            self._native_staging=Path(tempfile.mkdtemp(prefix='native-backup-',dir=self._terminal_dir.parent))
            executable,staged=native.stage_command_files(self._binary,'si-backup',{'loader':self._backup_loader},self._native_staging)
            command=[executable,'backup-si']+(['--current-main'] if view['current'] else [])+[staged['loader'].path,str(output)]
            argv=terminal+([sudo,'--'] if sudo else [])+command
            self._si_backup_pending=str(output)
            self._si_backup_name=filename
            self._launch_external(argv,console,start)
        except (OSError,ValueError,native.PlanError,FirmwareError) as error:
            self._si_backup_pending=None
            self._cleanup_native_staging()
            self._set_backup_status(str(error));return
        self._native_identity=None;self._native_dry=None
        self._set_backup_status('Чтение SI в видимом терминале. Прошивка не записывается. Не отключайте USB и питание.')
        self._append_journal('action','SI backup: открыт терминал',command=format_command(argv),text=str(output))
        self.nativePlanChanged.emit()

    @Slot()
    def usePinnedNativeBinary(self):
        if self._busy or self._pad_busy():
            return
        candidate=native.bundled_binary_path(_platform_name())
        try:
            binary=validate_binary(str(candidate),_platform_name())
            if not native.binary_pinned(binary,_platform_name()):
                raise FirmwareError('Встроенный бинарник не совпадает с закреплённым SHA-256.')
        except FirmwareError as error:
            self._native_message=str(error)
            self.nativePlanChanged.emit()
            return
        self.setBinary(str(candidate))

    def _native_check_artifacts(self, *, check_files=True):
        if not native.binary_pinned(self._binary,_platform_name()):
            raise FirmwareError('Нужен встроенный закреплённый native Go CLI.')
        binary=validate_binary(self._binary['path'],_platform_name())
        if not native.binary_pinned(binary,_platform_name()):
            raise FirmwareError('Бинарник изменился после выбора.')
        if check_files:
            native.verify_files(self._native_files)
            if self._compatible_requested and (not self._compatible_source or native.classify_compatible_reference(self._compatible_source.path)!=self._compatible_source):
                raise native.PlanError('Compatible SI source changed; reselect it')

    def _native_process(self, action, args):
        if self._busy or self._pad_busy() or self._links_only:
            raise FirmwareError('Операция недоступна.')
        self._native_check_artifacts(check_files=action!="native-inspect")
        if action in ('native-inspect','native-dry','native-preflash'):
            try:
                self._process_rgb_lock=device_lock.acquire_rgb_lock()
            except device_lock.SharedDeviceLockError as error:
                raise FirmwareError(str(error)) from error
        self._active_action=action
        self._active_key=None
        self._active_command=[self._binary['path'],*args]
        self._live_output=''
        self._cancel_requested=self._timed_out=False
        self._start_error=''
        self._last_exit_code=-1
        self._last_action=action
        self._busy=True
        self._operation=action
        self._error=''
        self._status='Native Go CLI: выполняется проверка…'
        self.outputChanged.emit()
        self.stateChanged.emit()
        process=QProcess(self)
        self._process=process
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(self._on_ready_read)
        process.finished.connect(self._on_process_finished)
        process.errorOccurred.connect(self._on_process_error)
        self._timeout.start(120000)
        try:
            process.start(self._binary['path'],list(args))
        except Exception as error:
            self._start_error=str(error)
            self._finish_action(-1)

    def _native_fail(self,error,*,uncertain=False):
        self._native_retry_check=False
        self._native_chain=[]
        self._native_dry=None
        self._native_stage=None
        self._native_identity=None
        self._native_message=str(error)
        if 'no F5 (37D7:2401) HID device found' in self._native_message:
            self._native_message='Геймпад F5 не найден. Проверьте подключение и повторите считывание версий.'
        if _platform_name().startswith('linux') and 'expected one FFA0 interface' in self._native_message:
            self._native_message='Linux не видит все HID-интерфейсы геймпада. Если терминал завершён, переподключите USB, затем считайте версии. Не прошивайте при неполном подключении.'
        if uncertain:
            self._native_uncertain=True
        self._set_status(self._native_message,self._native_message)
        self.nativePlanChanged.emit()

    @Slot()
    def inspectFirmwarePlan(self):
        if not self.nativePlan['canInspect']:
            return
        self._native_dry=None
        self._native_identity=None
        try:
            self._native_process('native-inspect',['inspect'])
        except (FirmwareError,native.PlanError) as error:
            self._native_fail(error)

    @Slot()
    def retryFirmwareStep(self):
        # Reuse the selected kit, never a previous inspection or dry-run.
        if not self._native_retry_identity or not self.nativePlan['canInspect']:
            return
        self._native_retry_check=True
        self.inspectFirmwarePlan()

    @Slot()
    def dryRunFirmwarePlan(self):
        view=self.nativePlan
        if not view['canDryRun']:
            return
        stage=native.next_stage(view['stages'])
        chip=stage['chip']
        role='si-target' if chip=='si' else chip
        f=self._native_files[role]
        self._native_dry=None
        self._native_stage=(chip,self._native_key(self._native_identity,stage))
        roles=[role]
        self._native_chain=[(f'native-verify:{r}',native.verify_args(self._native_files[r])) for r in roles]
        if chip=='si' and self._compatible_requested and self._compatible_source:
            self._native_chain.append(('native-verify-reference',native.verify_args(self._compatible_source)))
        self._native_chain.append(('native-dry',native.dry_args(chip,f,self._compatible_source if chip=='si' and self._compatible_requested else None)))
        try:
            self._native_next()
        except (FirmwareError,native.PlanError) as error:
            self._native_fail(error)

    def _native_next(self):
        if self._native_chain:
            action,args=self._native_chain.pop(0)
            self._native_process(action,args)

    def _native_verified_identity(self,identity):
        if self._native_retry_check:
            self._native_retry_check=False
            expected=self._native_retry_identity
            same_port=bool(expected and identity.key()==expected.key())
            # The isolation refusal precedes entry. Moving to a different
            # port is a new attachment, not proof of the same physical unit.
            # Only unchanged wired versions/CRC may reuse the selected kit;
            # discard prior per-port completion receipts and replan.
            moved=bool(expected and self._native_retry_new_port and
                       identity.kind==expected.kind=='rf' and
                       identity.location!=expected.location and
                       identity.key()[2:]==expected.key()[2:])
            if not (same_port or moved):
                self._native_fail('Устройство изменилось после отменённого шага. Проверьте подключение и версии, затем повторите проверку.',uncertain=True)
                return
            if moved:
                self._native_completed.clear()
            self._native_retry_identity=None
            self._native_retry_new_port=False
            self._native_uncertain=False
            self._si_prewrite_result=''
        if getattr(self,'_si_backup_reinspect',False):
            self._native_uncertain=False
            self._si_backup_reinspect=False
        self._native_identity=identity
        self._native_inspected_at=time.monotonic()
        self._native_fresh_timer.start(native.FRESH_SECONDS*1000)
        # Pending terminal success must be physically inspected before continuing.
        if self._native_postflight:
            chip,digest,old=self._native_postflight
            role='si-target' if chip=='si' else chip
            f=self._native_files.get(role)
            good=bool(f and f.sha256==digest and identity.location==old.location and identity.kind==old.kind)
            if good:
                if chip=='main':
                    good=(identity.main==f.version and identity.version==old.version and identity.si==old.si and identity.crc==old.crc)
                elif chip=='si':
                    good=(identity.si==f.version and identity.main==old.main and identity.version==old.version and identity.crc==old.crc)
                else:
                    good=(identity.version==f.version and identity.crc==f.crc and identity.main==old.main)
            self._native_postflight=None
            if not good:
                self._native_fail('Не подтверждено состояние после прошивки. Не повторяйте запись.',uncertain=True)
                return
            self._native_completed[chip]=(digest,identity.location,"done")
            if chip=="si":
                self._compatible_requested=False;self._compatible_source=None;self._compatible_status=""
        stages,_,_=self._native_plan(identity)
        # Mark fresh matched prerequisites so a subsequent receiver inspect
        # can distinguish a verified wired stage from an unseen one.
        for stage in stages:
            chip=stage['chip']
            role='si-target' if chip=='si' else chip
            f=self._native_files.get(role)
            if f and stage['status']=='matched':
                if self._native_completed.get(chip)!=(f.sha256,identity.location,"done"):
                    self._native_completed[chip]=(f.sha256,identity.location,"matched")
            elif identity.kind=='rf' and chip in ('rf','si') and stage['status'] not in ('matched','done'):
                self._native_completed.pop(chip,None)
        self._native_message='Состояние считано native CLI.'

    def _native_after(self,action,success,output):
        if not success:
            self._native_fail(self._error or 'Native CLI проверка не пройдена.')
            return
        try:
            if action=='native-inspect':
                self._native_verified_identity(native.parse_inspect(output))
            elif action=='native-verify-reference':
                native.parse_verify(output,self._compatible_source)
                self._native_next()
            elif action.startswith('native-verify:'):
                role=action.split(':',1)[1]
                native.parse_verify(output,self._native_files[role])
                self._native_verified_hashes.add(self._native_files[role].sha256)
                self._native_next()
            elif action=='native-dry':
                chip,key=self._native_stage
                role='si-target' if chip=='si' else chip
                identity=native.parse_dry_run(output,self._native_files[role],
                                              compatible=chip=='si' and self._compatible_requested)
                if identity.key()!=self._native_identity.key():
                    raise native.PlanError('Устройство изменилось во время dry run; выполните inspect снова.')
                if 'Warning: SI ' in output:
                    raise native.PlanError('SI несовместим с выбранным Main; завершите SI первым.')
                stages,missing,_=self._native_plan(identity)
                stage=native.next_stage(stages)
                if missing or not stage or stage['chip']!=chip or self._native_key(identity,stage)!=key:
                    raise native.PlanError('План изменился после dry run.')
                self._native_inspected_at=time.monotonic()
                self._native_fresh_timer.start(native.FRESH_SECONDS*1000)
                self._native_dry=key
                self._native_stage=None
                self._native_message='Verify и dry run пройдены. Запись только через отдельный терминал.'
            elif action=='native-preflash':
                chip,key=self._native_stage
                identity=native.parse_inspect(output)
                if not self._native_identity or identity.key()!=self._native_identity.key():
                    raise native.PlanError('Устройство изменилось перед записью. Повторите inspect.')
                stages,missing,_=self._native_plan(identity)
                stage=native.next_stage(stages)
                if missing or not stage or stage['chip']!=chip or self._native_key(identity,stage)!=key:
                    raise native.PlanError('План изменился перед записью.')
                self._native_launch_flash(chip,identity)
            self.nativePlanChanged.emit()
        except (FirmwareError,native.PlanError,TypeError,KeyError,AttributeError) as error:
            self._native_fail(error)

    @Slot(str)
    def flashFirmwareComponent(self,chip):
        view=self.nativePlan
        if not view['canFlash'] or view['nextChip']!=chip:
            return
        stage=native.next_stage(view['stages'])
        self._native_stage=(chip,self._native_key(self._native_identity,stage))
        try:
            self._native_process('native-preflash',['inspect'])
        except (FirmwareError,native.PlanError) as error:
            self._native_fail(error)

    def _native_launch_flash(self,chip,identity):
        self._check_appimage_staging()
        self._native_check_artifacts()
        role='si-target' if chip=='si' else chip
        f=self._native_files[role]
        name=_platform_name()
        backup=None
        if chip=='si':
            if name.startswith('win') and not self._windows_si_admin():
                raise FirmwareError(self._si_admin_message())
            directory=self._terminal_dir.parent/'si-backups'
            self._check_appimage_staging(directory)
            directory.mkdir(mode=0o700,parents=True,exist_ok=True)
            backup=directory/('si-before-'+secrets.token_hex(8)+'.bin')
        sudo=None
        if name.startswith('linux') and chip in ('main','si'):
            sudo=_which('sudo')
            if not sudo:
                raise FirmwareError('Для Main/SI необходим sudo.')
        if name.startswith('win'):
            terminal=[];console=True;start=0
        elif name.startswith('linux'):
            terminal=find_linux_terminal()
            if not terminal:
                raise FirmwareError('Видимый терминал не найден.')
            console=False;start=len(terminal)
        else:
            raise FirmwareError('Unsupported native platform')
        self._terminal_dir.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        self._check_appimage_staging()
        self._native_staging=Path(tempfile.mkdtemp(prefix='native-stage-',dir=self._terminal_dir.parent))
        try:
            source=self._compatible_source if chip=="si" and self._compatible_requested and self._compatible_context(identity) else None
            if chip=="si" and self._compatible_requested and source is None:
                raise native.PlanError("Compatible SI source is not confirmed")
            executable,staged=native.stage_command_files(self._binary,chip,self._native_files,self._native_staging,compatible_source=source)
            args=native.flash_args(chip,staged[role],staged,backup,compatible_source=staged.get("si-factory-reference"))
            command=[executable,*args]
            if sudo:
                command=[sudo,'--',*command]
            argv=terminal+command
        except (OSError,native.PlanError,KeyError) as error:
            self._cleanup_native_staging()
            raise FirmwareError(f'Не удалось подготовить проверенные копии: {error}') from error
        self._native_pending_flash=(chip,f.sha256,identity)
        self._native_pending_backup=str(backup) if backup else None
        self._native_dry=None
        self._native_retry_identity=None
        self._native_retry_new_port=False
        self._native_retry_check=False
        self._native_stage=None
        try:
            self._launch_external(argv,console,start)
        except Exception as error:
            self._native_pending_flash=None
            self._native_pending_backup=None
            self._cleanup_native_staging()
            raise FirmwareError(f'Терминал не запущен: {error}') from error
        self._native_identity=None
        self._native_message='Ввод подтверждения только в native CLI. После его выхода обязательно inspect.'
        if backup is not None:
            self._native_message += f' SI backup: {backup}'
        self._append_journal('flash',f'Native Go {chip}: открыт терминал',command=format_command(argv),
                             text=self._native_message)
        self.nativePlanChanged.emit()

    def _cleanup_native_staging(self):
        directory=self._native_staging
        self._native_staging=None
        if directory is not None:
            # Remove only our own private directory once terminal completion
            # has been verified, never while a detached process may use it.
            try:
                for file in directory.iterdir():
                    file.chmod(0o600)
                shutil.rmtree(directory)
            except OSError:
                pass

    def bind_bridge(self, bridge):
        self._bridge = bridge
        bridge._firmware_controller = self
        self.stateChanged.connect(self._sync_bridge)
        bridge.statusChanged.connect(self.stateChanged.emit)
        self._sync_bridge()

    def _sync_bridge(self):
        if self._bridge is not None:
            self._bridge.firmware_busy_changed(self._busy)

    def _pad_busy(self):
        return bool(self._bridge is not None and self._bridge.deviceOperationBusy)

    @staticmethod
    def _boot_id():
        try:
            return Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
        except OSError:
            return ''

    def _active_marker(self):
        try:
            value = json.loads((self._terminal_dir / 'active.json').read_text(encoding='utf-8'))
            if not isinstance(value, dict) or not isinstance(value.get('token'), str):
                return None
            return value
        except (OSError, ValueError):
            return None

    @Property(bool, notify=stateChanged)
    def externalPending(self):
        return self._external

    @Property(str, notify=stateChanged)
    def progressComponent(self):
        if self._si_backup_pending or (self._external and (self._active_marker() or {}).get('si_backup')):return 'SI backup'
        if self._native_pending_flash:return self._native_pending_flash[0].upper()
        if self._native_stage:return self._native_stage[0].upper()
        return ""

    @Property(int, notify=stateChanged)
    def externalSeconds(self):
        marker=self._active_marker() if self._external else None
        started=marker.get('monotonic') if marker else None
        return max(0,int(time.monotonic()-started)) if isinstance(started,(int,float)) else 0

    @Property(str, notify=outputChanged)
    def terminalProgress(self):
        # Actual output only; no estimated percent, no stdin capture.
        lines=[line.strip() for line in self._external_output.replace('\r','\n').splitlines() if line.strip()]
        return "\n".join(lines[-3:])[-700:]

    @Property(bool, notify=stateChanged)
    def recoveryAvailable(self):
        marker = self._active_marker() if self._external else None
        if marker is None:
            return False
        boot_id = self._boot_id()
        if boot_id and marker.get('boot_id'):
            return boot_id != marker['boot_id']
        started = marker.get('monotonic')
        # On Windows monotonic is a system-wide uptime counter. A smaller
        # value is proof of a restart; an uncertain result stays locked.
        return isinstance(started, (int, float)) and time.monotonic() < started

    @Slot()
    def recoverAfterRestart(self):
        if not self.recoveryAvailable:
            return
        self._finish_external(None)

    @staticmethod
    def _write_evidence(output):
        low=output.lower()
        return any(marker in low for marker in ('starting native go si update','writing si. do not disconnect or interrupt.',
                   'the si write failed and the flash may be partly written', 'si was written but could not be verified',
                   'state uncertain',
                   'state is uncertain','program finished','written and verified','starting ota.'))

    @staticmethod
    def _si_isolation_preentry_failure(output):
        low=output.lower()
        if FirmwareController._write_evidence(output) or any(marker in low for marker in (
                                            'si_prewrite_return_', 'si_noop_return_',
                                            'program finished', 'automatic reset not attempted')):
            return False
        # Only the topology check before requestEntry permits a different port.
        return any(reason in low for reason in (
            'si entry requires an isolated usb bus: disconnect unrelated devices or use a separate hub/controller',
            'si entry requires a usb bus with only the controller and its upstream hubs: disconnect the other devices of this bus or use a port of another usb host controller (an extra hub does not help)',
        ))

    @staticmethod
    def _si_admin_refusal(output):
        return (FirmwareController._si_before_entry(output) and (
            ('SI requires an elevated Administrator process on Windows. The controller has NOT been switched to BR23 by this operation.' in output
             and 'No flash write attempted' in output)
            or 'SI needs an elevated process on Windows: run the terminal as administrator and retry; the controller was not switched to BR23 mode and nothing was written to flash' in output))

    @staticmethod
    def _si_before_entry(output):
        low=output.lower()
        return not FirmwareController._write_evidence(output) and not any(marker in low for marker in (
            'switching to br23', 'entering br23', 'switching the si chip to br23 mode', 'si_prewrite_return_', 'si_noop_return_',
            'automatic reset not attempted', 'original controller returned at', 'the controller is back at'))

    @staticmethod
    def _si_backup_preflight_hint(output):
        # prepareBackupDestination runs before entry for both flash and backup-si.
        if not FirmwareController._si_before_entry(output):
            return ''
        low=output.lower()
        if 'backup destination already exists or could not be checked' in low or 'the backup file already exists or cannot be checked' in low:
            return 'Файл бэкапа SI уже существует или недоступен для проверки. Проверьте права и выберите новое имя. BR23 не включался.'
        if 'backup directory must support exclusive atomic publication:' in low:
            return 'Не удалось создать жёсткую ссылку для бэкапа SI. Проверьте права и используйте файловую систему с поддержкой жёстких ссылок. BR23 не включался.'
        if 'remove backup preflight link:' in low:
            return 'Не удалось удалить тестовую ссылку для бэкапа SI. Проверьте права и блокировку файлов в каталоге бэкапов. BR23 не включался.'
        return ''

    @staticmethod
    def _si_initial_prewrite_failure_hint(output):
        """Only explicit native pre-loader/read failures before erase/program.
        BR23 may remain active; a successful automatic reset is not inferred.
        """
        if FirmwareController._si_admin_refusal(output):
            return FirmwareController._si_admin_message()
        if FirmwareController._si_isolation_preentry_failure(output):
            return 'USB-шина занята другими устройствами. Запись SI не началась, режим загрузчика не включался. Попробуйте другой USB-порт или отдельный контроллер, затем нажмите «Повторить шаг».'
        low=output.lower()
        if (FirmwareController._write_evidence(output) or
                'si_prewrite_return_' in low or 'si_noop_return_' in low):
            return ''
        if hint:=FirmwareController._si_backup_preflight_hint(output):
            return hint
        if ('br23 disk interface did not appear at the original usb location' in low or
                'the br23 disk did not appear on the port of the controller' in low):
            prefix='Windows не обнаружила диск BR23 на исходном порту.'
        elif ('pre-write si storage not ready; public ram loader not established; no flash erase/program, automatic reset not attempted' in low or
                'the si chip could not be opened; nothing was written to flash, no restart was requested' in low):
            prefix='Не удалось открыть SI.'
        elif ('pre-write si loader preparation failed; no flash erase/program, automatic reset not attempted' in low or
                'the si loader did not start; nothing was written to flash, no restart was requested' in low):
            prefix='Не удалось подготовить загрузчик SI.'
        elif ('pre-write si read failed; no erase/program, automatic reset not attempted' in low or
                'the si read before writing failed; nothing was written to flash, no restart was requested' in low):
            prefix='Не удалось подтвердить чтение SI.'
        elif ('post-confirmation si recheck failed; no flash erase/program, automatic reset not attempted' in low or
                'the si read after the confirmation failed; nothing was written to flash, no restart was requested' in low):
            prefix='Не прошла повторная сверка SI после подтверждения.'
        else:
            return ''
        return prefix+' '+('Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.')

    @staticmethod
    def _si_postwrite_failure_hint(output):
        low=output.lower()
        if ('si state uncertain: keep power connected, do not retry automatically' in low or
                'the si write failed and the flash may be partly written; keep the controller powered and do not retry' in low):
            return 'Состояние SI после начала записи неизвестно. Не отключайте питание или USB, не перезапускайте устройство и не повторяйте прошивку. Сохраните бэкап и журнал.'
        if not ('program finished but postflight verification failed; keep power connected, do not retry writes or reset' in low or
                'si was written but could not be verified; keep the controller powered, do not retry and do not restart' in low):
            return ''
        return 'Запись SI завершилась, но итоговая сверка не подтверждена. Не отключайте питание или USB, не перезапускайте и не повторяйте прошивку. Сохраните бэкап и журнал; нужна отдельная проверка чтением.'

    @staticmethod
    def _terminal_failure_hint(chip, output):
        """Specific pre-write evidence only. Unknown failures remain uncertain."""
        low=output.lower()
        initial=FirmwareController._si_initial_prewrite_failure_hint(output) if chip=='si' else ''
        if initial:return initial
        postwrite=FirmwareController._si_postwrite_failure_hint(output) if chip=='si' else ''
        if postwrite:return postwrite
        # The SI entry can leave BR23 enumerated even before a write; the
        # physical Start reset was observed on this controller. Never offer it
        # after a write began or evidence is incomplete.
        started=FirmwareController._write_evidence(output)
        if chip=="si" and not started and (
            "br23 scsi node unavailable; stop without flash write" in low
            or "si br23 did not appear at the verified port" in low
            or "unexpected br23 interface identity or authorization" in low):
            return ("SI: Linux не обнаружил интерфейс загрузчика. Запись не началась. "
                    "После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.")
        if chip=="si" and not started and ("physical flash does not match pinned" in low or "backup verification failed; no writes" in low):
            return ("SI: исходная память или резервная копия не прошли проверку. Запись не началась. "
                    "Не подбирайте другой образ вслепую. Сохраните журнал и проверьте состояние устройства.")
        if not started and "cancelled before update mode" in low and "si_prewrite_return_" not in low:
            return ("Операция отменена до записи. Считайте версии. Если SI осталась в BR23: "
                    "После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.") if chip=="si" else "Операция отменена до записи. Считайте версии снова."
        if not started and ("busy" in low or "close steam before flashing" in low):
            return "Закройте Steam, игры и другие программы управления геймпадом. Считайте версии заново."
        return "Результат записи не подтверждён. Не отключайте питание или USB, сохраните вывод терминала и не повторяйте запись вслепую."

    @staticmethod
    def _si_saved_backup_matches(output, backup, *, allow_private=False):
        if not backup:
            return False
        try:
            p=Path(backup)
            hashes=re.findall(r'(?:Private full SI backup saved and verified|SI backup saved and read back): 524288 bytes, SHA-256 ([0-9a-f]{64})\.',output)
            if len(hashes)!=1 or p.is_symlink() or not p.is_file() or p.stat().st_size!=524288:
                return False
            # A sudo-created 0600 backup can only be read by root. The CLI
            # checked it bytewise. Retry after cancellation still requires
            # independent local readback, even for this case.
            if allow_private and sys.platform=='linux' and p.stat().st_uid==0 and not os.access(p,os.R_OK):
                return True
            return _sha256_file(p)==hashes[0]
        except OSError:
            return False

    @staticmethod
    def _si_unchanged_return(output):
        return ('Original controller returned at' in output or bool(re.search(
            r'^The controller is back at [^\r\n]+ unchanged: Main [0-9](?:\.[0-9]){3}, SI [0-9](?:\.[0-9]){3}, RF [0-9](?:\.[0-9]){3}, CRC [0-9a-f]{8}\.$',
            output,re.MULTILINE)))

    @staticmethod
    def _si_source_rejected(output):
        low=output.lower()
        return any(marker in low for marker in (
            'physical flash does not match pinned', 'unrecognized si source, compatibility rejected',
            'the flash does not hold factory si', 'the flash holds an unknown si'))

    @staticmethod
    def _si_prewrite_hint(output,backup):
        """Recognize only the pinned native command's terminal evidence.
        Never infer no-write/normal return from a generic error string.
        """
        low=output.lower()
        if FirmwareController._write_evidence(output):return ''
        markers=re.findall(r'^SI_PREWRITE_RETURN_(VERIFIED|UNVERIFIED) backup_saved=(true|false)\s*$',output,re.MULTILINE)
        if len(markers)!=1:return ''
        state,saved=markers[0]
        saved='true' if saved=='true' and FirmwareController._si_saved_backup_matches(output,backup) else 'false'
        if state=='VERIFIED' and FirmwareController._si_unchanged_return(output):
            if saved=='true' and FirmwareController._si_source_rejected(output):
                return 'Исходная SI не распознана. Запись не началась; бэкап сохранён. Геймпад вернулся в обычный режим. Считайте версии и заново выберите совместимый Main; не повторяйте SI вслепую.'
            if saved=='true':
                return 'Запись SI отменена до её начала; бэкап сохранён. Геймпад вернулся в обычный режим. Считайте версии заново.'
            return 'Запись SI не началась; бэкап не подтверждён. Геймпад вернулся в обычный режим. Считайте версии и проверьте журнал.'
        if saved=='true':
            return 'Запись SI не началась; бэкап сохранён. Возврат геймпада не подтверждён. После завершения терминала проверьте режим устройства; если остался BR23, выполните ручное восстановление. Не повторяйте запись.'
        return 'Запись SI не началась; бэкап и возврат геймпада не подтверждены. После завершения терминала проверьте режим устройства; если остался BR23, выполните ручное восстановление. Не повторяйте запись.'

    def _finish_external(self, code):
        # Identify persisted read-only operations even after reopening the GUI.
        marker=self._active_marker() or {}
        backup=self._si_backup_pending or marker.get('si_backup')
        flash_backup=self._native_pending_backup or marker.get('si_flash_backup')
        self._native_pending_backup=None
        # Only a verified marker or positively identified reboot can clear.
        try:
            # Atomically release the active name before cleanup; if rename
            # fails the complete marker is retained for retry.
            completed = self._terminal_dir.with_name(self._terminal_dir.name + '.completed-' + secrets.token_hex(4))
            self._terminal_dir.rename(completed)
            shutil.rmtree(completed, ignore_errors=True)
        except OSError as error:
            self._set_status('Не удалось снять блокировку внешней операции.', str(error))
            return
        self._external_timer.stop()
        self._last_output=self._external_output
        self.outputChanged.emit()
        self._external = self._busy = False
        self._operation = ''
        pending_identity=self._native_pending_flash[2] if self._native_pending_flash else None
        chip=self._native_pending_flash[0] if self._native_pending_flash else ('si' if marker.get('native_chip')=='si' and flash_backup else '')
        if self._native_pending_flash:
            self._cleanup_native_staging()
            pending=self._native_pending_flash
            self._native_pending_flash=None
            self._native_identity=None
            self._native_dry=None
            if code==0:
                role='si-target' if chip=='si' else chip
                target=self._native_files.get(role)
                if (not target or target.sha256!=pending[1]
                        or (chip=='si' and not self._si_saved_backup_matches(self._last_output,flash_backup,allow_private=True))
                        or not native.confirmed_return(self._last_output,chip,target,pending_identity)):
                    code=-1  # missing terminal proof must never advance Automatic
            if code==0:
                self._native_postflight=pending
            else:
                self._native_uncertain=True
            self._native_message='Требуется inspect после терминала; автоматического повтора нет.'
        self._last_exit_code = int(code) if code is not None else -1
        self._invalidate_preflight()
        if code is None:
            message = 'Перезапуск подтверждён. Состояние прошивки неизвестно; сначала выполните inspect.'
        else:
            message = f'Терминал завершён (код {code}). Считайте устройство и проверьте состояние.' if code==0 else self._terminal_failure_hint(chip,self._last_output)
        if code is not None and code!=0 and chip=='si' and not backup:
            exact=self._si_prewrite_hint(self._last_output,flash_backup) or self._si_initial_prewrite_failure_hint(self._last_output)
            if exact:
                self._si_prewrite_result=exact
                message=exact
                self._native_uncertain=True
                # A known pre-write failure is retryable only with the
                # original in-memory attachment identity and selected kit.
                # Source rejection is not a transient cancelled operation.
                low=self._last_output.lower()
                if self._si_admin_refusal(self._last_output):
                    # No mode switch. Permit a normal UAC handoff, never reuse dry-run.
                    self._native_uncertain=False
                elif pending_identity and not self._si_source_rejected(self._last_output):
                    if (self._si_initial_prewrite_failure_hint(self._last_output) or
                        (exact.startswith('Запись SI отменена') and self._si_saved_backup_matches(self._last_output,flash_backup))):
                        self._native_retry_identity=pending_identity
                        self._native_retry_new_port=self._si_isolation_preentry_failure(self._last_output)
            elif postwrite:=self._si_postwrite_failure_hint(self._last_output):
                self._si_postwrite_result=postwrite
                message=postwrite
                self._native_uncertain=True
        if code is not None and code!=0 and chip and pending_identity and not backup:
            low=self._last_output.lower()
            # SI cancellation occurs inside BR23. Only a verified guarded return
            # and the saved backup above authorize retry, never the prompt alone.
            if chip!='si' and 'cancelled before update mode' in low and not self._write_evidence(low):
                self._native_retry_identity=pending_identity
        if code==75 and self._last_output.startswith('F5_USB_PREFLIGHT_REFUSED:'):
            message='Не удалось подтвердить единственное USB-устройство F5. Оставьте только кабель или приёмник и повторите проверку.'
            if pending_identity:
                self._native_retry_identity=pending_identity
        if code==0 and chip=='si' and not backup and 'SI_NOOP_RETURN_VERIFIED backup_saved=true' in self._last_output and self._si_unchanged_return(self._last_output) and self._si_saved_backup_matches(self._last_output,flash_backup):
            message='SI уже соответствует заводскому образу. Запись не требовалась; считайте версии снова.'
        if backup:
            self._si_backup_pending=None
            saved=self._si_saved_backup_matches(self._last_output,backup,allow_private=True)
            self._si_backup_output=str(backup) if saved else ''
            self._si_backup_log=self._last_output
            self._cleanup_native_staging()
            self._native_identity=None;self._native_dry=None
            # Success requires native CLI's verified return AND saved output proof.
            if code==0 and saved and self._si_unchanged_return(self._last_output):
                message='Резервная копия SI сохранена и проверена; обычный режим восстановлен. Прошивка не записывалась.'
                self._si_backup_name='SI-backup-'+secrets.token_hex(5)+'.bin'
            elif code==75 and self._last_output.startswith('F5_USB_PREFLIGHT_REFUSED:'):
                pass  # The worker refused before spawning the CLI.
            elif self._si_admin_refusal(self._last_output):
                message=self._si_admin_message()
            elif code and (hint:=self._si_backup_preflight_hint(self._last_output)):
                message=hint
            elif self._si_isolation_preentry_failure(self._last_output):
                message='Для чтения SI попробуйте другой USB-порт на отдельном USB-контроллере. Режим BR23 не включался.'
            else:
                self._native_uncertain=True
                self._si_backup_reinspect=True
                message='Чтение SI не подтверждено полностью. Прошивка не записывалась; режим устройства может быть неизвестен. Сохраните журнал, выполните inspect. Не повторяйте автоматически.'
                if saved:
                    message='Бэкап SI сохранён и проверен. Возврат геймпада не подтверждён. Сохраните журнал и проверьте режим устройства. Не повторяйте операцию автоматически.'
                code=-1
            self._last_exit_code=int(code) if code is not None else -1
            self._set_backup_status(message)
        if code!=0 and chip:
            self._native_message=message
        journal_output=self._last_output
        if chip=='si' and self._si_saved_backup_matches(self._last_output,flash_backup):
            journal_output+='\nBackup: '+str(flash_backup)
        self._append_journal('ok' if code == 0 else 'warning', message, exit_code=code, text=journal_output)
        self._set_status(message, '' if code == 0 else message)
        self.stateChanged.emit()
        # Only the verified terminal completion marker of an actual native
        # write can trigger a read-only next-stage preparation in Automatic.
        if chip:
            self.nativePlanChanged.emit()
            self.nativeTerminalFinished.emit(chip,int(code) if code is not None else -1)

    def _poll_external(self):
        marker = self._active_marker()
        if marker is not None:
            try:
                output=(self._terminal_dir/'output.log').read_bytes()[-32768:].decode('utf-8','replace')
                if output!=self._external_output:
                    self._external_output=output
                    self.outputChanged.emit()
            except OSError:pass
            try:
                done = json.loads((self._terminal_dir / 'done.json').read_text(encoding='utf-8'))
                if (isinstance(done, dict) and done.get('token') == marker['token'] and
                        type(done.get('exit_code')) is int):
                    # The child can finish between the progress read and done.json.
                    try:
                        self._external_output=(self._terminal_dir/'output.log').read_bytes()[-32768:].decode('utf-8','replace')
                    except OSError:
                        self._external_output=''
                    self._finish_external(done['exit_code'])
                    return
            except (OSError, ValueError):
                pass
        # Missing or malformed completion is not success. Keep the lock.
        self.stateChanged.emit()

    def _check_appimage_staging(self, path=None):
        try:
            portable_appimage.outside_bundle(path or self._terminal_dir.parent)
        except portable_appimage.PortableError as error:
            raise FirmwareError(str(error)) from error

    def _launch_external(self, argv, new_console, command_start):
        if self._busy or self._pad_busy():
            raise FirmwareError('Дождитесь завершения текущей операции.')
        self._check_appimage_staging()
        # Reserve a persistent per-user operation marker atomically. The
        # actual child process (not the terminal launcher) writes completion.
        self._terminal_dir.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            self._terminal_dir.mkdir(mode=0o700)
        except FileExistsError:
            self._external = self._busy = True
            self._operation = 'external'
            self._external_timer.start()
            self.stateChanged.emit()
            raise FirmwareError('Предыдущая внешняя операция не завершена.')
        token = secrets.token_hex(16)
        self._external_output=''
        try:
            with (self._terminal_dir / 'active.json').open('x', encoding='utf-8') as stream:
                json.dump({'token': token, 'boot_id': self._boot_id(),
                           'monotonic': time.monotonic(), 'si_backup': self._si_backup_pending,
                           'si_flash_backup': self._native_pending_backup,'native_chip':self._native_pending_flash[0] if self._native_pending_flash else ''}, stream)
            worker = str(Path(__file__).with_name('terminal_worker.py').resolve())
            wrapped = (*argv[:command_start], *portable_appimage.worker_prefix(worker),
                       str(self._terminal_dir), token, *argv[command_start:])
            self._external = self._busy = True
            self._operation = 'external'
            self._invalidate_preflight()
            self.stateChanged.emit()
            _spawn_detached(wrapped, new_console)
        except Exception:
            # A synchronous launch failure cannot have a running child. A
            # launched terminal that later disappears leaves the lock intact.
            (self._terminal_dir / 'active.json').unlink(missing_ok=True)
            self._terminal_dir.rmdir()
            self._external = self._busy = False
            self._operation = ''
            self.stateChanged.emit()
            raise
        self._external_timer.start()

    # -- properties -------------------------------------------------------
    @Property(bool, constant=True)
    def appImagePreview(self):
        return portable_appimage.active()

    @Property(bool, constant=True)
    def legacyToolsAvailable(self):
        # The old arbitrary/factory paths can pass AppDir executables to sudo
        # and are not safe on a user-only FUSE mount. The pinned native plans
        # (automatic/manual Main/RF/SI, receiver and SI backup) remain available.
        return not portable_appimage.active()

    @Property(bool, notify=stateChanged)
    def linksOnly(self):
        return self._links_only

    @Property(bool, notify=stateChanged)
    def busy(self):
        return self._busy or self._pad_busy()

    @Property(str, notify=stateChanged)
    def operation(self):
        return self._operation

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    @Property(str, notify=stateChanged)
    def error(self):
        return self._error

    @Property(str, notify=stateChanged)
    def target(self):
        return self._target

    @Property(str, notify=stateChanged)
    def lastAction(self):
        return self._last_action

    @Property(int, notify=stateChanged)
    def lastExitCode(self):
        return self._last_exit_code

    @Property(str, notify=selectionChanged)
    def binaryPath(self):
        return self._binary['path'] if self._binary else ''

    @Property(str, notify=selectionChanged)
    def binaryName(self):
        return self._binary['name'] if self._binary else ''

    @Property(str, notify=selectionChanged)
    def binarySha256(self):
        return self._binary['sha256'] if self._binary else ''

    @Property(bool, notify=selectionChanged)
    def binaryReady(self):
        return self._binary is not None

    @Property(str, notify=selectionChanged)
    def imagePath(self):
        return self._image['path'] if self._image else ''

    @Property(str, notify=selectionChanged)
    def imageName(self):
        return self._image['name'] if self._image else ''

    @Property(str, notify=selectionChanged)
    def imageSha256(self):
        return self._image['sha256'] if self._image else ''

    @Property(int, notify=selectionChanged)
    def imageSize(self):
        return self._image['size'] if self._image else 0

    @Property(bool, notify=selectionChanged)
    def imageReady(self):
        return self._image is not None

    @Property(bool, notify=stateChanged)
    def preflightValid(self):
        key = self._selection_key()
        return (key is not None and not self._preflight_error
                and self._verify_key == key and self._dry_key == key)

    @Property(bool, notify=stateChanged)
    def canInspect(self):
        return (not self._links_only and not self._busy and not self._pad_busy()
                and self._binary is not None)

    @Property(bool, notify=stateChanged)
    def canVerify(self):
        return (not self._links_only and not self._busy and not self._pad_busy()
                and self._binary is not None and self._image is not None)

    @Property(bool, notify=stateChanged)
    def canDryRun(self):
        return (not self._links_only and not self._busy and not self._pad_busy()
                and self._binary is not None and self._image is not None)

    @Property(bool, notify=stateChanged)
    def canFlash(self):
        return (self.legacyToolsAvailable and not self._links_only and not self._busy and not self._pad_busy()
                and self._binary is not None and self._image is not None
                and self.preflightValid)

    @Property(str, notify=stateChanged)
    def flashBlockedReason(self):
        if not self.legacyToolsAvailable:
            return 'Старые инструменты недоступны в AppImage. Используйте встроенную автоматическую или ручную установку.'
        if self._links_only:
            return 'Режим только ссылок: локальный прошивальщик отключён.'
        if self._busy or self._pad_busy():
            return 'Дождитесь завершения текущей операции.'
        if self._binary is None:
            return 'Выберите доверенный локальный бинарник прошивальщика.'
        if self._image is None:
            return 'Выберите локальный образ прошивки .bin.'
        if self._preflight_error:
            return self._preflight_error
        key = self._selection_key()
        if self._verify_key != key:
            return 'Сначала успешно выполните verify для выбранного образа и цели.'
        if self._dry_key != key:
            return 'Сначала успешно выполните dry run для выбранного бинарника, образа и цели.'
        return ''

    @Property('QVariantList', notify=journalChanged)
    def journal(self):
        return list(self._journal)

    @Property(str, notify=outputChanged)
    def liveOutput(self):
        return self._live_output

    @Property(str, notify=outputChanged)
    def lastOutput(self):
        return self._last_output

    # Upstream links (links-only mode and the about section).
    @Property(str, constant=True)
    def projectUrl(self):
        return PROJECT_URL

    @Property(str, constant=True)
    def releasesUrl(self):
        return RELEASES_URL

    @Property(str, constant=True)
    def readmeUrl(self):
        return README_URL

    @Property(str, constant=True)
    def firmwareUrl(self):
        return FIRMWARE_URL

    # -- helpers ----------------------------------------------------------
    def _selection_key(self):
        if self._binary is None or self._image is None:
            return None
        return (
            self._binary['path'],
            self._binary['sha256'],
            self._image['path'],
            self._image['sha256'],
            self._image['size'],
            self._target,
        )

    def _invalidate_preflight(self):
        self._verify_key = None
        self._dry_key = None
        self._preflight_error = ''

    def _set_status(self, message, error=''):
        self._status = message
        self._error = error
        self.stateChanged.emit()

    def _append_journal(self, kind, title, command='', exit_code=None, text=''):
        entry = {
            'time': time.strftime('%H:%M:%S'),
            'kind': kind,
            'title': title,
            'command': command,
            'exitCode': '—' if exit_code is None else str(exit_code),
            'text': (text or '')[:MAX_JOURNAL_TEXT],
        }
        self._journal.insert(0, entry)
        del self._journal[MAX_JOURNAL_ENTRIES:]
        self.journalChanged.emit()

    def _files_unchanged(self):
        if self._binary is None or self._image is None:
            raise FirmwareError('Бинарник или образ не выбран.')
        try:
            binary = validate_binary(self._binary['path'], _platform_name())
        except FirmwareError as error:
            raise FirmwareError(f'Бинарник изменился или стал недоступен: {error}') from error
        if binary['sha256'] != self._binary['sha256']:
            raise FirmwareError(
                'Файл бинарника изменился после выбора. Выберите его заново.')
        try:
            image = validate_image(self._image['path'])
        except FirmwareError as error:
            raise FirmwareError(f'Образ изменился или стал недоступен: {error}') from error
        if (image['sha256'] != self._image['sha256']
                or image['size'] != self._image['size']):
            raise FirmwareError(
                'Файл образа изменился после выбора. Выберите его заново.')
        return True

    # -- selection / mode slots ------------------------------------------
    @Slot(str, result=str)
    def localPath(self, path):
        if isinstance(path, str) and path.startswith('file:'):
            local = QUrl(path).toLocalFile()
            if local:
                return local
        return path

    @Slot(str)
    def setBinary(self, path):
        if self._busy:
            return
        if self._links_only:
            self._set_status('Режим только ссылок: локальный бинарник не выбирается.')
            return
        try:
            selected = validate_binary(path, _platform_name())
        except FirmwareError as error:
            self._binary = None
            self._invalidate_preflight()
            self.selectionChanged.emit()
            self._set_status(f'Бинарник не выбран: {error}', str(error))
            return
        self._binary = selected
        self._invalidate_preflight()
        self.selectionChanged.emit()
        self._append_journal(
            'info', 'Выбран локальный бинарник',
            command=format_command([selected['path']]),
            text=(f"{selected['name']}\n{selected['size']} байт\n"
                  f"SHA-256: {selected['sha256']}"))
        self._set_status(
            f"Выбран доверенный локальный бинарник: {selected['name']}")

    @Slot()
    def clearBinary(self):
        if self._busy:
            return
        if self._binary is None:
            return
        self._binary = None
        self._invalidate_preflight()
        self.selectionChanged.emit()
        self._append_journal('info', 'Бинарник очищен', text='Локальный бинарник снят с выбора.')
        self._set_status('Локальный бинарник не выбран.')

    @Slot(str)
    def setImage(self, path):
        if self._busy:
            return
        if self._links_only:
            self._set_status('Режим только ссылок: локальный образ не выбирается.')
            return
        try:
            selected = validate_image(path)
        except FirmwareError as error:
            self._image = None
            self._invalidate_preflight()
            self.selectionChanged.emit()
            self._set_status(f'Образ не выбран: {error}', str(error))
            return
        self._image = selected
        self._invalidate_preflight()
        self.selectionChanged.emit()
        self._append_journal(
            'info', 'Выбран локальный образ',
            command=format_command([selected['path']]),
            text=(f"{selected['name']}\n{selected['size']} байт\n"
                  f"SHA-256: {selected['sha256']}"))
        self._set_status(f"Выбран локальный образ: {selected['name']}")

    @Slot()
    def clearImage(self):
        if self._busy:
            return
        if self._image is None:
            return
        self._image = None
        self._invalidate_preflight()
        self.selectionChanged.emit()
        self._append_journal('info', 'Образ очищен', text='Локальный образ снят с выбора.')
        self._set_status('Локальный образ не выбран.')

    @Slot(str)
    def setTarget(self, target):
        if self._busy:
            return
        if target not in TARGETS:
            self._set_status('Цель должна быть main, rf или dongle.',
                             'Цель должна быть main, rf или dongle.')
            return
        if target == self._target:
            return
        self._target = target
        self._invalidate_preflight()
        self._append_journal('info', f'Цель прошивки: {target}',
                             text=f'Выбрана цель {target}.')
        self._set_status(f'Цель прошивки: {target}.')

    @Slot(bool)
    def setLinksOnly(self, enabled):
        if self._busy:
            return
        enabled = bool(enabled)
        if enabled == self._links_only:
            return
        self._links_only = enabled
        # Any mode switch invalidates old read-only checks.
        self._invalidate_preflight()
        if enabled:
            self._append_journal(
                'info', 'Режим только ссылок',
                text='Локальный прошивальщик не запускается; доступны только ссылки GitHub.')
            self._set_status(
                'Режим только ссылок: локальный запуск отключён, доступны ссылки на GitHub.')
        else:
            self._append_journal(
                'info', 'Локальная интеграция включена',
                text='Для реальной прошивки снова требуются verify и dry run.')
            self._set_status(
                'Локальная интеграция включена: выберите бинарник и образ, выполните verify и dry run.')

    # -- read-only async operations --------------------------------------
    @Slot()
    def inspectDevice(self):
        self._start_action('inspect')

    @Slot()
    def verifyImage(self):
        self._start_action('verify')

    @Slot()
    def dryRun(self):
        self._start_action('dry-run')

    def _start_action(self, action):
        if self._busy or self._pad_busy():
            return
        if self._links_only:
            self._set_status(
                'Режим только ссылок: локальный прошивальщик не запускается.')
            return
        if self._binary is None:
            self._set_status('Сначала выберите доверенный локальный бинарник.',
                             'Локальный бинарник не выбран.')
            return
        if action != 'inspect' and self._image is None:
            self._set_status('Сначала выберите локальный образ прошивки .bin.',
                             'Локальный образ не выбран.')
            return
        try:
            if action != 'inspect':
                self._files_unchanged()
            else:
                binary = validate_binary(self._binary['path'], _platform_name())
                if binary['sha256'] != self._binary['sha256']:
                    raise FirmwareError(
                        'Файл бинарника изменился после выбора. Выберите его заново.')
            args = build_cli_args(
                action, self._target,
                self._image['path'] if action != 'inspect' and self._image else '')
            if action in ('inspect','dry-run'):
                try:
                    self._process_rgb_lock=device_lock.acquire_rgb_lock()
                except device_lock.SharedDeviceLockError as error:
                    raise FirmwareError(str(error)) from error
        except FirmwareError as error:
            self._invalidate_preflight()
            self._append_journal(
                'error', f'{ACTION_LABELS[action]}: проверка выбора не пройдена',
                text=str(error))
            self._set_status(f'Ошибка: {error}', str(error))
            self.stateChanged.emit()
            return

        argv = [self._binary['path'], *args]
        self._active_action = action
        self._active_key = self._selection_key()
        self._active_command = argv
        self._live_output = ''
        self._cancel_requested = False
        self._timed_out = False
        self._start_error = ''
        self._last_exit_code = -1
        self._last_action = action
        self._busy = True
        self._operation = action
        self._error = ''
        self._status = f'{ACTION_LABELS[action]}: выполняется асинхронно…'
        self.outputChanged.emit()
        self.stateChanged.emit()

        process = QProcess(self)
        self._process = process
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(self._on_ready_read)
        process.finished.connect(self._on_process_finished)
        process.errorOccurred.connect(self._on_process_error)
        interval = 60000 if action == 'verify' else 120000
        self._timeout.start(interval)
        try:
            process.start(self._binary['path'], [str(item) for item in args])
        except Exception as error:
            self._start_error=str(error)
            self._finish_action(-1)

    @Slot()
    def cancelOperation(self):
        if not self._busy or self._process is None:
            return
        self._cancel_requested = True
        self._status = f'{ACTION_LABELS.get(self._operation, self._operation)}: отмена…'
        self.stateChanged.emit()
        self._process.kill()

    def _on_ready_read(self):
        process = self._process
        if process is None:
            return
        data = _byte_value(process.readAllStandardOutput())
        if not data:
            return
        text = data.decode('utf-8', errors='replace').replace('\r\n', '\n')
        if len(self._live_output) < MAX_LIVE_OUTPUT:
            self._live_output = (self._live_output + text)[:MAX_LIVE_OUTPUT]
        self.outputChanged.emit()

    def _on_process_error(self, error):
        process = self._process
        if not self._busy or process is None:
            return
        if error == QProcess.ProcessError.FailedToStart:
            self._start_error = (
                f'Не удалось запустить бинарник: {process.errorString() or "ошибка запуска"}')
            self._finish_action(-1)

    def _on_timeout(self):
        if not self._busy or self._process is None:
            return
        self._timed_out = True
        self._process.kill()

    def _on_process_finished(self, exit_code, _exit_status):
        if not self._busy or self._process is None:
            return
        process = self._process
        # Drain any output that arrived just before finished().
        try:
            data = _byte_value(process.readAllStandardOutput())
        except Exception:
            data = b''
        if data:
            text = data.decode('utf-8', errors='replace').replace('\r\n', '\n')
            if len(self._live_output) < MAX_LIVE_OUTPUT:
                self._live_output = (self._live_output + text)[:MAX_LIVE_OUTPUT]
        self._finish_action(int(exit_code))

    def _finish_action(self, exit_code):
        self._timeout.stop()
        process = self._process
        self._process = None
        if self._process_rgb_lock is not None:
            device_lock.release_rgb_lock(self._process_rgb_lock)
            self._process_rgb_lock=None
        if process is not None:
            try:
                process.deleteLater()
            except Exception:
                pass
        action = self._active_action
        label = ACTION_LABELS.get(action, action)
        command = format_command(self._active_command)
        output = self._live_output.strip()
        self._live_output = ''
        self._last_output = output
        self._last_exit_code = int(exit_code)
        cancelled = self._cancel_requested
        timed_out = self._timed_out
        start_error = self._start_error
        success = (exit_code == 0 and not cancelled and not timed_out
                   and not start_error)
        key = self._active_key
        if action == 'dry-run' and self._target == 'main' and 'Warning: SI ' in output:
            success = False
            start_error = 'SI несовместим с Main 7.2; выберите групповой native план и завершите SI до Main.'
        if action == 'dry-run' and success and self._image:
            known = native.KNOWN.get(self._image['sha256'])
            if known and known[0] in ('rf','dongle') and known[-1]=='legacy':
                success=False
                start_error='Непроверенный откат RF/приёмника заблокирован.'
            if self._target=='main':
                try:
                    identity=native.parse_inspect(output)
                except native.PlanError:
                    identity=None
                legacy_target=bool(known and known[0]=='main' and known[-1]=='legacy')
                if not identity or identity.kind!='rf' or identity.main not in ('7.1.5.4','7.2.2.8'):
                    success=False
                    start_error='Не подтверждены проводное устройство и исходная версия Main.'
                elif not legacy_target and (native._version(identity.si)<native._version('3.6.0.5')
                                            or native._version(identity.version)<native._version('1.0.4.8')):
                    success=False
                    start_error='Нужны совместимые RF и SI. Используйте групповой native план.'
                elif not legacy_target and not known and identity.main=='7.1.5.4':
                    success=False
                    start_error='Неподтверждённая версия Main: переход с 7.1 требует группового плана и локального манифеста.'
        if action == 'verify':
            self._verify_key = key if success else None
            if not success:
                self._dry_key = None
        elif action == 'dry-run':
            self._dry_key = key if success else None
            if not success:
                self._verify_key = None
        self._active_action = ''
        self._active_key = None
        self._active_command = []
        self._cancel_requested = False
        self._timed_out = False
        self._start_error = ''
        self._busy = False
        self._operation = ''
        self._preflight_error = ''

        if success:
            detail = output or 'Команда завершена без вывода.'
            self._append_journal(
                'ok', f'{label}: успешно', command=command,
                exit_code=exit_code, text=detail)
            if action == 'inspect':
                message = 'inspect завершён успешно.'
            elif action == 'verify':
                message = ('verify завершён успешно. Образ прошёл офлайн-проверку;'
                           ' теперь выполните dry run.')
            elif action == 'dry-run':
                message = ('dry run завершён успешно. Проверьте план; реальная '
                           'прошивка возможна только через видимый терминал '
                           'с родным подтверждением CLI.')
                if self._verify_key != key:
                    message += ' Сначала также успешно выполните verify.'
            else:
                message = f'{label} завершён успешно.'
            self._status = message
            self._error = ''
        elif cancelled:
            detail = output or 'Операция отменена пользователем.'
            self._append_journal(
                'warn', f'{label}: отменено', command=command,
                exit_code=exit_code, text=detail)
            self._status = f'{label}: операция отменена.'
            self._error = ''
        elif timed_out:
            detail = (output + '\n' if output else '') + (
                f'Превышено время ожидания команды {label}; процесс остановлен.')
            self._append_journal(
                'error', f'{label}: тайм-аут', command=command,
                exit_code=exit_code, text=detail)
            self._status = f'Ошибка {label}: превышено время ожидания.'
            self._error = f'Превышено время ожидания команды {label}.'
        else:
            detail = output or start_error or f'Команда завершилась с кодом {exit_code}.'
            last_line = ''
            for line in reversed(detail.splitlines()):
                if line.strip():
                    last_line = line.strip()
                    break
            if start_error:
                error_text = start_error
            elif last_line:
                error_text = last_line[:1000]
            else:
                error_text = f'Команда {label} завершилась с кодом {exit_code}.'
            self._append_journal(
                'error', f'{label}: ошибка', command=command,
                exit_code=exit_code, text=detail)
            self._status = f'Ошибка {label} (код {exit_code}): {error_text}'
            self._error = error_text
        self.outputChanged.emit()
        self.stateChanged.emit()
        if action.startswith('native-'):
            self._native_after(action,success,output)

    @Slot()
    def factoryMenu(self):
        if not self.legacyToolsAvailable:
            self._set_status(self.flashBlockedReason,self.flashBlockedReason)
            return
        if self._links_only or self._busy or self._pad_busy():
            return
        root = Path(__file__).resolve().parents[2]
        entry = root / 'factory' / 'factory-menu.py'
        if not entry.is_file():
            entry = root.parent / 'flydigi-vader5-factory-updater' / 'factory-menu.py'
        try:
            if not entry.is_file():
                raise FirmwareError('Не найден модуль перехода между версиями.')
            cmd = [sys.executable, '-B', str(entry)]
            if self._target == 'main' and self._binary and self._image:
                self._files_unchanged()
                cmd += [self.binaryPath, self.imagePath]
            windows = _platform_name().startswith('win')
            prefix = []
            if not windows:
                terminal = find_linux_terminal()
                if not terminal:
                    raise FirmwareError('Не найден терминал.')
                prefix = terminal
            self._launch_external(tuple(prefix + cmd), windows, len(prefix))
            self._set_status('Продолжите в терминале. Настройки заблокированы до его завершения.')
        except (FirmwareError, OSError) as exc:
            self._set_status(str(exc), str(exc))

    # -- real flash: explicit visible terminal launch --------------------
    @Slot()
    def startFlash(self):
        """Launch the real flash command in a visible interactive terminal.

        Never runs the CLI directly and never captures/forwards the native
        confirmation.  Requires successful verify + dry run for the exact
        current selection and target.
        """
        if self._links_only:
            self._set_status(
                'Режим только ссылок: локальный прошивальщик не запускается.',
                'Режим только ссылок: локальный запуск отключён.')
            return
        if self._busy or self._pad_busy():
            self._set_status('Дождитесь завершения текущей операции.')
            return
        if not self.canFlash:
            reason = self.flashBlockedReason or 'Предварительные проверки не выполнены.'
            self._set_status(f'Прошивка заблокирована: {reason}', reason)
            return
        try:
            self._files_unchanged()
            launch = prepare_flash_launch(
                self._binary['path'], self._target, self._image['path'],
                platform_name=_platform_name(), which=_which)
        except FirmwareError as error:
            self._invalidate_preflight()
            self._preflight_error = str(error)
            self._append_journal('error', 'Прошивка не запущена', text=str(error))
            self._set_status(f'Прошивка не запущена: {error}', str(error))
            self.stateChanged.emit()
            return

        display = format_command(launch.argv, _platform_name())
        try:
            self._launch_external(launch.argv, launch.new_console, launch.command_start)
        except Exception as error:
            message = f'Не удалось открыть терминал для прошивки: {error}'
            self._append_journal(
                'error', 'Прошивка не запущена', command=display,
                text=message)
            self._set_status(message, message)
            return

        # A real flash changes the device state: require fresh checks next time.
        self._invalidate_preflight()
        self._last_action = 'flash'
        self._last_exit_code = -1
        self._last_output = ''
        message = (
            f'Открыт видимый терминал для {self._target}. '
            'Подтверждение нужно ввести в самом терминале (родная проверка CLI). '
            'Приложение не вводит подтверждение и не выполняет запись в фоне.'
        )
        if launch.uses_sudo:
            message += ' Для Linux Main в терминале запрашивается sudo.'
        self._append_journal(
            'flash', f'Реальная прошивка {self._target}: открыт терминал',
            command=display, text=(
                f"{message}\nОбраз: {self._image['name']}\n"
                f"SHA-256: {self._image['sha256']}\n"
                'CLI самостоятельно проверит устройство и запросит ввод '
                'подтверждения до записи.'))
        self.outputChanged.emit()
        self._set_status(message)

    # -- journal ----------------------------------------------------------
    @Slot()
    def clearJournal(self):
        self._journal.clear()
        self.journalChanged.emit()
