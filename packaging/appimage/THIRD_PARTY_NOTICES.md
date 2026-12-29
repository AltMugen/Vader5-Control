# AppImage build inputs

The portable Linux image contains the existing Qt/PySide6, SDL and native Go
components with their license notices (see the adjacent licenses and component
directories). No firmware images are bundled. CPython 3.13.18 is the
[Python Build Standalone](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215)
x86_64 GNU install-only stripped distribution; its license is in the
`usr/python` tree. See the upstream project's notices for statically linked
dependencies.

The outer type-2 runtime is from [AppImage/type2-runtime](https://github.com/AppImage/type2-runtime).
Build tools: [AppImage/appimagetool](https://github.com/AppImage/appimagetool)
and classic zsyncmake from the signed Fedora zsync 0.6.5 package (Artistic License 2.0).
The precise verified input SHA-256 values are in `packaging/appimage.sh`.
