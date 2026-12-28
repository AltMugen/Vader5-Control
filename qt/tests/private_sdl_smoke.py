"""Actual private SDL init/close in an isolated no-USB filesystem only."""
import os,sys,re,ctypes
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vader5qt.compat import backend
assert not Path('/dev/bus').exists() and not Path('/sys/bus').exists(), 'Run only in no-USB sandbox'
assert not os.environ.get('SDL_DYNAMIC_API'), 'Do not redirect the private SDL'
reader=backend.InputReader()
owners=[]
with patch.object(backend,'steam_running',return_value=False),patch.object(backend,'active',return_value=False):
    for _ in range(2):
        reader.start(wait=False)
        assert reader._sdl_initialized and reader.waiting
        assert Path(reader.sdl._name).name == backend.PRIVATE_TESTER_LIBRARIES[backend.WINDOWS][0]
        token=reader._tester_owner
        assert re.fullmatch(rb'V5T-[0-9a-f]{16}',token)
        assert reader.bind('SDL_GetHint',ctypes.c_char_p,ctypes.c_char_p)(backend.TESTER_OWNER_HINT)==token
        owners.append(token)
        assert not reader._open_available()
        reader.close()
        assert not reader._sdl_initialized and not reader._tester_owner
        assert not reader.sdl.SDL_GetHint(backend.TESTER_OWNER_HINT)
assert owners[0]!=owners[1]
print('PASS actual packaged private SDL selected, unique per-start hints set/cleared, subsystem initialized/closed twice; no USB.')
