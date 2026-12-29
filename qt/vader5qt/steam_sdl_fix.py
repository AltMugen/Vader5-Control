"""Opt-in per-user Steam SDL override. No system or Steam files are modified.

The library is never loaded to determine its revision. The launcher bypasses
an override if the Steam SDL or pinned artifacts change after installation.
"""
from dataclasses import dataclass
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import tempfile
import time

SOURCE = 'c53ff74f24a450f4e6526499673426ab78b2f15d'
PATCHES = ('flydigi-upstream:03d2d4224bccab7a52745e262b6cc8675dfc1cfd:sha256:541d917832388f4998e4ee119b55f9fa46632e359f5cc1c1d1a808a23e0518bc',)
AFFECTED = 'SDL-release-3.4.0-2139-gc53ff74f2'
PATCHED_REVISION = 'Vader5-SDL-3.5.0-c53ff74f2-03d2d422'
# Populated after the independently verified portable build. Never trust
# arbitrary hashes declared by a downloaded manifest.
PINS = {'steam-sdl-loader.so': 'a0086f075ea7c27d9d0659e469aedb7420632e5c14436bb21a6c45c65d8bffb0', 'steam-sdl-loader.c': '1a025b26292b005f00b32bf2cfc567ffe247ddd0797538284930a9ee249640d8', 'SDL-LICENSE.txt': '1c040b8271b37e5076359f8fd54240e371114112924d2df81ef87c7d6a1dfdfd', 'libSDL3.so.0': '0361d95a67cf5adcfdd0289508eec13d3dd176d50dfbcb03fa41d182e487020a', 'BUILD-SOURCE.txt': 'c9e16239bbe33409783b797bbd377e546f4dd68f98641a928ccc54ad28ca9a01'}
MANIFEST_SHA = '277fca794f75d939d62a5da56097395b05809cbf8f3d2b35aabdf61f184ad49a'
MAX_FILE = 64 * 1024 * 1024
MAX_TEXT = 256 * 1024
REVISION = re.compile(rb'(?<=\x00)(?:SDL-(?:release-)?\d+\.\d+\.\d+-[A-Za-z0-9.\-]+|Vader5-SDL-[A-Za-z0-9.\-]+)(?=\x00)')


class FixError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bytes_file(path, limit=MAX_FILE):
    s = path.stat()
    if not stat.S_ISREG(s.st_mode) or s.st_size > limit:
        raise FixError('Неожиданный формат файла Steam SDL.')
    with path.open('rb') as file:
        raw = file.read(limit + 1)
    if len(raw) > limit:
        raise FixError('Неожиданный формат файла Steam SDL.')
    return raw


def revision(raw):
    matches = set(REVISION.findall(raw))
    return next(iter(matches)).decode('ascii') if len(matches) == 1 else ''


@dataclass(frozen=True)
class FileState:
    data: bytes | None
    mode: int = 0

    def to_json(self):
        return {'data': base64.b64encode(self.data).decode('ascii') if self.data is not None else None,
                'mode': self.mode}

    @classmethod
    def from_json(cls, value):
        if set(value) != {'data', 'mode'} or type(value['mode']) is not int or not 0 <= value['mode'] <= 0o777:
            raise ValueError('bad receipt')
        data = None if value['data'] is None else base64.b64decode(value['data'], validate=True)
        if data is not None and len(data) > MAX_TEXT:
            raise ValueError('bad receipt')
        return cls(data, value['mode'])


def file_state(path):
    try:
        s = path.lstat()
    except FileNotFoundError:
        return FileState(None)
    if not stat.S_ISREG(s.st_mode):
        raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
    # Refuse special mode bits and non-user files rather than altering them.
    if s.st_uid != os.getuid() or s.st_mode & (stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX):
        raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
    return FileState(bytes_file(path, MAX_TEXT), stat.S_IMODE(s.st_mode))


def quote_desktop(path):
    return '"' + str(path).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$') + '"'


def route_desktop(raw, launcher, steam_exe):
    """Change only the direct Steam executable token; preserve other actions."""
    text = raw.decode('utf-8')
    targets = ('steam', str(steam_exe), quote_desktop(steam_exe), str(launcher), quote_desktop(launcher))
    # Desktop Exec env prefixes used by distros (e.g. extest) are preserved
    # byte-for-byte; never replace a token in arguments or shell scripts.
    expr = re.compile(r'^Exec=((?:env(?:\s+[A-Za-z_][A-Za-z_0-9]*=(?:[^\s"\']+|"[^"\n]*"))+\s+)?)(?:' +
                      '|'.join(re.escape(x) for x in sorted(set(targets), key=len, reverse=True)) + r')(?=\s|$)')
    current_section = ''
    main_ok = False
    lines = []
    for line in text.splitlines(keepends=True):
        rawline = line.rstrip('\r\n')
        if rawline.startswith('['):
            current_section = rawline
        if current_section == '[Desktop Entry]' and rawline.startswith('DBusActivatable=') and rawline.split('=', 1)[1].strip().lower() == 'true':
            raise FixError('Пользовательский ярлык Steam не поддерживается; ничего не перезаписано.')
        if rawline.startswith('Exec='):
            match = expr.match(rawline)
            if match:
                if current_section == '[Desktop Entry]':
                    main_ok = True
                line = 'Exec=' + match[1] + quote_desktop(launcher) + line[match.end():]
            elif current_section == '[Desktop Entry]':
                raise FixError('Пользовательский ярлык Steam не поддерживается; ничего не перезаписано.')
        lines.append(line)
    if not main_ok:
        raise FixError('Не найден обычный ярлык запуска Steam.')
    return ''.join(lines).encode('utf-8')


def neutral_wrapper(exe):
    return ('#!/usr/bin/env bash\n# Vader5 Control: Steam stock launcher (no SDL override).\nexec ' + shlex.quote(str(exe)) + ' "$@"\n').encode()


def legacy_wrappers(home, root):
    driver = home / '.local/share/vader5-driver/sdl'
    q = lambda p: shlex.quote(str(p))
    legacy = ('''#!/usr/bin/env bash
# Vader5 Steam launcher.
set -euo pipefail
export VADER5_STEAM_ROOT=%s
export VADER5_PRIVATE_SDL=%s
loader=%s
export LD_PRELOAD="${LD_PRELOAD:+$LD_PRELOAD:}$loader"
exec /usr/bin/steam "$@"
''' % (q(root), q(driver/'steam64/libSDL3.so.0'), q(driver/'steam-sdl-loader.so'))).encode()
    modern = ('''#!/usr/bin/env bash
# Installed by Vader5; no process is kept running outside Steam.
set -euo pipefail
export VADER5_STEAM_ROOT=%s
modern=%s
legacy=%s
if [[ -r "$modern" ]]; then
    export VADER5_PRIVATE_SDL="$modern"
else
    export VADER5_PRIVATE_SDL="$legacy"
fi
loader=%s
export LD_PRELOAD="${LD_PRELOAD:+$LD_PRELOAD:}$loader"
exec /usr/bin/steam "$@"
''' % (q(root), q(driver/'steam-modern/libSDL3.so.0'), q(driver/'steam64/libSDL3.so.0'), q(driver/'steam-sdl-loader.so'))).encode()
    return {legacy: 'legacy', legacy.replace(b'# Vader5 Steam launcher.',b'# Installed by Vader5; no process is kept running outside Steam.'): 'legacy', modern: 'modern'}


def managed_wrapper(exe, root, runtime, stock, stock_hash, directory, pins):
    q = lambda p: shlex.quote(str(p))
    # Fail closed without modifying files if Valve updates SDL or an artifact
    # goes missing. Hash comparison in the launcher uses trusted coreutils,
    # never executes the SDL library merely to check a version.
    return ('''#!/usr/bin/env bash
# Vader5 Control: scoped Steam SDL override.
set -u
check_hash() {
    local actual
    [[ -r "$1" && -x /usr/bin/sha256sum ]] || return 1
    actual=$(/usr/bin/sha256sum < "$1") || return 1
    [[ "${actual%%%% *}" == "$2" ]]
}
stock_identity() {
    local data dev ino size ms mt cs ct mn cn
    data=$(LC_ALL=C /usr/bin/stat -L -c '%%d|%%i|%%s|%%Y|%%y|%%Z|%%z' -- "$1") || return 1
    IFS='|' read -r dev ino size ms mt cs ct <<< "$data"
    mn=${mt#*.}; mn=${mn%%%% *}
    cn=${ct#*.}; cn=${cn%%%% *}
    [[ "$mn" =~ ^[0-9]{9}$ && "$cn" =~ ^[0-9]{9}$ ]] || return 1
    printf '%%s:%%s:%%s:%%s:%%s:%%s:%%s' "$dev" "$ino" "$size" "$ms" "$((10#$mn))" "$cs" "$((10#$cn))"
}
stock_before=$(stock_identity %s) || stock_before=''
if [[ -n "$stock_before" ]] && check_hash %s %s &&
   stock_after=$(stock_identity %s) && [[ "$stock_before" == "$stock_after" ]] &&
   check_hash %s %s && check_hash %s %s; then
    export VADER5_STEAM_ROOT=%s
    export VADER5_STEAM_RUNTIME=%s
    export VADER5_PRIVATE_SDL=%s
    loader=%s
    export LD_PRELOAD="${LD_PRELOAD:+$LD_PRELOAD:}$loader"
fi
exec %s "$@"
''' % tuple(q(x) for x in (stock, stock, stock_hash, stock, directory/'libSDL3.so.0', pins['libSDL3.so.0'],
              directory/'steam-sdl-loader.so', pins['steam-sdl-loader.so'], root, runtime,
              directory/'libSDL3.so.0', directory/'steam-sdl-loader.so', exe))).encode()


class SteamFix:
    def __init__(self, *, home=None, data_home=None, data_dirs=None, exe_candidates=None, proc=None, artifact_dir=None, pins=None, manifest_sha=None, identity=None, affected=None):
        self.home = Path(home or Path.home()).resolve()
        self.data = Path(data_home or os.environ.get('XDG_DATA_HOME', self.home/'.local/share')).absolute()
        self.data_dirs = list(data_dirs if data_dirs is not None else os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':'))
        self.exes = tuple(Path(p) for p in (exe_candidates if exe_candidates is not None else ['/usr/bin/steam','/usr/games/steam']))
        self.proc = Path(proc or '/proc')
        self.artifacts = Path(artifact_dir or Path(__file__).resolve().parents[1]/'steam-sdl')
        self.pins = dict(PINS if pins is None else pins)
        self.manifest_sha = MANIFEST_SHA if manifest_sha is None else manifest_sha
        self.identity = identity if identity is not None else {
            'schema':1, 'source':SOURCE, 'patches':list(PATCHES), 'revision':PATCHED_REVISION,
            'platform':'linux-x86_64', 'glibc_max':'2.27', 'files':self.pins}
        self.patched_revision = self.identity.get('revision')
        self.affected = AFFECTED if affected is None else affected
        self.launcher = self.home/'.local/bin/steam'
        self.desktop = self.data/'applications/steam.desktop'
        self.state = self.data/'vader5-control/steam-sdl'
        self.receipt = self.state/'receipt.json'

    def _safe_parent(self, path, *, create=False):
        # No writes through symlinked user dirs, nor outside the user's
        # canonical home. Unusual XDG roots remain read-only/unsupported.
        try:
            relative = path.parent.relative_to(self.home)
        except ValueError:
            raise FixError('Каталог пользовательских данных Steam не поддерживается.')
        current = self.home
        for part in relative.parts:
            current /= part
            try:
                s = current.lstat()
            except FileNotFoundError:
                if create:
                    current.mkdir(mode=0o700)
                continue
            if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid():
                raise FixError('Каталог пользовательских данных Steam не поддерживается.')

    def _write(self, path, before, after):
        self._safe_parent(path, create=after.data is not None)
        if file_state(path) != before:
            raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
        if before == after:
            return
        if after.data is None:
            path.unlink()
            return
        fd, tmp = tempfile.mkstemp(prefix='.'+path.name+'-', dir=path.parent)
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(after.data); f.flush(); os.fsync(f.fileno())
                os.fchmod(f.fileno(), after.mode)
            if file_state(path) != before:
                raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
            os.replace(tmp, path)
        finally:
            try: os.unlink(tmp)
            except FileNotFoundError: pass

    def _steam_running(self):
        try:
            if not self.proc.is_dir():
                raise FixError('Не удалось проверить запуск Steam.')
            for path in self.proc.glob('[0-9]*/comm'):
                try:
                    name = path.read_text().strip().lower()
                except OSError:
                    continue
                if name in ('steam','steamwebhelper','steamservice') or name.startswith('steam-runtime'):
                    return True
        except OSError as error:
            raise FixError('Не удалось проверить запуск Steam.') from error
        return False

    def _native(self):
        exe = next((p for p in self.exes if p.is_file() and os.access(p,os.X_OK)),None)
        roots = (self.data/'Steam', self.home/'.local/share/Steam', self.home/'.steam/steam', self.home/'.steam/root')
        candidates = {}
        for path in roots:
            root = path.resolve()
            for runtime in ('steamrt64','ubuntu12_64'):
                stock = root/runtime/'libSDL3.so.0'
                if (root/runtime/'steam').is_file() and stock.is_file():
                    candidates[root] = (runtime,stock)
                    break
        if exe is None or not candidates:
            if (self.home/'.var/app/com.valvesoftware.Steam').exists():
                raise FixError('Flatpak Steam не поддерживается этой кнопкой.')
            raise FixError('Обычная установка Steam не найдена.')
        if len(candidates) != 1:
            raise FixError('Найдено несколько установок Steam; автоматический выбор отключён.')
        root,(runtime,stock) = next(iter(candidates.items()))
        raw=bytes_file(stock)
        return exe,root,runtime,stock,revision(raw),sha(raw)

    def _bundle(self):
        if set(self.pins) != {'libSDL3.so.0','steam-sdl-loader.so','steam-sdl-loader.c','SDL-LICENSE.txt','BUILD-SOURCE.txt'}:
            raise FixError('Пакет исправления Steam SDL недоступен.')
        try:
            manifest_raw=bytes_file(self.artifacts/'manifest.json',MAX_TEXT)
            if sha(manifest_raw)!=self.manifest_sha: raise ValueError('manifest pin')
            manifest=json.loads(manifest_raw)
            if (manifest != self.identity or set(manifest) != {'schema','source','patches','revision','platform','glibc_max','files'}
                or type(manifest.get('schema')) is not int or manifest['schema'] != 1
                or not isinstance(manifest.get('source'),str) or not re.fullmatch(r'[a-f0-9]{40}',manifest['source'])
                or not isinstance(manifest.get('patches'),list) or not manifest['patches']
                or any(not isinstance(p,str) or len(p)>256 for p in manifest['patches'])
                or not isinstance(self.patched_revision,str) or not re.fullmatch(r'Vader5-SDL-[A-Za-z0-9.\-]+',self.patched_revision)
                or manifest.get('platform')!='linux-x86_64' or manifest.get('glibc_max')!='2.27' or manifest.get('files') != self.pins):
                raise ValueError('manifest')
            raws={name:bytes_file(self.artifacts/name) for name in self.pins}
            if any(sha(raws[name]) != expected for name,expected in self.pins.items()) or revision(raws['libSDL3.so.0']) != self.patched_revision:
                raise ValueError('pin')
            if any(raws[name][:5] != b'\x7fELF\x02' for name in ('libSDL3.so.0','steam-sdl-loader.so')):
                raise ValueError('ELF')
            return raws
        except (OSError,ValueError,TypeError) as error:
            raise FixError('Пакет исправления Steam SDL не прошёл проверку.') from error

    def _receipt(self):
        self._safe_parent(self.receipt)
        original=file_state(self.receipt)
        if original.data is None:
            return original,None
        try:
            rec=json.loads(original.data)
            if rec['schema']!=1 or rec['phase'] not in ('pending','active') or rec['runtime'] not in ('steamrt64','ubuntu12_64') or not isinstance(rec['root'],str) or not isinstance(rec['exe'],str):
                raise ValueError('receipt')
            for group in ('before','after','restore'):
                if set(rec[group])!={'launcher','desktop'}: raise ValueError('receipt')
                for name in rec[group]: FileState.from_json(rec[group][name])
            for name in ('stock_sha','artifact_sha','loader_sha'):
                if not re.fullmatch(r'[a-f0-9]{64}',rec[name]): raise ValueError('receipt')
            return original,rec
        except (ValueError,KeyError,TypeError) as error:
            raise FixError('Запись установки Steam SDL повреждена; изменения отключены.') from error

    def _current(self):
        self._safe_parent(self.launcher);self._safe_parent(self.desktop)
        return {'launcher':file_state(self.launcher),'desktop':file_state(self.desktop)}

    @staticmethod
    def _group(rec,group): return {k:FileState.from_json(v) for k,v in rec[group].items()}
    @staticmethod
    def _encode(states): return {k:v.to_json() for k,v in states.items()}

    def _desktop_source(self,current):
        if current.data is not None: return current
        for folder in self.data_dirs:
            if not folder: continue
            path=Path(folder)/'applications/steam.desktop'
            if path.is_file(): return FileState(bytes_file(path,MAX_TEXT),0o644)
        return FileState(None)

    def _legacy(self,current,exe,root):
        return legacy_wrappers(self.home,root).get(current.data)

    def inspect(self):
        result={'state':'check','revision':'','running':False,'install':False,'restore':False,'message':'','patchPresent':None}
        try:
            current=self._current();_,rec=self._receipt()
            result['patchPresent']=bool(rec or (current['launcher'].data and b'VADER5_PRIVATE_SDL' in current['launcher'].data))
            try:
                exe,root,runtime,stock,rev,digest=self._native()
            except FixError:
                if rec and (current==self._group(rec,'after') or (rec['phase']=='pending' and all(current[k] in (self._group(rec,'before')[k],self._group(rec,'after')[k]) for k in current))):
                    result.update(state='changed',running=self._steam_running(),message='Обычная установка Steam не найдена. Можно восстановить ярлык.',restore=True)
                    return result
                raise
            result.update(revision=rev or '—',running=self._steam_running())
            eligible=rev==self.affected
            available=False
            if eligible:
                try: self._bundle();available=True
                except FixError: pass
            if rec:
                after=self._group(rec,'after'); before=self._group(rec,'before')
                if (rec['phase']=='active' and current!=after) or (rec['phase']=='pending' and any(current[k] not in (after[k],before[k]) for k in current)):
                    raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
                result['restore']=True
                if rec['phase']=='pending': result.update(state='interrupted',message='Незавершённая установка. Можно восстановить ярлык.')
                elif not eligible or rec['stock_sha']!=digest or rec['runtime']!=runtime or rec['root']!=str(root) or rec['exe']!=str(exe):
                    result.update(state='changed',message='Steam обновил SDL. При следующем полном запуске фикс не загрузится.')
                    result['install']=available
                else:
                    directory=self.state/'artifacts'/sha((rec['artifact_sha']+rec['loader_sha']).encode())[:16]
                    installed=(directory/'libSDL3.so.0').is_file() and (directory/'steam-sdl-loader.so').is_file()
                    if installed:
                        installed=sha(bytes_file(directory/'libSDL3.so.0'))==rec['artifact_sha'] and sha(bytes_file(directory/'steam-sdl-loader.so'))==rec['loader_sha']
                    own=installed and rec['artifact_sha']==self.pins.get('libSDL3.so.0') and rec['loader_sha']==self.pins.get('steam-sdl-loader.so')
                    result.update(state='installed' if own else 'update',message='Исправление установлено.' if own else 'Доступно обновление исправления Steam SDL.')
                    result['install']=available and not own
                    if own: result['activeRevision']=self.patched_revision
            else:
                legacy=self._legacy(current['launcher'],exe,root)
                if legacy:
                    driver=self.home/'.local/share/vader5-driver/sdl'
                    lib=driver/'steam-modern/libSDL3.so.0' if legacy=='modern' and (driver/'steam-modern/libSDL3.so.0').is_file() else driver/'steam64/libSDL3.so.0'
                    active=''
                    if lib.is_file():
                        try: active=revision(bytes_file(lib))
                        except (OSError,FixError): pass
                    result.update(state='legacy',message='Настроен предыдущий фикс Vader5.',restore=True,install=available,activeRevision=active)
                elif current['launcher'].data not in (None,neutral_wrapper(exe)):
                    raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
                elif eligible:
                    result.update(state='available' if available else 'unavailable',message='Для этой версии доступно временное исправление.' if available else 'Пакет исправления Steam SDL недоступен.',install=available)
                elif rev==self.patched_revision and digest==self.pins.get('libSDL3.so.0'):
                    result.update(state='compatible',message='Эта сборка SDL уже совместима; исправление не требуется.')
                else:
                    result.update(state='unknown',message='Эта версия SDL не проверена; исправление не предлагается.')
        except (OSError,FixError,ValueError) as error:
            result.update(state='unavailable',message=str(error) if isinstance(error,FixError) else 'Не удалось прочитать данные Steam SDL.',install=False,restore=False)
        return result

    def _lock(self):
        import fcntl
        path=self.state/'operation.lock';self._safe_parent(path,create=True)
        fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            os.close(fd);raise FixError('Исправление Steam SDL уже изменяется.')
        return fd

    def _set_receipt(self,before,rec):
        data=None if rec is None else json.dumps(rec,ensure_ascii=True,sort_keys=True).encode()+b'\n'
        if data is not None and len(data)>MAX_TEXT:
            raise FixError('Резервная копия ярлыка Steam слишком велика.')
        self._write(self.receipt,before,FileState(data,0o600 if data is not None else 0))

    def apply(self,action):
        if action not in ('install','restore'): raise ValueError('action')
        if self._steam_running(): raise FixError('Сначала полностью закройте Steam.')
        fd=self._lock()
        try:
            if self._steam_running(): raise FixError('Сначала полностью закройте Steam.')
            current=self._current();old_receipt,rec=self._receipt()
            paths={'launcher':self.launcher,'desktop':self.desktop}
            if action=='restore':
                if rec:
                    expected=self._group(rec,'after');before=self._group(rec,'before')
                    if any(current[k] != expected[k] and (rec['phase']!='pending' or current[k]!=before[k]) for k in current):
                        raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
                    restore=self._group(rec,'restore')
                    if self._steam_running(): raise FixError('Сначала полностью закройте Steam.')
                    recovery={**rec,'phase':'pending','before':self._encode(current),'after':self._encode(restore)}
                    self._set_receipt(old_receipt,recovery)
                    pending=file_state(self.receipt)
                    for key,path in paths.items(): self._write(path,current[key],restore[key])
                    self._set_receipt(pending,None)
                    return self.inspect()
                exe,root,runtime,stock,rev,digest=self._native()
                if self._legacy(current['launcher'],exe,root):
                    # Remove only the precisely recognized old V5 route. Keep
                    # existing desktop and a copy of the pre-migration wrapper.
                    backup=self.state/f'legacy-before-restore-{time.time_ns()}.json'
                    self._write(backup,FileState(None),FileState(json.dumps(self._encode(current)).encode(),0o600))
                    if self._steam_running(): raise FixError('Сначала полностью закройте Steam.')
                    self._write(self.launcher,current['launcher'],FileState(neutral_wrapper(exe),0o755))
                else: raise FixError('Исправление Steam SDL не установлено этой программой.')
                return self.inspect()
            exe,root,runtime,stock,rev,digest=self._native()
            if rev!=self.affected: raise FixError('Эта версия SDL не проверена; исправление не предлагается.')
            raws=self._bundle()
            if rec:
                if rec['phase']!='active' or current!=self._group(rec,'after'):
                    raise FixError('Незавершённая установка. Можно восстановить ярлык.')
                restore=self._group(rec,'restore')
            elif self._legacy(current['launcher'],exe,root):
                restore=dict(current,launcher=FileState(neutral_wrapper(exe),0o755))
            elif current['launcher'].data in (None,neutral_wrapper(exe)):
                restore=current
            else: raise FixError('Пользовательский ярлык Steam изменён; ничего не перезаписано.')
            source=self._desktop_source(current['desktop'])
            desktop=FileState(route_desktop(source.data,self.launcher,exe),source.mode) if source.data is not None else current['desktop']
            directory=self.state/'artifacts'/sha((self.pins['libSDL3.so.0']+self.pins['steam-sdl-loader.so']).encode())[:16]
            for name,raw in raws.items():
                path=directory/name; self._safe_parent(path,create=True)
                if path.exists():
                    if sha(bytes_file(path))!=self.pins[name] or path.is_symlink(): raise FixError('Пакет исправления Steam SDL не прошёл проверку.')
                else: self._write(path,FileState(None),FileState(raw,0o755 if name.endswith(('.so','.0')) else 0o644))
            if self._native()!=(exe,root,runtime,stock,rev,digest) or self._steam_running() or self._current()!=current:
                raise FixError('Состояние Steam изменилось; проверьте его заново.')
            after={'launcher':FileState(managed_wrapper(exe,root,runtime,stock,digest,directory,self.pins),0o755),'desktop':desktop}
            new={'schema':1,'phase':'pending','runtime':runtime,'root':str(root),'exe':str(exe),'stock_sha':digest,'artifact_sha':self.pins['libSDL3.so.0'],
                 'loader_sha':self.pins['steam-sdl-loader.so'],'before':self._encode(current),'after':self._encode(after),'restore':self._encode(restore)}
            # Keep the actual pre-change state even after a later restoration
            # removes the active receipt (notably for old Vader5 migration).
            backup=self.state/f'before-install-{time.time_ns()}.json'
            backup_raw=json.dumps({'before':self._encode(current),'restore':self._encode(restore)},sort_keys=True).encode()+b'\n'
            if len(backup_raw)>MAX_TEXT: raise FixError('Резервная копия ярлыка Steam слишком велика.')
            self._write(backup,FileState(None),FileState(backup_raw,0o600))
            self._set_receipt(old_receipt,new)
            pending=file_state(self.receipt)
            try:
                for key,path in paths.items(): self._write(path,current[key],after[key])
                new['phase']='active';self._set_receipt(pending,new)
            except Exception:
                # Roll back only our own exact bytes, retaining a pending
                # recovery receipt if anything else changed meanwhile.
                for key,path in paths.items():
                    if file_state(path)==after[key]:self._write(path,after[key],current[key])
                if self._current()==current:self._write(self.receipt,file_state(self.receipt),old_receipt)
                raise
            return self.inspect()
        finally:
            os.close(fd)
