# Tester ownership and settings

Flydigi SDL 3.4.4 intentionally leaves the default shared "SDL" claim
active on close because another process may use it. Main 7.2.2.8 can retain
it for 60,000 ticks. This is separate from cached configuration access.

The native tester uses a private, hash-pinned Linux/Windows SDL build before
the external installed driver SDL. The patch captures a new random 20-byte
owner (V5T- plus 16 hex digits) per opened exact Vader 5 Pro 7.2.2.8 handle,
sends it in its normal acquire heartbeats and uses the same token for one
best-effort release on close. It never releases the shared SDL name or
sends an unscoped host HID release. Firmware compares owner bytes. Other
programs and other devices are outside that token/handle. Default SDL
behavior is unchanged without the explicit validated hint. Unplug/crash or
an unpatched fallback can still require the firmware timeout.

On stop/leave, the application asynchronously checks only the volatile
GET_CONTROL and existing snapshot identity/profile state. It updates that
field and rebinds unchanged drafts instead of discarding them. A real scope
change or failed read invalidates the snapshot. A still-active foreign claim
remains blocked; no automatic setting write, release or third-party access
change. Native configuration commands retain their existing fresh scoped guards.

The original patched SDL sources are accompanied by the two additional
platform-specific patches under patches/. Package creation requires the
matching private SDL file via TESTER_SDL_LIBRARY; the ordinary SDL fallback
is shipped separately. The app does not replace system, driver or Steam SDL.
Linux portable GLIBC baseline is 2.28 (actual maximum referenced 2.27);
Windows is a MinGW x64 cross-build. Real hardware release behavior must be
checked independently of synthetic/packaged automated tests.
