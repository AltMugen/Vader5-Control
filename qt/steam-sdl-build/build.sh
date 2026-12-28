#!/bin/sh
# Build the temporary SDL compatibility payload, never modify Steam files.
# Dependencies: git, cmake, ninja, Zig 0.16.0, GNU binutils, Python 3 and
# development headers for evdev/hidraw/udev/libusb/X11/Wayland/ALSA/PipeWire/
# PulseAudio for feature parity with the release. SDL CMake selects optional
# platform facilities from detected headers; do not assume two builds are
# byte-identical across distros.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=${1:-"$here/work"}
mkdir -p "$work"
work=$(CDPATH= cd -- "$work" && pwd)
base=c53ff74f24a450f4e6526499673426ab78b2f15d
revision=Vader5-SDL-3.5.0-c53ff74f2-status-fallback-audit
[ "$(zig version)" = 0.16.0 ] || { echo 'Zig 0.16.0 required' >&2; exit 1; }
[ ! -e "$work/source" ] || { echo 'Use a fresh build directory' >&2; exit 1; }
mkdir "$work/source"
git -C "$work/source" init -q
git -C "$work/source" fetch --no-tags --depth=1 https://github.com/libsdl-org/SDL.git "$base"
git -C "$work/source" checkout --detach FETCH_HEAD
[ "$(git -C "$work/source" rev-parse HEAD)" = "$base" ]
for patch in 07ac0417f0625f28f575a52aec9ace384ac50695.patch 5f269607a0a73209bad2f4b4e41ae1420e3fc865.patch 17038.patch 17053-backport.patch status-fallback.patch; do
  git -C "$work/source" apply --check "$here/$patch"
  git -C "$work/source" apply "$here/$patch"
done
cat > "$work/cc.sh" <<'CC'
#!/bin/sh
if [ -d /usr/include/x86_64-linux-gnu ]; then
    set -- -idirafter /usr/include/x86_64-linux-gnu "$@"
fi
exec zig cc -target x86_64-linux-gnu.2.28 -idirafter /usr/include -Wno-unknown-warning-option "$@"
CC
chmod +x "$work/cc.sh"
cmake -S "$work/source" -B "$work/build" -G Ninja -DCMAKE_C_COMPILER="$work/cc.sh" \
  -DCMAKE_BUILD_TYPE=MinSizeRel "-DCMAKE_C_FLAGS=-ffile-prefix-map=$work=/source" \
  "-DSDL_REVISION=$revision" -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF \
  -DSDL_TEST_LIBRARY=OFF -DSDL_STATIC=OFF -DSDL_DEPS_SHARED=ON -DSDL_CCACHE=OFF
cmake --build "$work/build" -j "${JOBS:-8}"
mkdir -p "$work/artifacts"
install -m 755 "$work/build/libSDL3.so.0.5.0" "$work/artifacts/libSDL3.so.0"
# Build the verified single-call loader (no load-error retry).
zig cc -target x86_64-linux-gnu.2.28 -Os -fPIC -shared \
  -Wl,-z,relro,-z,now -Wl,--no-undefined "$here/steam-sdl-loader.c" -ldl \
  -o "$work/artifacts/steam-sdl-loader.so"
cp "$work/source/LICENSE.txt" "$work/artifacts/SDL-LICENSE.txt"
cp "$here/steam-sdl-loader.c" "$work/artifacts/steam-sdl-loader.c"
python3 - "$work/artifacts" <<'PY'
import re,subprocess,sys
from pathlib import Path
artifacts=Path(sys.argv[1])
for path in (artifacts/'libSDL3.so.0',artifacts/'steam-sdl-loader.so'):
    out=subprocess.check_output(['readelf','--version-info',str(path)],text=True)
    symbols=[tuple(map(int,m.split('.'))) for m in re.findall(r'GLIBC_(\d+(?:\.\d+)+)',out)]
    if not symbols or max(symbols)>(2,28):
        raise SystemExit(f'Unexpected glibc ABI for {path.name}: {max(symbols,default=None)}')
    print(path.name, 'GLIBC max', '.'.join(map(str,max(symbols))))
PY
(cd "$work/artifacts" && sha256sum libSDL3.so.0 steam-sdl-loader.so SDL-LICENSE.txt)
echo "Build outputs in $work/artifacts; not installed."
