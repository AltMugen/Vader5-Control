#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/dist/build" "$ROOT/dist/release"
"$ROOT/vader5_factory_updater/linux_bridge/build.sh" "$ROOT/dist/build/jl_firmware_upgrade_x64.dll"
python3 "$ROOT/scripts/package.py" --platform linux --output-dir "$ROOT/dist/release" --proxy "$ROOT/dist/build/jl_firmware_upgrade_x64.dll"
python3 "$ROOT/scripts/package.py" --platform windows --output-dir "$ROOT/dist/release"
