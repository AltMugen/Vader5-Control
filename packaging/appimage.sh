#!/bin/bash
# Linux x86_64 portable AppImage, without changing either released bundler.
# Arguments: fresh-stage-dir output-dir released-Linux-payload Qt-wheels-dir
#            toolchain-dir
# All binary inputs are verified against the reviewed pins below.
set -euo pipefail
[[ $# == 5 && $(uname -sm) == 'Linux x86_64' && $EUID != 0 ]] || { echo 'Usage: appimage.sh stage out payload qt-wheels toolchain (Linux x86_64, non-root)' >&2; exit 2; }
stage=$(realpath -m "$1"); out=$(realpath -m "$2"); payload=$(realpath "$3"); wheels=$(realpath "$4"); tools=$(realpath "$5")
[[ ! -e "$stage/AppDir" ]] || { echo 'AppDir already exists; choose a fresh stage' >&2; exit 2; }
[[ -z $(git status --porcelain) ]] || { echo 'Build from a clean committed checkout' >&2; exit 2; }
base=$(cat qt/APP-VERSION)
version=${VERSION:-${base%%-local.*}-local.004}
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-local\.[0-9]{3})?$ ]] || exit 2
name="Vader5-Control-$version-Experimental-Linux-x86_64.AppImage"
[[ ! -e "$out/$name" && ! -e "$out/$name.zsync" ]] || { echo 'Output already exists' >&2; exit 2; }
check() { printf '%s  %s\n' "$2" "$1" | sha256sum -c -; }
tool="$tools/appimagetool-x86_64.AppImage"
runtime="$tools/runtime-x86_64"
python="$tools/cpython-3.13.18+20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
zsync_rpm="$tools/zsync-0.6.5-2.fc45.x86_64.rpm"
check "$tool" e8c1169c4af66c3184d7ee110713d4be04befe671fa358e2c1591ee840553b03
check "$runtime" 617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46
check "$python" ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7
check "$zsync_rpm" 9c90b0ceb32acdad6ddc0859e79ce66167925dbe05186deb5d77bc0d60b71c7e
pyside="$wheels/PySide6_Essentials-6.8.3-cp39-abi3-manylinux_2_28_x86_64.whl"
shiboken="$wheels/shiboken6-6.8.3-cp39-abi3-manylinux_2_28_x86_64.whl"
check "$pyside" fd57fa0c886ef99b3844173322c0023ec77cc946a0c9a0cdfbc2ac5c511053c1
check "$shiboken" 295a003466ca2cccf6660e2f2ceb5e6cef4af192a48a196a32d46b6f0c9ec5cb
check "$payload/gui/libSDL3.so.0" b3705b37e7f6419bd1126795c411ba9ae48adc23228923ad7ec413819468b6cc
check "$payload/gui/libSDL3-vader5-tester.so" 6a30157aca9d5800f751a9800a4f62f7eb4fbcfef65d5afc596fc3dd7a751479
native="$payload/qt/native-flasher"
flasher=flydigi-vader-5-pro-flasher-78a6dc1
flash_hash=d0da477611c4a094f28dc1de78b6735bd27518a9776e31a38b4ca23a291c6033
check "$native/$flasher" "$flash_hash"
[[ "$(cat "$native/SOURCE-COMMIT.txt")" == 78a6dc1c88bf8de88ebd2236b9b540f6181d2bf4 ]]
steam="$payload/qt/steam-sdl"
# Exact release manifest and each Steam artifact are verified by the same
# application validator, without probing or modifying Steam.
PYTHONPATH="$PWD/qt" python3 -B -c 'from pathlib import Path; import sys; from vader5qt.steam_sdl_fix import SteamFix; SteamFix(artifact_dir=Path(sys.argv[1]))._bundle()' "$steam"
mkdir -p "$stage" "$out"
# This Fedora package was verified against the installed Fedora release
# signing key; replay the exact pinned RPM without installing it. The
# AppImage runtime itself does not depend on RPM or zsyncmake.
mkdir "$stage/zsync-build"
(cd "$stage/zsync-build"; rpm2cpio "$zsync_rpm" | cpio -id --quiet)
zsync="$stage/zsync-build/usr/bin/zsyncmake"
appdir="$stage/AppDir"; app="$appdir/usr/lib/vader5-control"
mkdir -p "$app"
git archive HEAD qt gui factory Gamepad.json START-RU.md README.md docs release-notes patches 60-vader5-sdl.rules | tar -xf - -C "$app"
git rev-parse HEAD > "$app/BUILD-COMMIT"
printf '%s\n' "$version" > "$app/qt/APP-VERSION"
cp packaging/run.py "$app/"
mkdir -p "$app/licenses" "$app/runtime" "$app/qt/native-flasher" "$app/qt/steam-sdl"
cp "$payload/licenses/"* "$app/licenses/"
install -m 755 "$native/$flasher" "$app/qt/native-flasher/"
cp "$native/"{NOTICE.txt,SOURCE-COMMIT.txt} "$app/qt/native-flasher/"
cp -a "$native/licenses" "$app/qt/native-flasher/"
printf '%s  %s\n' "$flash_hash" "$flasher" > "$app/qt/native-flasher/SHA256SUMS.txt"
cp "$steam/"{manifest.json,libSDL3.so.0,steam-sdl-loader.so,steam-sdl-loader.c,SDL-LICENSE.txt,BUILD-SOURCE.txt} "$app/qt/steam-sdl/"
install -m 755 "$payload/gui/libSDL3.so.0" "$payload/gui/libSDL3-vader5-tester.so" "$app/gui/"
unzip -oq "$pyside" -d "$app/runtime"
unzip -oq "$shiboken" -d "$app/runtime"
tar -xzf "$python" -C "$appdir/usr"
install -m 755 packaging/appimage/AppRun "$appdir/AppRun"
install -m 644 packaging/appimage/io.github.AltMugen.Vader5Control.desktop "$appdir/"
install -m 644 qt/assets/vader5-icon.png "$appdir/io.github.AltMugen.Vader5Control.png"
mkdir -p "$appdir/usr/share/applications" "$appdir/usr/share/icons/hicolor/256x256/apps"
cp "$appdir/io.github.AltMugen.Vader5Control.desktop" "$appdir/usr/share/applications/"
cp "$appdir/io.github.AltMugen.Vader5Control.png" "$appdir/usr/share/icons/hicolor/256x256/apps/"
ln -s io.github.AltMugen.Vader5Control.png "$appdir/.DirIcon"
# Desktop entries point at the standard launcher name for integration tools.
mkdir -p "$appdir/usr/bin"; ln -s ../../AppRun "$appdir/usr/bin/Vader5-Control"
cp packaging/appimage/THIRD_PARTY_NOTICES.md "$app/licenses/AppImage-NOTICES.md"
# Normalize staged metadata so the same committed source and pinned inputs
# can be replayed reproducibly. Squashfs respects SOURCE_DATE_EPOCH.
export SOURCE_DATE_EPOCH=$(git show -s --format=%ct HEAD)
find "$appdir" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
# No runtime fetch, no auto-update component, no installer. Metadata only.
update='gh-releases-zsync|AltMugen|Vader5-Control|latest|Vader5-Control-*-Linux-x86_64.AppImage.zsync'
(cd "$out"; ARCH=x86_64 "$tool" --appimage-extract-and-run --no-appstream --runtime-file "$runtime" --updateinformation "$update" --file-url "$name" --mksquashfs-opt=-processors --mksquashfs-opt=4 "$appdir" "$out/$name")
# appimagetool may ship an alpha zsyncmake2 that drops a partial final
# block. Never publish its unchecked control file: regenerate from final bytes
# with the pinned Fedora zsyncmake and check exact SHA-1, length and names.
if [[ -f "$out/$name.zsync" ]]; then mv "$out/$name.zsync" "$stage/appimagetool-intermediate.zsync"; fi
touch -d "@$SOURCE_DATE_EPOCH" "$out/$name"
(cd "$out"; "$zsync" -u "$name" -o "$name.zsync" "$name")
python3 - "$out/$name" <<'PYVERIFY'
from pathlib import Path
import hashlib, sys
p = Path(sys.argv[1])
control = p.with_name(p.name + ".zsync")
raw = control.read_bytes().split(b"\n\n", 1)[0].decode("ascii")
header = dict(line.split(": ", 1) for line in raw.splitlines())
with p.open("rb") as stream:
    exact = hashlib.file_digest(stream, "sha1").hexdigest()
if (int(header["Length"]) != p.stat().st_size or header["SHA-1"] != exact
        or header["URL"] != p.name or header["Filename"] != p.name):
    raise SystemExit("Generated zsync control file does not describe the exact final image")
print("zsync exact length, SHA-1, filename and relative URL: OK")
PYVERIFY
(cd "$out"; sha256sum "$name" "$name.zsync" > "$name.sha256"; sha256sum -c "$name.sha256")
printf '%s\n' "$out/$name"
