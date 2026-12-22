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
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import threading
import time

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
        info = os.stat(expanded)
    except OSError as error:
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

    def __init__(self, parent=None, *, terminal_state_dir=None):
        super().__init__(parent)
        config = (os.environ.get('LOCALAPPDATA') if os.name == 'nt' else os.environ.get('XDG_CONFIG_HOME'))
        fallback = 'AppData/Local' if os.name == 'nt' else '.config'
        self._terminal_dir = (Path(terminal_state_dir) if terminal_state_dir is not None else
                              Path(config or Path.home() / fallback) / 'vader5-control' / 'active-terminal')
        self._bridge = None
        self._external = False
        self._binary = None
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

    def _finish_external(self, code):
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
        self._external = self._busy = False
        self._operation = ''
        self._last_exit_code = int(code) if code is not None else -1
        self._invalidate_preflight()
        if code is None:
            message = 'Перезапуск подтверждён. Состояние прошивки неизвестно; сначала выполните inspect.'
        else:
            message = f'Терминал завершён (код {code}). Считайте устройство и проверьте состояние.'
        self._append_journal('ok' if code == 0 else 'warning', message, exit_code=code)
        self._set_status(message, '' if code == 0 else message)
        self.stateChanged.emit()

    def _poll_external(self):
        marker = self._active_marker()
        if marker is not None:
            try:
                done = json.loads((self._terminal_dir / 'done.json').read_text(encoding='utf-8'))
                if (isinstance(done, dict) and done.get('token') == marker['token'] and
                        type(done.get('exit_code')) is int):
                    self._finish_external(done['exit_code'])
                    return
            except (OSError, ValueError):
                pass
        # Missing or malformed completion is not success. Keep the lock.
        self.stateChanged.emit()

    def _launch_external(self, argv, new_console, command_start):
        if self._busy or self._pad_busy():
            raise FirmwareError('Дождитесь завершения текущей операции.')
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
        try:
            with (self._terminal_dir / 'active.json').open('x', encoding='utf-8') as stream:
                json.dump({'token': token, 'boot_id': self._boot_id(),
                           'monotonic': time.monotonic()}, stream)
            worker = str(Path(__file__).with_name('terminal_worker.py').resolve())
            wrapped = (*argv[:command_start], sys.executable, '-B', worker,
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
        return (not self._links_only and not self._busy and not self._pad_busy()
                and self._binary is not None and self._image is not None
                and self.preflightValid)

    @Property(str, notify=stateChanged)
    def flashBlockedReason(self):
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
        process.start(self._binary['path'], [str(item) for item in args])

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

    @Slot()
    def factoryMenu(self):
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
