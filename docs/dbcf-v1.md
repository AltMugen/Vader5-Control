# Optional global stick filter in Vader5 Control

The Sticks page offers a global DBCF jitter-filter toggle only after an explicit device
snapshot finds a qualified GPA6 Main and exact DBCF v1 record (kind 13). There
is no write or implicit navigation probe. Unknown, unsupported, or old stock
firmware hides the card. The 7.1 legacy hardware-settings panel stays unchanged.
The setting controls both sticks across all profiles, not an XMUL profile.
It leaves automatic center adjustment, rebound, calibration and default vendor
settings alone. Minor fluctuations can be exposed with the filter disabled.

A3 digest/single full 8-byte page: magic `DBCF`, version 1, effective enabled
(0/1), status (0 settled / 1 pending / 2 failed), reserved zero. Exact readback and
identity are checked. Selecting the switch only changes a local draft; Apply
backs up the original scoped bytes, verifies device/access/fingerprint, then
uses a full A4 transaction with all eight bytes, desired enabled in byte 5 and
reserved bytes 6–7 zero. Pending cannot be edited or written again. A4 ACK alone
is not proof of persistence: the app waits boundedly on read-only status and
requires effective desired state and settled status *plus* a fresh unchanged
A1/global/other-probes snapshot before reporting success. Errors or timeouts
invalidate the cached snapshot; no A7, no automatically repeated A4, no output
other than the setting. The firmware owns the storage verification; the app
cannot separately inspect physical flash or measure actual stick jitter.

Run the offline synthetic tests (no USB or installation):

```sh
python -m unittest discover -s qt/tests
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python qt/tests/debounce_ui_smoke.py /tmp/dbcf-ui
```

This isolated patch starts at release `927302af208beedd2cbce1bc0f51d0b0036a0928`
and touches the device codec, snapshot service, Sticks page and bridge only. It
does not change native flasher, firmware catalog, updater, SI or unrelated UI.
The application requires a firmware with the asynchronous DBCF contract; older
firmware is untouched. Real Linux/Windows hardware and reboot persistence remain
to be tested before release.
