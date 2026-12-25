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


def run_visible(argv, directory):
    """Output-only tee. Stdin remains the real terminal; never read or forward it."""
    # Keep a bounded, atomic diagnostic tail, even when the emulator closes.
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
