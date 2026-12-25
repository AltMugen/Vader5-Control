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
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
name=Vader5-Control-$version
dest=$stage/$name
mkdir "$dest"
git archive HEAD qt gui factory Gamepad.json START-RU.md README.md docs release-notes 60-vader5-sdl.rules | tar -xf - -C "$dest"
mkdir "$dest/licenses"
native=$(realpath "${NATIVE_FLASHER_BUNDLE:?missing pinned native flasher bundle}")
(cd "$native" && printf '%s\n' \
  'a7507e5d00a5b2564286e407757dabda4ea92899dd1f489fba6009982d6dbb80  flydigi-vader-5-pro-flasher-57b1769' \
  '806f0704ca37f3cbc8e1b3745035cd6115616086812afb9af3ba54d41ddf7c0a  flydigi-vader-5-pro-flasher-57b1769.exe' | sha256sum -c -)
[[ "$(cat "$native/SOURCE-COMMIT.txt")" == "57b1769eb2a7c853c4ef5acd46b101f4b00ce3fd" ]]
mkdir "$dest/qt/native-flasher"
cp "$native"/{flydigi-vader-5-pro-flasher-57b1769,flydigi-vader-5-pro-flasher-57b1769.exe,NOTICE.txt,SHA256SUMS.txt,SOURCE-COMMIT.txt} "$dest/qt/native-flasher/"
cp -a "$native/licenses" "$dest/qt/native-flasher/"
git rev-parse HEAD > "$dest/BUILD-COMMIT"
printf '%s\n' "$version" > "$dest/qt/APP-VERSION"
cp /usr/share/licenses/qt6-qtbase/{LGPL,GPL}-3.0-only.txt "$dest/licenses/"

cp "$SDL_SOURCE_DIR/LICENSE.txt" "$dest/licenses/SDL.txt"
case $platform in
windows)
    bash packaging/build-win.sh "$dest" "$6" "$5" "$4"
    (cd "$stage" && zip -q -r "$out/$name-Windows-x64.zip" "$name")
    ;;
linux)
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
