"""Visible-terminal worker: a completion marker means the child actually exited.

No shell, no captured/forwarded input, no automatic confirmation. An interrupted
worker leaves the operation locked; the GUI must never infer completion from an
emulator PID, which may hand the command to an existing terminal server.
"""
import json
from pathlib import Path
import subprocess
import sys

try:
    from .device_lock import acquire_rgb_lock, release_rgb_lock, SharedDeviceLockError
except ImportError:  # standalone visible-terminal script
    from device_lock import acquire_rgb_lock, release_rgb_lock, SharedDeviceLockError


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
            code = subprocess.call(argv[2:], shell=False)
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
