"""Windows-only adapter for the bundled, exact-build Steam SDL guard.

No Steam process is stopped or started. The guard owns all file changes
and authenticates the Steam binaries again immediately before replacement.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from .steam_sdl_fix import FixError

PINS = {
    'steam-sdl-fix.exe': 'b63ce61eaa777d1342e63951b0f732627be11a5a7c81ccaa81fd39e831a3a8e6',
    'SDL3-experimental.dll': '63d7ce3d7b82e7e81bfc096a151924c272ecff2b2b457e323a8e1fffb57a559d',
    'SDL3-merged.dll': 'f72f92ecb5e4e7a2ef0c15778948c58857f146adb87abd2978936cf82d28c431',
}
SDL_FAMILY = 'c53ff74f2'
PROCESSES = (b'steam.exe', b'steamwebhelper.exe', b'steamerrorreporter.exe',
             b'steamerrorreporter64.exe', b'gameoverlayui.exe', b'gameoverlayui64.exe')

def steam_roots():
    import winreg
    candidates = []
    for hive, key, value, view in (
        (winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath', 0),
        (winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamExe', 0),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\Valve\Steam', 'InstallPath', winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\Valve\Steam', 'InstallPath', winreg.KEY_WOW64_64KEY),
    ):
        try:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as k:
                p, typ = winreg.QueryValueEx(k, value)
                if typ in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) and isinstance(p, str):
                    path = Path(os.path.expandvars(p))
                    candidates.append(path.parent if value == "SteamExe" else path)
        except OSError:
            pass
    for v in ('ProgramFiles(x86)', 'ProgramFiles'):
        if os.environ.get(v):
            candidates.append(Path(os.environ[v])/'Steam')
    unique = {}
    for p in candidates:
        if p.is_absolute() and (p/'steam.exe').is_file():
            unique.setdefault(os.path.normcase(os.path.normpath(str(p))), p)
    return list(unique.values())

def steam_running():
    # Windows system executable, not an arbitrary PATH executable.
    system = os.environ.get('SystemRoot')
    if not system or not Path(system).is_absolute():
        raise OSError('SystemRoot unavailable')
    result = subprocess.run([str(Path(system)/'System32'/'tasklist.exe'), '/FO', 'CSV', '/NH'],
                            capture_output=True, timeout=12, creationflags=0x08000000)
    if result.returncode or not result.stdout.strip():
        raise OSError('tasklist failed')
    data = result.stdout.lower().replace(b'\x00', b'')
    return any(b'"'+p+b'"' in data for p in PROCESSES)

class WindowsSteamFix:
    def __init__(self, *, artifact_dir=None, roots=None, running=None, runner=None, pins=None):
        self.artifacts = Path(artifact_dir or Path(__file__).resolve().parents[1]/'steam-sdl-windows')
        self.roots = roots or steam_roots
        self.running = running or steam_running
        self.runner = runner or self._run
        self.pins = dict(PINS if pins is None else pins)

    def _bundle(self):
        for name, digest in self.pins.items():
            f = self.artifacts/name
            if not f.is_file() or f.stat().st_size > 64*1024*1024:
                raise FixError('Пакет исправления Steam SDL недоступен.')
            if hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                raise FixError('Пакет исправления Steam SDL не прошёл проверку.')

    def _root(self):
        roots = self.roots()
        if not roots:
            raise FixError('Обычная установка Steam не найдена.')
        if len(roots) != 1:
            raise FixError('Найдено несколько установок Steam; автоматический выбор отключён.')
        return roots[0]

    def _run(self, args):
        return subprocess.run([str(self.artifacts/'steam-sdl-fix.exe'), *args],
                              capture_output=True, timeout=45, creationflags=0x08000000,
                              encoding='utf-8', errors='replace')

    def inspect(self):
        state = {'state':'unsupported', 'revision':'', 'activeRevision':'', 'running':False,
                 'install':False, 'restore':False, 'message':'', 'detail':'', 'patchPresent':None}
        try:
            self._bundle()
            root = self._root()
            # This marker is only a conservative visibility hint. It never
            # replaces the guard's hash/ABI/receipt qualification.
            try:
                dll = root/'SDL3.dll'
                if dll.is_file() and not dll.is_symlink() and dll.stat().st_size <= 64*1024*1024:
                    state['patchPresent'] = b'Vader5-SDL-' in dll.read_bytes()
            except OSError:
                pass
            result = self.runner(['inspect','-steam-root',str(root)])
            fields = dict(line.split(': ',1) for line in result.stdout.splitlines() if ': ' in line)
            state.update(revision=fields.get('Revision',''), detail=(result.stderr.strip()[:500] if result.returncode else ''))
            try:
                state['running'] = bool(self.running())
            except (OSError, subprocess.SubprocessError):
                state.update(running=True, message='Не удалось проверить запуск Steam.')
                return state
            if result.returncode or fields.get('Win64 SDL export ABI qualified') != 'true':
                state['message'] = 'SDL Steam несовместима с этим исправлением.'
                return state
            current = fields.get('State')
            if current in ('stock','stock-compatible'):
                state.update(state='available', install=True, patchPresent=False,
                             message=('Совместимые экспорты SDL; доступен экспериментальный фикс.' if current == 'stock-compatible' else 'Для этой версии доступно временное исправление.'))
            elif current == 'experimental':
                state.update(state='installed', restore=True, patchPresent=True, message='Исправление установлено.')
            elif current in ('merged','experimental-v1'):
                state.update(state='legacy', restore=True, patchPresent=True,
                             message='Для обновления сначала верните штатную SDL.')
            else:
                state['message'] = 'SDL Steam несовместима с этим исправлением.'
            return state
        except FixError as e:
            state['message'] = str(e)
            if str(e) == 'Обычная установка Steam не найдена.':
                state['patchPresent'] = False
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            state.update(message='Не удалось прочитать данные Steam SDL.', detail=str(e)[:500])
        return state

    def apply(self, action):
        state = self.inspect()
        if action not in ('install','restore') or not state.get(action):
            raise FixError('Состояние Steam изменилось; проверьте его заново.')
        if state['running']:
            raise FixError('Сначала полностью закройте Steam.')
        root = self._root()
        self._bundle()
        args = (['apply','-steam-root',str(root),'-variant','experimental','-confirm','APPLY-STEAM-SDL']
                if action == 'install' else
                ['restore','-steam-root',str(root),'-confirm','RESTORE-STEAM-SDL'])
        result = self.runner(args)
        value = self.inspect()
        if result.returncode:
            value.update(message='Не удалось изменить SDL Steam. Ничего не повторяйте вслепую.',
                         detail=(result.stderr or result.stdout).strip()[:500])
        elif value['state'] != ('installed' if action == 'install' else 'available'):
            value.update(message='Состояние Steam изменилось; проверьте его заново.')
        elif action == 'restore':
            value.update(message='Штатная SDL Steam восстановлена.')
        return value
