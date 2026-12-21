#!/usr/bin/env python3
"""Build local portable archives for Linux x86_64 and Windows x64."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
from pathlib import Path
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def files_for(platform, proxy):
    names = [
        'README.md', 'LICENSE', '.gitignore',
        'vader5-factory-updater', 'vader5-factory-updater.cmd',
        'descriptions/ru.md', 'descriptions/en.md',
        'docs/ARCHITECTURE.md', 'docs/REFERENCES.md',
    ]
    for folder in ('vader5_factory_updater', 'scripts'):
        for path in sorted((ROOT / folder).rglob('*')):
            if not path.is_file():
                continue
            if '__pycache__' in path.parts or path.suffix == '.pyc':
                continue
            rel = path.relative_to(ROOT).as_posix()
            names.append(rel)
    if platform == 'linux' and proxy is not None and Path(proxy).is_file():
        names.append('__PROXY__')
    result = []
    for name in names:
        if name == '__PROXY__':
            result.append((Path(proxy), 'vader5_factory_updater/linux_bridge/jl_firmware_upgrade_x64.dll'))
        else:
            path = ROOT / name
            if path.is_file():
                result.append((path, name))
    return result


def build(platform, output_dir, proxy=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = files_for(platform, proxy)
    if platform == 'linux':
        archive = output_dir / 'vader5-factory-updater-linux-x86_64.tar.gz'
        with tarfile.open(archive, 'w:gz') as tar:
            for path, name in entries:
                info = tar.gettarinfo(str(path), arcname='vader5-factory-updater/' + name)
                info.mtime = 0
                info.uid = info.gid = 0
                info.uname = info.gname = ''
                if name in ('vader5-factory-updater', 'scripts/build.sh',
                            'vader5_factory_updater/linux_bridge/build.sh'):
                    info.mode = 0o755
                else:
                    info.mode = 0o644
                with open(path, 'rb') as stream:
                    tar.addfile(info, stream)
    else:
        archive = output_dir / 'vader5-factory-updater-windows-x64.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for path, name in entries:
                info = zipfile.ZipInfo('vader5-factory-updater/' + name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (0o755 if name.endswith(('.cmd', '.sh')) or name == 'vader5-factory-updater' else 0o644) << 16
                zf.writestr(info, path.read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    sums = output_dir / (archive.name + '.sha256')
    sums.write_text(f'{digest}  {archive.name}\n', encoding='utf-8')
    return archive, digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--platform', choices=('linux', 'windows'), required=True)
    parser.add_argument('--output-dir', default=str(ROOT / 'dist' / 'release'))
    parser.add_argument('--proxy', default=str(ROOT / 'dist' / 'build' / 'jl_firmware_upgrade_x64.dll'))
    args = parser.parse_args()
    archive, digest = build(args.platform, args.output_dir, args.proxy)
    print(f'{digest}  {archive}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
