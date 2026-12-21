#!/bin/bash
# Run from repository root with a staged source tree, Python embed zip,
# matching Essentials + shiboken wheel directory and SDL3.dll.
set -eu
dest=$(realpath "$1")
mkdir -p "$dest/runtime"
unzip -oq "$2" -d "$dest/runtime"
for wh in "$3"/*win_amd64.whl; do unzip -oq "$wh" -d "$dest/runtime"; done
printf 'python312.zip\n.\n../qt\n../factory\n' > "$dest/runtime/python312._pth"
cp "$4" "$dest/gui/SDL3.dll"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
magick qt/assets/vader5-icon.png -define icon:auto-resize=256,128,64,48,32,16 "$tmp/icon.ico"
echo "1 ICON \"$tmp/icon.ico\"" > "$tmp/icon.rc"
x86_64-w64-mingw32-windres "$tmp/icon.rc" -O coff -o "$tmp/icon.o"
x86_64-w64-mingw32-gcc -Os -s -mwindows -municode packaging/launcher.c "$tmp/icon.o" -o "$dest/Vader5-Control.exe"
