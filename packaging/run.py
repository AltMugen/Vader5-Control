"""Load only the packaged libraries and the system Python standard library."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / 'qt'), str(root / 'runtime')]
from app import main

raise SystemExit(main())
