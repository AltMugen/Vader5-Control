# Linux x86_64 AppImage (experimental local preview)

**Experimental: firmware flashing via AppImage has not yet been tested on hardware. Use the regular installed app for flashing.**

The AppImage is a separate portable package; it does not replace the existing
`.run` installer or migrate its desktop shortcut. It includes a pinned standalone
Python 3.13.18, Qt/PySide6 6.8.3, the private tester SDL, the pinned native Go
flasher and the independently verified Steam SDL payload. The host still needs
a compatible x86_64 Linux system (glibc 2.28+ initially targeted; actual distro
coverage is not yet established), the display stack/graphics driver, X11 or
Wayland, HID permissions and a supported visible terminal for firmware tasks.
No system Python, Qt or installer is needed at runtime.

Run as a regular user:

```sh
chmod +x Vader5-Control-2.2.7-local.004-Experimental-Linux-x86_64.AppImage
./Vader5-Control-2.2.7-local.004-Experimental-Linux-x86_64.AppImage
# Without a usable FUSE device:
./Vader5-Control-2.2.7-local.004-Experimental-Linux-x86_64.AppImage --appimage-extract-and-run
```

The preview retains the existing XDG settings, profiles, release notifications,
backups and application lock. Close the installed application before starting
the AppImage. No desktop/menu or system changes happen at startup. The
AppImage contains a standard desktop entry and icon for optional integration
by a user's desktop/AppImage integration tool; keep the image in a stable,
user-controlled location if integrating or running firmware terminal tasks.
Removing the file does not delete settings.

## Firmware and Steam safety

- Do not use sudo on the AppImage. Its launcher rejects root. Native Main/SI
  and SI backup preserve the existing explicit per-component confirmation:
  SHA-256-checked native executable, loader and selected images are copied into
  a private per-user staging directory outside the image. Only the staged Go
  CLI uses sudo in the visible terminal; root never accesses a user-only FUSE
  mount. After the operation the existing completion/lock and readback
  requirements apply. The detached worker reopens the original AppImage as
  the user via extract-and-run, independently of the original mount. Do not
  move/delete the AppImage until the terminal exits. Manually extracted AppDir
  launch remains possible with that directory kept available.
- The old arbitrary-binary/factory Wine/DLL tools are intentionally unavailable
  in this portable build; use the built-in automatic or manual native plan.
  The .run/source/Windows legacy paths are unchanged. USB permission rules,
  physical firmware operations and sudo behavior have not been validated by
  automated portable-build tests. No firmware images are bundled.
- Steam SDL is an explicit reversible action, not an AppImage startup action.
  The signed, independent SDL catalog still verifies its downloadable patch; the embedded 2.2.7 fallback is unchanged.
  The existing verified payload is copied into its persistent user data
  directory with a receipt; Steam's launcher never points into the FUSE mount.
  Restore the fix from the app before abandoning it if desired. Neither the
  package nor these tests modify the user's actual Steam installation.

## Build locally

From a clean committed checkout:

```sh
packaging/appimage.sh /path/fresh-stage /path/output /path/released-linux-payload \
  /path/qt-linux-wheels /path/appimage-toolchain
```

The payload is the staged 2.2.7 Linux release (native binary, SDL and Steam
artifact pins must match). The script builds from committed source and verifies
every executable/content input's pinned digest. Toolchain sources:
- Official [appimagetool continuous release](https://github.com/AppImage/appimagetool/releases/tag/continuous).
- Official [type-2 runtime continuous release](https://github.com/AppImage/type2-runtime/releases/tag/continuous).
- [Python Build Standalone 20261215](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215),
  CPython 3.13.18 GNU install-only stripped x86_64.
- Signed Fedora 45 package `zsync-0.6.5-2.fc45.x86_64.rpm` (Fedora repository),
  containing classic zsyncmake. Extracted locally, never installed; Fedora's
  package signature and exact SHA-256 were verified. Build hosts need
  `rpm2cpio` and `cpio`. The appimagetool-bundled alpha zsyncmake2 was observed
  to omit the final partial block, so its intermediate metadata is discarded.

The exact hashes are in the script. The final zsync length and SHA-1 are checked against the entire AppImage. The committed timestamp and staged file times are normalized for repeatable builds. Continuous tool versions may be replaced
upstream; preserve the verified files or explicitly review new pins.
The resulting candidate is stamped `2.2.7-local.004` by default, with a
`.zsync` control file and SHA256 checksums. AppImage update metadata targets
the future official GitHub release assets; it does **not** make a local build
published or enable unattended updating. Ordinary update notifications still
open the existing release page. Publishing both matching AppImage and zsync
assets is required before external delta updates can work; no such upload
occurs in this build script.

The tested host, libraries, permissions and Wayland/X11/FUSE limits must be
reported separately. Automated tests only exercise local files and synthetic
transports, never physical HID, USB, Steam games or a firmware write.

---

## AppImage для Linux (экспериментальная локальная сборка)

**Экспериментальный AppImage: прошивка через AppImage пока не проверялась на устройстве. Для прошивки используйте обычную установленную версию.**

Запускайте файл без sudo. Python и Qt уже внутри; если FUSE недоступен,
добавьте `--appimage-extract-and-run`. Настройки и бэкапы остаются в прежних
пользовательских каталогах. Закройте установленную копию программы перед
запуском. Ярлык в меню автоматически не создаётся; используйте интегратор
AppImage или стабильный путь к файлу. Установщик .run и сборка Windows
не изменены.

Встроенное автоматическое и ручное обновление прошивок, включая SI, остаётся
раздельным: проверенная копия Go-прошивальщика и файлы готовятся вне временной
точки монтирования, sudo запрашивается только в видимом терминале. Старый
режим Wine/DLL и произвольный прошивальщик в AppImage отключены. Не перемещайте
файл AppImage до завершения терминала. Исправление Steam SDL хранит проверенные
файлы и запись восстановления в пользовательском каталоге, не в AppImage;
оно применяется только отдельным действием. Физические операции не
проверялись при создании переносимой сборки.
