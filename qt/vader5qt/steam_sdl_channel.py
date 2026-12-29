"""Independent, signed Steam SDL catalog, containing only fixed-format assets.

No catalog URL, extra executable, or runtime command is programmable remotely.
A catalog is a publisher-signed policy and artifact inventory; only an explicit
user action changes Steam. Retain the verified old packages for offline rollback.
"""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from . import steam_sdl_fix, steam_sdl_windows
from .steam_sdl_channel_key import PUBLIC_KEY_N, PUBLIC_KEY_E

REPO = 'https://github.com/AltMugen/Vader5-Control/releases/download/'
CHANNEL_PREFIX = REPO + 'steam-sdl-channel/'
CATALOG_URL = CHANNEL_PREFIX + 'catalog.json'
MAX_CATALOG = 128 * 1024
MAX_BUNDLE = 64 * 1024 * 1024
BUNDLED_VERSION = 1
PLATFORMS = ('linux-x86_64', 'windows-x64')
FILES = {
    'linux-x86_64': frozenset(steam_sdl_fix.PINS) | {'manifest.json'},
    'windows-x64': frozenset(steam_sdl_windows.PINS),
}
HASH = re.compile(r'[a-f0-9]{64}')
REVISION = re.compile(r'SDL-(?:release-)?[0-9]+\.[0-9]+\.[0-9]+-[A-Za-z0-9.\-]+')
SHA256_DER = bytes.fromhex('3031300d060960864801650304020105000420')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError('duplicate key')
            result[k] = v
        return result
    return json.loads(data, object_pairs_hook=pairs)


def verify_signature(payload, signature, n, e=65537):
    """Strict EMSA-PKCS1-v1_5 SHA-256, full encoding compared (RFC 8017)."""
    if n.bit_length() not in (3072, 4096) or e != 65537:
        return False
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    value = int.from_bytes(signature, 'big')
    if value >= n:
        return False
    tail = SHA256_DER + hashlib.sha256(payload).digest()
    expected = b'\x00\x01' + b'\xff' * (k - len(tail) - 3) + b'\x00' + tail
    return pow(value, e, n).to_bytes(k, 'big') == expected


def _integer(value, low=1, high=2**53-1):
    return type(value) is int and low <= value <= high


def _metadata(value, maximum):
    if (type(value) is not dict or set(value) != {'size', 'sha256'} or
            not _integer(value['size'], 1, maximum) or
            not isinstance(value['sha256'], str) or not HASH.fullmatch(value['sha256'])):
        raise ValueError('invalid asset metadata')
    return value


def validate_payload(payload):
    if type(payload) is not dict or set(payload) != {'schema', 'sequence', 'platforms'}:
        raise ValueError('invalid catalog fields')
    if type(payload['schema']) is not int or payload['schema'] != 1 or not _integer(payload['sequence']):
        raise ValueError('unsupported catalog')
    platforms = payload['platforms']
    if type(platforms) is not dict or set(platforms) != set(PLATFORMS):
        raise ValueError('invalid platforms')
    for platform, entry in platforms.items():
        if type(entry) is not dict or not _integer(entry.get('version')) or entry.get('status') not in ('active', 'retired'):
            raise ValueError('invalid platform record')
        if entry['status'] == 'retired':
            if set(entry) != {'version', 'status'}:
                raise ValueError('retired platform has assets')
            continue
        if entry['version'] < 2:
            raise ValueError('remote patch not newer than bundled')
        required = {'version', 'status', 'bundle', 'files'}
        if platform == 'linux-x86_64':
            required.add('affected')
        if set(entry) != required:
            raise ValueError('invalid platform fields')
        _metadata(entry['bundle'], MAX_BUNDLE)
        if type(entry['files']) is not dict or set(entry['files']) != FILES[platform]:
            raise ValueError('invalid file inventory')
        for meta in entry['files'].values():
            _metadata(meta, MAX_BUNDLE)
        if sum(meta['size'] for meta in entry['files'].values()) > MAX_BUNDLE:
            raise ValueError('expanded package too large')
        if platform == 'linux-x86_64':
            if not isinstance(entry['affected'], str) or not REVISION.fullmatch(entry['affected']) or len(entry['affected']) > 128:
                raise ValueError('invalid stock revision')
    return payload


def retirement_policy(previous, platform):
    """One-step publisher retirement, preserving the other platform/version."""
    previous = validate_payload(previous)
    if platform not in (*PLATFORMS, 'all'):
        raise ValueError('invalid retirement platform')
    platforms = dict(previous['platforms'])
    changed = False
    for target in PLATFORMS if platform == 'all' else (platform,):
        if platforms[target]['status'] != 'retired':
            platforms[target] = {'version':platforms[target]['version'], 'status':'retired'}
            changed = True
    if not changed:
        raise ValueError('platform already retired')
    return validate_payload({'schema':1,'sequence':previous['sequence']+1,'platforms':platforms})


def parse_catalog(raw, n=PUBLIC_KEY_N, e=PUBLIC_KEY_E):
    if len(raw) > MAX_CATALOG:
        raise ValueError('catalog too large')
    envelope = strict_json(raw)
    if type(envelope) is not dict or set(envelope) != {'payload', 'signature'}:
        raise ValueError('invalid signed envelope')
    body = base64.b64decode(envelope['payload'], validate=True)
    signature = base64.b64decode(envelope['signature'], validate=True)
    if not verify_signature(body, signature, n, e):
        raise ValueError('publisher signature failed')
    return validate_payload(strict_json(body))


def bundle_filename(platform, version):
    if platform not in PLATFORMS or not _integer(version, 2):
        raise ValueError('invalid asset name')
    return f'steam-sdl-{platform}-v{version}.zip'


def bundle_url(platform, version):
    return CHANNEL_PREFIX + bundle_filename(platform, version)


def _allowed_url(url):
    p = urllib.parse.urlsplit(url)
    return (p.scheme == 'https' and p.port in (None, 443) and p.username is None and
            p.password is None and p.fragment == '' and
            (p.hostname == 'release-assets.githubusercontent.com' or
             p.hostname == 'objects.githubusercontent.com' or
             (p.hostname == 'github.com' and url.startswith(CHANNEL_PREFIX) and
              not p.query and (url == CATALOG_URL or re.fullmatch(
                  r'steam-sdl-(?:linux-x86_64|windows-x64)-v[1-9][0-9]*\.zip',
                  url[len(CHANNEL_PREFIX):])))))


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed_url(newurl):
            raise ValueError('unexpected asset redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    if not url.startswith(CHANNEL_PREFIX) or not _allowed_url(url):
        raise ValueError('unexpected asset endpoint')
    request = urllib.request.Request(url, headers={'User-Agent':'Vader5-Control-Steam-SDL-Channel'})
    with urllib.request.build_opener(ReleaseRedirect()).open(request, timeout=6) as response:
        if not _allowed_url(response.geturl()):
            raise ValueError('unexpected asset endpoint')
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('asset too large')
    return raw


def _ordinary(path, *, directory=False):
    st = path.lstat()
    if getattr(st, 'st_file_attributes', 0) & 0x400:
        raise ValueError('reparse point in channel cache')
    if not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)):
        raise ValueError('unexpected cache object type')
    return st


def _mkdir(path):
    # Reject symlinks/junctions, including parent paths, before cache writes.
    if path == path.parent:
        return
    _mkdir(path.parent)
    try:
        _ordinary(path, directory=True)
    except FileNotFoundError:
        path.mkdir(mode=0o700)
        _ordinary(path, directory=True)


def _read(path, limit):
    for parent in path.parents:
        if parent == parent.parent:
            continue
        _ordinary(parent, directory=True)
    st = _ordinary(path)
    if st.st_size > limit:
        raise ValueError('cache entry too large')
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError('cache entry too large')
    return data


def _checked(raw, meta):
    if len(raw) != meta['size'] or digest(raw) != meta['sha256']:
        raise ValueError('asset integrity check failed')
    return raw


def _write(path, raw, *, repair=False):
    _mkdir(path.parent)
    if path.exists() or path.is_symlink():
        try:
            if _read(path, len(raw)) == raw:
                return
        except ValueError:
            _ordinary(path)
        if not repair:
            raise ValueError('unexpected existing cache entry')
    fd, name = tempfile.mkstemp(prefix='.download-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        # Application single-instance guard serializes ordinary updates.
        if path.exists() or path.is_symlink():
            _ordinary(path)
            if not repair:
                if _read(path, len(raw)) != raw:
                    raise ValueError('unexpected existing cache entry')
                return
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


class Catalog:
    def __init__(self, path, *, n=PUBLIC_KEY_N, e=PUBLIC_KEY_E, read=fetch):
        self.path = Path(path).absolute()
        self.n, self.e, self.read = n, e, read
        self.records = []
        self.error = False
        self.integrity_error = False

    def _accept(self, prior, current):
        # A newer signed policy may retire/reactivate, but not silently repoint a
        # previously issued platform version at different bytes or roll it back.
        for platform in PLATFORMS:
            entry = current['platforms'][platform]
            if prior and entry['version'] < prior[-1]['platforms'][platform]['version']:
                raise ValueError('patch downgrade')
            for old in prior:
                earlier = old['platforms'][platform]
                if (entry['version'] == earlier['version'] and entry['status'] == earlier['status'] == 'active'
                        and entry != earlier):
                    raise ValueError('version reused with different contents')

    def reload(self, network=False):
        self.error = False
        self.integrity_error = False
        self.records = []
        candidates = {}
        # No production key => bundled fallback, no network requests.
        if not self.n:
            self.records = []
            return
        try:
            _mkdir(self.path)
            for path in self.path.glob('catalog-*.json'):
                try:
                    raw = _read(path, MAX_CATALOG)
                    catalog = parse_catalog(raw, self.n, self.e)
                    seq = catalog['sequence']
                    if seq in candidates and candidates[seq] != catalog:
                        raise ValueError('conflicting signed sequence')
                    if path.name != f'catalog-{seq}.json':
                        raise ValueError('wrong signed cache filename')
                    candidates[seq] = catalog
                except (OSError, ValueError, TypeError):
                    self.error = True
                    self.integrity_error = True
            records = []
            for seq in sorted(candidates):
                try:
                    self._accept(records, candidates[seq])
                    records.append(candidates[seq])
                except ValueError:
                    self.error = True
                    self.integrity_error = True
            self.records = records
            if network:
                raw = self.read(CATALOG_URL, MAX_CATALOG)
                new = parse_catalog(raw, self.n, self.e)
                if records and new['sequence'] < records[-1]['sequence']:
                    raise ValueError('catalog downgrade')
                if records and new['sequence'] == records[-1]['sequence']:
                    if new != records[-1]:
                        raise ValueError('catalog sequence reused')
                    return
                self._accept(records, new)
                _write(self.path/f"catalog-{new['sequence']}.json", raw, repair=True)
                self.records.append(new)
        except (OSError, ValueError, TypeError, urllib.error.URLError):
            self.error = True

    def entries(self, platform):
        return [r['platforms'][platform] for r in self.records]

    def _data_dir(self, platform, entry):
        return self.path / platform / str(entry['version']) / entry['bundle']['sha256']

    def package(self, platform, entry, network=False):
        """Return verified expanded package, rehash every file before use."""
        folder = self._data_dir(platform, entry)
        try:
            for name, meta in entry['files'].items():
                _checked(_read(folder/name, meta['size']), meta)
            return folder
        except (OSError, ValueError):
            if not network:
                return None
        try:
            meta = entry['bundle']
            raw = _checked(self.read(bundle_url(platform, entry['version']), meta['size']), meta)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                infos = archive.infolist()
                if len(infos) != len(entry['files']) or set(i.filename for i in infos) != set(entry['files']):
                    raise ValueError('unexpected archive files')
                for info in infos:
                    perm = info.external_attr >> 16
                    if info.is_dir() or stat.S_ISLNK(perm) or info.flag_bits & 1:
                        raise ValueError('invalid archive item')
                    file_meta = entry['files'][info.filename]
                    if info.file_size != file_meta['size']:
                        raise ValueError('archive size mismatch')
                    _checked(archive.read(info), file_meta)
                # All bytes verified before writing any file; no extractall.
                for info in infos:
                    _write(folder/info.filename, archive.read(info), repair=True)
            return self.package(platform, entry)
        except (OSError, ValueError, TypeError, zipfile.BadZipFile, RuntimeError, urllib.error.URLError):
            self.error = True
            return None


class ChannelSteamFix:
    """Select installation candidate, keeping historical guards for restoration."""
    def __init__(self, platform, catalog, *, bundled=None, make=None):
        self.platform = platform
        self.catalog = catalog
        self.bundled = bundled or (steam_sdl_windows.WindowsSteamFix() if platform == PLATFORMS[1] else steam_sdl_fix.SteamFix())
        self.make = make or self._make

    def _make(self, folder, entry):
        pins = {name: meta['sha256'] for name, meta in entry['files'].items()}
        if self.platform == PLATFORMS[1]:
            return steam_sdl_windows.WindowsSteamFix(artifact_dir=folder, pins=pins)
        manifest_sha = pins.pop('manifest.json')
        manifest = strict_json(_read(folder/'manifest.json', steam_sdl_fix.MAX_TEXT))
        # The complete internal manifest is also pinned by the signed outer
        # catalog. SteamFix still validates all provenance and ELF identities.
        return steam_sdl_fix.SteamFix(artifact_dir=folder, pins=pins,
            manifest_sha=manifest_sha, identity=manifest, affected=entry['affected'])

    def refresh(self, network=True, download=False):
        self.catalog.reload(network=network)
        error = self.catalog.error
        result = self._inspect(download=download and network)[0]
        if error:
            result['channelError'] = True
        return result

    def inspect(self):
        return self._inspect(download=False)[0]

    def _inspect(self, download=False):
        # Revalidate cached signatures at each user action, with no network.
        self.catalog.reload(network=False)
        entries = self.catalog.entries(self.platform)
        newest = entries[-1] if entries else None
        selected = self.bundled if newest is None or (newest['status']=='active' and newest['version'] <= BUNDLED_VERSION) else None
        backends = []
        seen = set()
        for entry in reversed(entries):
            if entry['status'] != 'active' or entry['version'] in seen:
                continue
            seen.add(entry['version'])
            folder = self.catalog.package(self.platform, entry, download and entry == newest)
            if folder is not None:
                try:
                    backend = self.make(folder, entry)
                    if entry == newest and entry['version'] > BUNDLED_VERSION:
                        selected = backend
                    backends.append((backend, entry['version']))
                except (ValueError, KeyError, TypeError, OSError):
                    self.catalog.error = True
        backends.append((self.bundled, BUNDLED_VERSION))
        if selected is not None:
            current = selected.inspect()
        else:
            current = dict(self.bundled.inspect())
        restore_backend = None
        if selected is not None and current.get('restore'):
            restore_backend = selected
        elif self.platform == PLATFORMS[1] or selected is None:
            # Old Windows guards may be the only code that recognizes a
            # previously installed binary. Always inspect before restoring.
            for backend, _ in backends:
                if backend is selected:
                    continue
                old = backend.inspect()
                if old.get('restore'):
                    current, restore_backend = old, backend
                    break
        result = dict(current)
        retired = newest is not None and newest['status'] == 'retired'
        result.update(channelVersion=str(newest['version'] if newest is not None else BUNDLED_VERSION),
                      channelRetired=retired, channelError=self.catalog.error, visible=True)
        if restore_backend is not None:
            result['restore'] = True
        if retired:
            result['install'] = False
            # Uncertain or damaged install states stay visible, never strand
            # a user with a patch whose receipt cannot presently be read.
            result['visible'] = bool(result.get('restore') or (result.get('patchPresent') is not False and result['state'] not in ('available','compatible')))
            if result.get('restore'):
                result['message'] = 'Исправление снято с распространения. Можно восстановить штатную SDL.'
        elif selected is None:
            result['install'] = False
            if not result.get('restore'):
                result['message'] = 'Доступно обновление патча Steam SDL. Нажмите «Проверить» для загрузки.'
        elif restore_backend is not None and restore_backend is not selected:
            result['install'] = False
        # No old candidate installation after a newer version is known.
        if self.catalog.integrity_error:
            result['install'] = False
        return result, selected, restore_backend

    def apply(self, action):
        state, selected, restore_backend = self._inspect()
        if action == 'install' and not state.get('install') and selected is None and not state['channelRetired']:
            # Explicit install can download verified assets when an automatic
            # metadata-only check announced a newer version.
            state, selected, restore_backend = self._inspect(download=True)
        backend = selected if action == 'install' else restore_backend if action == 'restore' else None
        if backend is None or not state.get(action):
            raise steam_sdl_fix.FixError('Состояние Steam изменилось; проверьте его заново.')
        outcome = backend.apply(action)
        value = self.inspect()
        # Preserve a specific backend failure detail/message when available.
        if outcome.get('detail') and outcome.get('message'):
            value['detail'] = outcome['detail']
            value['message'] = outcome['message']
        return value
