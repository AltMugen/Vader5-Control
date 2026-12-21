"""Local kit verification and verified assembly from official inputs.

No proprietary binary is tracked or fetched by tests. `assemble` uses the
pinned Space Station 4.2.2.3 installer, crazy-max/innoextract 1.13.0 and the
official CDN firmware images, checking every SHA-256 before copying.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import urllib.request

from . import constants


class KitError(RuntimeError):
    pass


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path, expected):
    path = Path(path)
    if not path.is_file():
        raise KitError(f'missing file: {path}')
    actual = sha256_file(path)
    if actual.lower() != expected.lower():
        raise KitError(f'SHA256 mismatch for {path}: {actual} != {expected}')
    return actual


@dataclass(frozen=True)
class KitFile:
    name: str
    path: Path
    sha256: str


class Kit:
    """The local `dist/kit` tree, verified before every use."""

    def __init__(self, root):
        self.root = Path(root)

    def path(self, relative):
        candidate = (self.root / relative).resolve()
        root = self.root.resolve()
        if candidate != root and root not in candidate.parents:
            raise KitError('kit path escapes the kit directory')
        return candidate

    def verify(self, include_legacy=True):
        checked = []
        entries = dict(constants.OFFICIAL_FILES)
        if not include_legacy:
            entries.pop('bin/controller/f5/4.0/si_chip_V3518.ufw', None)
        for name, info in entries.items():
            path = self.path(name)
            verify_file(path, info['sha256'])
            checked.append(KitFile(name, path, info['sha256']))
        for name, info in constants.OFFICIAL_IMAGES.items():
            path = self.path(info['kit_path'])
            verify_file(path, info['sha256'])
            if info.get('size') is not None and path.stat().st_size != info['size']:
                raise KitError(f'size mismatch for {path}')
            checked.append(KitFile(info['kit_path'], path, info['sha256']))
        return checked

    def asset_path(self, phase):
        asset = phase['asset']
        path = self.path(asset)
        expected = None
        for info in constants.OFFICIAL_IMAGES.values():
            if info['kit_path'] == asset:
                expected = info['sha256']
        if expected is None:
            for name, info in constants.OFFICIAL_FILES.items():
                if name == asset:
                    expected = info['sha256']
        if expected is None:
            raise KitError(f'no pinned SHA256 for kit asset {asset}')
        verify_file(path, expected)
        return path

    @property
    def firmware_console(self):
        path = self.path('FirmwareConsole.exe')
        verify_file(path, constants.OFFICIAL_FILES['FirmwareConsole.exe']['sha256'])
        return path

    @property
    def jl_dll(self):
        path = self.path('jl_firmware_upgrade_x64.dll')
        verify_file(path,
                    constants.OFFICIAL_FILES['jl_firmware_upgrade_x64.dll']['sha256'])
        return path

    @property
    def hidapi(self):
        path = self.path('hidapi.dll')
        verify_file(path, constants.OFFICIAL_FILES['hidapi.dll']['sha256'])
        return path

    def firmware_tree_copy(self, destination):
        """Copy the official executable directory without the original JL DLL name."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        for item in self.root.iterdir():
            if item.name == 'manifest.json':
                continue
            target = destination / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            else:
                shutil.copy2(item, target)
        return destination


def _download(url, destination, expected_sha, *, timeout=120, attempts=3):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and sha256_file(destination).lower() == expected_sha.lower():
        return destination
    last_error = None
    for _ in range(attempts):
        part = destination.with_name(destination.name + '.part')
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'vader5-factory-updater'})
            with urllib.request.urlopen(request, timeout=timeout) as response, \
                    open(part, 'wb') as out:
                shutil.copyfileobj(response, out)
            actual = sha256_file(part)
            if actual.lower() != expected_sha.lower():
                raise KitError(f'downloaded SHA256 mismatch for {url}: {actual}')
            part.replace(destination)
            return destination
        except Exception as exc:  # network, hash or URL failure
            last_error = exc
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass
    raise KitError(f'could not download verified {url}: {last_error}')


def get_innoextract(cache_dir, platform='linux', downloader=_download):
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    url, sha = constants.INNOEXTRACT_ASSETS[platform]
    name = 'innoextract.exe' if platform == 'windows' else 'innoextract'
    tool = cache_dir / f'innoextract-{constants.INNOEXTRACT_VERSION}-{name}'
    downloader(url, tool, sha, timeout=120)
    verify_file(tool, sha)
    if platform != 'windows':
        tool.chmod(tool.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return tool


def assemble_kit(kit_dir, cache_dir, *, installer=None, image_files=None,
                 platform='linux', downloader=_download, runner=subprocess.run,
                 include_legacy=True):
    """Assemble `kit_dir` from verified official inputs.

    `installer` and `image_files` may point to locally downloaded official
    files; each is still checked against the pinned SHA-256. The installer is
    unpacked with crazy-max/innoextract v1.13.0.
    """
    kit_dir = Path(kit_dir)
    cache_dir = Path(cache_dir)
    kit_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    image_files = dict(image_files or {})

    if installer is None:
        installer = _download(
            constants.SPACE_STATION_URL,
            cache_dir / f'SpaceStation_setup_{constants.SPACE_STATION_VERSION}.exe',
            constants.SPACE_STATION_SHA256, timeout=300,
        )
    else:
        installer = Path(installer)
        verify_file(installer, constants.SPACE_STATION_SHA256)

    tool = get_innoextract(cache_dir, platform=platform, downloader=downloader)
    extract_dir = Path(tempfile.mkdtemp(prefix='ss-extract-', dir=cache_dir))
    try:
        command = [str(tool), '--extract', '--output-dir', str(extract_dir), str(installer)]
        result = runner(command, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise KitError(f'innoextract failed: {result.stderr or result.stdout}')
        source_root = extract_dir
        if not (source_root / 'app' / 'firmware').is_dir():
            raise KitError('official installer did not contain app/firmware')

        manifest = {'space_station_version': constants.SPACE_STATION_VERSION,
                    'space_station_sha256': constants.SPACE_STATION_SHA256,
                    'innoextract_version': constants.INNOEXTRACT_VERSION,
                    'files': {}}

        def copy_verified(name, source_relative, sha256):
            source = source_root / source_relative
            verify_file(source, sha256)
            target = kit_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            manifest['files'][name] = {'sha256': sha256, 'source': 'official-installer'}

        for name, info in constants.OFFICIAL_FILES.items():
            if name == 'bin/controller/f5/4.0/si_chip_V3518.ufw' and not include_legacy:
                continue
            copy_verified(name, info['source'], info['sha256'])

        # Main (Megahunt) updater is dispatched to tool/mhtool by FirmwareConsole.
        mhtool_source = source_root / 'app' / 'firmware' / 'tool' / 'mhtool'
        if mhtool_source.is_dir():
            shutil.copytree(mhtool_source, kit_dir / 'tool' / 'mhtool',
                            dirs_exist_ok=True)
            manifest['files']['tool/mhtool'] = {
                'source': 'official-installer',
                'files': sorted(str(p.relative_to(mhtool_source))
                                for p in mhtool_source.rglob('*') if p.is_file()),
            }

        for key, info in constants.OFFICIAL_IMAGES.items():
            target = kit_dir / info['kit_path']
            local = image_files.get(key)
            if local is not None:
                verify_file(local, info['sha256'])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(local, target)
                source = str(Path(local))
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                _download(info['url'], target, info['sha256'], timeout=180)
                source = info['url']
            verify_file(target, info['sha256'])
            manifest['files'][info['kit_path']] = {
                'sha256': info['sha256'], 'source': source,
                'url': info['url'], 'size': target.stat().st_size,
            }

        (kit_dir / 'manifest.json').write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)

    kit = Kit(kit_dir)
    kit.verify(include_legacy=include_legacy)
    return kit
