#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CC="${CC:-x86_64-w64-mingw32-gcc}"
OUT="${1:-$HERE/jl_firmware_upgrade_x64.dll}"
"$CC" -shared -O2 -Wall -Wextra -Wno-unused-parameter \
    -o "$OUT" "$HERE/bridge.c" "$HERE/proxy.S" "$HERE/proxy.def" \
    -lws2_32 -lwsock32
printf 'Built %s\n' "$OUT"
