# Temporary Steam SDL fix (Linux x86_64 and Windows x64)

## Linux

Overview offers an explicit version check, install/update and restore of the
per-user Steam launcher. This is separate from application-private tester SDL
and the Linux Native/Padctl services. No Steam installation files, system SDL,
services, xpad or other games are modified. Close Steam before any change.

The offered fix is qualified only for the observed factory Steam SDL revision
`SDL-release-3.4.0-2139-gc53ff74f2`. Other revision strings are not interpreted
as older or newer merely from a version number. No override is offered for an
unknown/updated revision. The installed wrapper additionally compares the
exact stock file and artifact hashes on each fresh launch: if they have changed or
are missing, the wrapper launches Steam without our preload. The validated loader keeps the selected Steam runtime scope, without retrying
a failed private load or changing SDL within a running process. After any
Steam client update, exit Steam completely and start it again via the wrapper
so qualification runs on the fresh launch. Nothing is
updated or restored automatically. Flatpak and multiple ambiguous native
installations are not supported.

The pinned compatibility build uses SDL base `c53ff74f24a450f4e6526499673426ab78b2f15d`
with the Flydigi driver, type definitions and mapping backported from
[03d2d422](https://github.com/libsdl-org/SDL/commit/03d2d4224b). This includes
Savely's query/checksum fixes, firmware-specific checksum gating, a 50 ms rumble
interval, and asynchronous identification. The Xbox endpoint may appear after
an initial 4.5 second identification timeout while a receiver awaits a pad.
It includes a scoped loader with an
explicit runtime-directory guard. The packaged manifest and each artifact
are independently pinned. The source recipe in `qt/steam-sdl-build/` can
rebuild the compatibility payload; distribution-specific headers may change
binary output, so a new build is not automatically admitted by this app.
The portable release build requires glibc 2.27 or newer; the app's Linux
package has its own runtime requirements. Windows uses a separate payload.

The manager writes only `~/.local/bin/steam`, an optional user
`steam.desktop`, and its private data under `vader5-control/steam-sdl`.
Existing unknown custom launchers are refused. Recognized earlier Vader5
launchers can be migrated or restored to a neutral wrapper without our SDL
preload while leaving other user desktop actions intact. The app preserves
exact launcher/desktop backups and refuses restoration when a file has been
changed by another program. Interrupted operations retain a recovery receipt.
Use the per-user wrapper (or the configured desktop entry) to start Steam.
Restore stock SDL before removing Vader5 Control if the override is no longer
wanted; app uninstall intentionally retains the user's data and builds.

Portable build provenance and the source license are included beside the
compatibility binary; see `qt/steam-sdl/BUILD-SOURCE.txt` in the Linux package.

## Windows

The optional client-specific patch is installed manually in Overview. It checks
PE x64 architecture, compatible export names and ordinals, and payload hashes;
it does not require a fixed Steam client release. It saves the exact original
DLL outside Steam, writes in place at its original length, and verifies the
result. Restore verifies a receipt and exact original SHA-256. Steam and games
must be closed before changing the file. Steam updates and file integrity
checks remain enabled and may restore the original; no automatic reapplication.
Compatibility of a previously unknown DLL is experimental even with matching
exports. The app-private tester DLL is not modified. Source and build recipe:
`qt/steam-sdl-windows-build/`.
