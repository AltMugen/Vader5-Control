"""Allocate private backup files without assuming a unique clock tick.

Windows clocks can return identical time_ns values in consecutive calls. An
exclusive create remains mandatory; only name collisions are retried, errors
such as permission denied/full storage must prevent the dependent write.
"""
import os
from pathlib import Path
import secrets


def open_backup(requested, *, binary=False):
    """Return (actual path, open stream), never overwrite an existing backup."""
    requested=Path(requested)
    for i in range(32):
        path=requested if not i else requested.with_name(
            f'{requested.stem}-{secrets.token_hex(8)}{requested.suffix}')
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_BINARY',0),0o600)
        except FileExistsError:
            continue
        try:
            stream=os.fdopen(fd,'wb') if binary else os.fdopen(fd,'w',encoding='utf-8')
        except Exception:
            os.close(fd)
            raise
        return path,stream
    raise FileExistsError(f'Could not allocate a unique backup in {requested.parent}')
