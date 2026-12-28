# Temporary Steam SDL fix (Linux x86_64)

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
and changes `07ac0417f0625f28f575a52aec9ace384ac50695` and
`5f269607a0a73209bad2f4b4e41ae1420e3fc865`. It includes a scoped loader with an
explicit runtime-directory guard. The packaged manifest and each artifact
are independently pinned. The source recipe in `qt/steam-sdl-build/` can
rebuild the compatibility payload; distribution-specific headers may change
binary output, so a new build is not automatically admitted by this app.
The portable release build requires glibc 2.27 or newer; the app's Linux
package has its own runtime requirements. Windows does not include this
optional payload.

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
