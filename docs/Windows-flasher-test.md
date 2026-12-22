# Windows flasher validation — 2026-12-22

Go commit `3f534d92f81ff5879fe16a3204779f914d3aa0df`, Go 1.27.3,
Windows/amd64, CGO disabled. Wine 11.23 Staging on Fedora, isolated
prefix with Wine USB and bus DLLs disabled. No physical writes.

- Windows test executable: 55 top-level tests passed, including Windows
  SCSI_PASS_THROUGH_DIRECT ABI layout, simulated Main/RF/SI transfers,
  command-line guards, source digest, readback, backup and protected-tail checks.
- Separate repeat with reverse SI simulation enabled passed.
- Exact bundled Windows CLI: version/help, offline verification of six stock
  images and one custom Main; malformed image rejected.
- Windows Python 3.12 / PySide6 6.8.3 / SDL3 application self-test passed
  with native Go bundle included and Qt offscreen.
- Neither Wine nor mock transport proves the physical Windows HID/BR23
  re-enumeration, disk-interface selection, driver permissions or SCSI
  pass-through. Keep the physical Windows warning and manual confirmation;
  do not recommend physical flashing through Wine.

On Linux, the full Main/SI cycle through the GUI has independently passed on
one controller in both directions. This is not a guarantee of other devices.
