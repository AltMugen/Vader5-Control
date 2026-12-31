#!/bin/bash
# Usage: bundle.sh platform staging-dir destination SDL-library wheels [python-embed.zip]
# Run in a clean release checkout. Pass staged, Flydigi-patched SDL 3.4.4.
# NATIVE_FLASHER_BUNDLE must contain the pinned CLI from qt/build-native-flasher.sh.
set -euo pipefail
platform=$1
mkdir -p "$2" "$3"
stage=$(realpath "$2")
out=$(realpath "$3")
version=${VERSION:-$(cat qt/APP-VERSION)}
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-local\.[0-9]{3})?$ ]] || exit 2
name=Vader5-Control-$version
dest=$stage/$name
mkdir "$dest"
git archive HEAD qt gui factory Gamepad.json START-RU.md README.md docs release-notes patches 60-vader5-sdl.rules | tar -xf - -C "$dest"
mkdir "$dest/licenses"
native=$(realpath "${NATIVE_FLASHER_BUNDLE:?missing pinned native flasher bundle}")
(cd "$native" && printf '%s\n' \
  '8cd16e327a2ed4e1238635ab119729846dd49289ea14307c1b0a047d2a26458c  flydigi-vader-5-pro-flasher-73922bf' \
  '986cf15d39ac70f2d62c0ad44849e15f85e25657945552eeb714ed18c2d6e3fa  flydigi-vader-5-pro-flasher-6ec0da9.exe' | sha256sum -c -)
[[ "$(cat "$native/SOURCE-COMMIT.txt")" == "73922bff57edeef095b6f573e41f0edd676bb625" ]]
[[ "$(cat "$native/SOURCE-COMMIT-WINDOWS.txt")" == "6ec0da954cf9eba37ec2b84fc3d31283803e0de8" ]]
mkdir "$dest/qt/native-flasher"
cp "$native"/{flydigi-vader-5-pro-flasher-73922bf,flydigi-vader-5-pro-flasher-6ec0da9.exe,NOTICE.txt,SHA256SUMS.txt,SOURCE-COMMIT.txt,SOURCE-COMMIT-WINDOWS.txt} "$dest/qt/native-flasher/"
cp -a "$native/licenses" "$dest/qt/native-flasher/"
git rev-parse HEAD > "$dest/BUILD-COMMIT"
printf '%s\n' "$version" > "$dest/qt/APP-VERSION"
cp /usr/share/licenses/qt6-qtbase/{LGPL,GPL}-3.0-only.txt "$dest/licenses/"

cp "$SDL_SOURCE_DIR/LICENSE.txt" "$dest/licenses/SDL.txt"
# Private tester library; do not replace the ordinary SDL shipped for fallback.
tester=$(realpath "${TESTER_SDL_LIBRARY:?missing app-private tester SDL library}")
case $platform in
linux)  tester_hash=6a30157aca9d5800f751a9800a4f62f7eb4fbcfef65d5afc596fc3dd7a751479; tester_name=libSDL3-vader5-tester.so ;;
windows) tester_hash=5937d0edeae83907f82e712eff0940c6b9f58522980bf05536a55764c8ab1d1e; tester_name=SDL3-vader5-tester.dll ;;
*) exit 2 ;;
esac
printf '%s  %s\n' "$tester_hash" "$tester" | sha256sum -c -
install -m 755 "$tester" "$dest/gui/$tester_name"
case $platform in
windows)
    # Optional temporary Steam client fix, separate from the tester SDL.
    if [[ -n "${STEAM_SDL_WINDOWS_BUNDLE:-}" ]]; then
        win_sdl=$(realpath "$STEAM_SDL_WINDOWS_BUNDLE")
        PYTHONPATH="$PWD/qt" python3 -B -c 'from pathlib import Path; import sys; from vader5qt.steam_sdl_windows import WindowsSteamFix; WindowsSteamFix(artifact_dir=Path(sys.argv[1]))._bundle()' "$win_sdl"
        mkdir "$dest/qt/steam-sdl-windows"
        cp "$win_sdl"/{steam-sdl-fix.exe,SDL3-experimental.dll,SDL3-merged.dll,SDL-LICENSE.txt,README-RU.txt} "$dest/qt/steam-sdl-windows/"
        cp -a "$win_sdl/sources" "$dest/qt/steam-sdl-windows/"
    fi
    bash packaging/build-win.sh "$dest" "$6" "$5" "$4"
    (cd "$stage" && zip -q -r "$out/$name-Windows-x64.zip" "$name")
    ;;
linux)
    # The optional Steam-only SDL build is pinned independently of the
    # tester library. Do not fetch or compile anything during install.
    steam_sdl=$(realpath "${STEAM_SDL_BUNDLE:?missing pinned Steam SDL fix bundle}")
    PYTHONPATH="$PWD/qt" python3 -B -c 'from pathlib import Path; import sys; from vader5qt.steam_sdl_fix import SteamFix; SteamFix(artifact_dir=Path(sys.argv[1]))._bundle()' "$steam_sdl"
    mkdir "$dest/qt/steam-sdl"
    cp "$steam_sdl"/{manifest.json,libSDL3.so.0,steam-sdl-loader.so,steam-sdl-loader.c,SDL-LICENSE.txt,BUILD-SOURCE.txt} "$dest/qt/steam-sdl/"
    mkdir "$dest/runtime"
    for wh in "$5"/*manylinux*x86_64.whl; do unzip -oq "$wh" -d "$dest/runtime"; done
    cp "$4" "$dest/gui/libSDL3.so.0"
    cp packaging/run.py "$dest/"
    installer="$out/$name-Linux-x86_64.run"
    cat packaging/linux.run.in > "$installer"
    tar -C "$dest" -czf - . >> "$installer"
    chmod +x "$installer"
    ;;
*) exit 2 ;;
esac
