"""Visible-terminal worker: a completion marker means the child actually exited.

No shell, no captured/forwarded input, no automatic confirmation. An interrupted
worker leaves the operation locked; the GUI must never infer completion from an
emulator PID, which may hand the command to an existing terminal server.
"""
import json
from pathlib import Path
import subprocess
import sys

# Embedded Windows Python uses python312._pth and does not necessarily put
# the standalone script's directory on sys.path. Resolve our own package
# explicitly; this also works with isolated Linux Python, without relying on cwd.
if __package__ in (None, ''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from vader5qt.device_lock import acquire_rgb_lock, release_rgb_lock, SharedDeviceLockError
else:
    from .device_lock import acquire_rgb_lock, release_rgb_lock, SharedDeviceLockError


def _present_usb_ids():
    """Enumerate present USB devnodes including parents without HID drivers."""
    import ctypes as c
    from ctypes import wintypes as w
    cm=c.WinDLL('cfgmgr32.dll',winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    size=cm.CM_Get_Device_ID_List_SizeW
    size.argtypes=[c.POINTER(w.ULONG),w.LPCWSTR,w.ULONG]
    ids=cm.CM_Get_Device_ID_ListW
    ids.argtypes=[w.LPCWSTR,w.LPWSTR,w.ULONG,w.ULONG]
    flags=0x001 | 0x100  # CM_GETIDLIST_FILTER_ENUMERATOR | CM_GETIDLIST_FILTER_PRESENT
    length=w.ULONG()
    if size(c.byref(length),'USB',flags) or not 1<=length.value<=2**20:
        raise OSError('Cannot determine present USB device list size')
    buf=c.create_unicode_buffer(length.value)
    if ids('USB',buf,length,flags):
        raise OSError('Cannot enumerate present USB devices')
    return buf[:].split('\0')


def _single_f5_parent(ids):
    # MI_nn nodes are children of a composite device, not additional F5s.
    return sum(value.upper().startswith('USB\\VID_37D7&PID_2401\\') for value in ids)==1


def run_visible(argv, directory):
    """Output-only tee. Stdin remains the real terminal; never read or forward it."""
    # Keep a bounded, atomic diagnostic tail, even when the emulator closes.
    if sys.platform=='win32' and len(argv)>1 and argv[1] in ('flash','backup-si'):
        # v0.4.0 groups visible HID collections. Preserve the older USB parent
        # count at launch even if a second F5 has no visible HID collection.
        try:
            single=_single_f5_parent(_present_usb_ids())
        except (OSError,AttributeError):
            single=False
        if not single:
            refusal='F5_USB_PREFLIGHT_REFUSED: expected exactly one present F5 USB device; CLI not started'
            print(refusal,file=sys.stderr)
            (directory/'output.log').write_text(refusal,encoding='ascii')
            return 75
    tail=b''
    proc=subprocess.Popen(argv,shell=False,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    with proc.stdout:
        while True:
            chunk=proc.stdout.read1(4096)
            if not chunk:break
            try:
                sys.stdout.buffer.write(chunk);sys.stdout.buffer.flush()
            except (OSError,AttributeError):pass
            tail=(tail+chunk)[-32768:]
            try:
                temp=directory/'output.tmp'
                temp.write_bytes(tail)
                temp.replace(directory/'output.log')
            except OSError:pass # logging failure must never interrupt a write.
    return proc.wait()


def main(argv):
    if len(argv) < 3:
        return 2
    directory = Path(argv[0])
    token = argv[1]
    try:
        active = json.loads((directory / 'active.json').read_text(encoding='utf-8'))
        if active.get('token') != token:
            return 2
        lock = None
        try:
            lock = acquire_rgb_lock()
            code = run_visible(argv[2:], directory)
        except SharedDeviceLockError as error:
            print(str(error),file=sys.stderr)
            code = 75  # Busy; no child started or firmware write attempted.
        except OSError as error:
            print(f'Failed to start command: {error}', file=sys.stderr)
            code = 127
        finally:
            release_rgb_lock(lock)
        temp = directory / 'done.tmp'
        with temp.open('x', encoding='utf-8') as stream:
            json.dump({'token': token, 'exit_code': code}, stream)
        temp.replace(directory / 'done.json')
        return code
    except (OSError, ValueError):
        # Never fabricate completion if the marker cannot be stored.
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
