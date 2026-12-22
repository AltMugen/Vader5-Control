"""Cross-process guard shared with the Linux Vader5 vendor HID session.

No controller is opened here. The terminal worker owns this lock for the
entire visible child process, independently of the GUI's lifetime.
"""
import os
from pathlib import Path
import sys


class SharedDeviceLockError(RuntimeError):
    pass


def acquire_rgb_lock():
    """Return a Linux lock FD or None on other platforms; raise on contention."""
    if not sys.platform.startswith("linux"):
        return None
    import fcntl
    # Must match gui/device.py and the existing desktop battery probe.
    path=Path(os.environ.get("XDG_RUNTIME_DIR","/tmp"))/("vader5-rgb-%d.lock"%os.getuid())
    fd=None
    try:
        fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return fd
    except BlockingIOError as error:
        if fd is not None:
            os.close(fd)
        raise SharedDeviceLockError("Контроллер занят другим приложением; операция не начата.") from error
    except OSError as error:
        if fd is not None:
            os.close(fd)
        raise SharedDeviceLockError(f"Не удалось получить общую блокировку контроллера: {error}") from error


def release_rgb_lock(fd):
    if fd is not None:
        os.close(fd)
