"""Linux AppImage execution boundaries, independent of the installed package.

No device I/O, privilege escalation, installation or download happens here.
A detached terminal reopens the original AppImage as the ordinary user; its
privileged native command receives only previously staged local files.
"""
import os
from pathlib import Path
import sys


class PortableError(RuntimeError):
    pass


def active():
    return sys.platform.startswith("linux") and os.environ.get("VADER5_APPIMAGE_MODE") == "1"


def outside_bundle(path):
    if not active():
        return
    root = os.environ.get("VADER5_APPIMAGE_ROOT", "")
    if not root or not Path(root).is_absolute():
        raise PortableError("Invalid AppImage execution root.")
    try:
        if Path(path).resolve().is_relative_to(Path(root).resolve()):
            raise PortableError("AppImage helper staging requires a directory outside the image.")
    except OSError as error:
        raise PortableError("Cannot verify AppImage helper staging directory.") from error


def worker_prefix(worker):
    if not active():
        return (sys.executable, "-B", str(worker))
    image = os.environ.get("VADER5_APPIMAGE_FILE", "")
    if not image:
        # A manually extracted AppDir has no AppImage runtime to reopen.
        # It is user-managed and the native elevated command is still staged.
        return (sys.executable, "-IB", str(worker))
    path = Path(image)
    if not path.is_absolute():
        raise PortableError("Invalid AppImage executable path.")
    path = path.resolve()
    outside_bundle(path)
    if not path.is_file() or not os.access(path, os.X_OK):
        raise PortableError("The original AppImage is unavailable. Reopen it before starting a terminal operation.")
    # Pass a runtime option explicitly: terminal servers need not inherit the
    # parent's APPIMAGE_EXTRACT_AND_RUN environment or FUSE mount lifetime.
    return (str(path), "--appimage-extract-and-run", "--terminal-worker")
