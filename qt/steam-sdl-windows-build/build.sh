#!/bin/bash
# Build the temporary client SDL and guarded installer, never modify Steam.
# Requires git, CMake, Ninja, MinGW-w64, Python 3, Go 1.27.3.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=${1:-"$here/work"}; mkdir -p "$work"; work=$(realpath "$work")
base=c53ff74f24a450f4e6526499673426ab78b2f15d
for variant in merged experimental; do
 src="$work/source-$variant"; build="$work/build-$variant"
 [[ ! -e "$src" ]] || { echo "Use a fresh build directory"; exit 1; }
 git init -q "$src"
 git -C "$src" fetch --no-tags --depth=1 https://github.com/libsdl-org/SDL.git "$base"
 git -C "$src" checkout --detach FETCH_HEAD
 for patch in 07ac0417f0625f28f575a52aec9ace384ac50695.patch 5f269607a0a73209bad2f4b4e41ae1420e3fc865.patch; do git -C "$src" apply "$here/$patch"; done
 rev=Vader5-SDL-3.5.0-c53ff74f2-16960-16962
 if [[ "$variant" = experimental ]]; then
   git -C "$src" apply "$here/exact-experimental-backport.patch"
   git -C "$src" apply "$here/status-fallback.patch"
   rev=Vader5-SDL-3.5.0-c53ff74f2-status-fallback-audit
 fi
 cmake -S "$src" -B "$build" -G Ninja -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc -DCMAKE_CXX_COMPILER=x86_64-w64-mingw32-g++ -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres -DCMAKE_BUILD_TYPE=MinSizeRel "-DSDL_REVISION=$rev" -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF -DSDL_TEST_LIBRARY=OFF -DSDL_STATIC=OFF -DSDL_DEPS_SHARED=ON -DSDL_CCACHE=OFF
 cmake --build "$build" -j "${JOBS:-8}"
 mkdir -p "$work/artifacts"
 x86_64-w64-mingw32-strip --strip-unneeded -o "$work/artifacts/SDL3-$variant.dll" "$build/SDL3.dll"
 python3 - "$work/artifacts/SDL3-$variant.dll" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);b=p.read_bytes()
assert len(b)<=3099800, "library larger than reference"
p.write_bytes(b.ljust(3099800,b'\0'))
PY
done
(cd "$here" && go test ./... && GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o "$work/artifacts/steam-sdl-fix.exe" .)
sha256sum "$work/artifacts/"*
echo 'Build output is not automatically trusted: requalify ABI and source/installer pins before packaging a different binary.'
