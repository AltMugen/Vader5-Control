"""Load the existing GTK-free Vader5 modules without importing GTK/PyGObject."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
GUI_DIR = ROOT / 'gui'
if str(GUI_DIR) not in sys.path:
    sys.path.insert(0, str(GUI_DIR))

import protocol  # noqa: E402
import device  # noqa: E402
import dynamic_lighting  # noqa: E402
import lighting  # noqa: E402
import backend  # noqa: E402
import input_settings  # noqa: E402
import hardware_settings  # noqa: E402
import motors  # noqa: E402

__all__ = ['ROOT', 'GUI_DIR', 'protocol', 'device', 'dynamic_lighting',
           'lighting', 'backend', 'input_settings', 'hardware_settings', 'motors']
