# Architecture

## Flow

1. `fetch-kit` verifies the official Space Station 4.2.2.3 installer, extracts
   it with `innoextract` v1.13.0, copies `FirmwareConsole.exe`, original
   `jl_firmware_upgrade_x64.dll`, `hidapi.dll`, Main's `tool/mhtool` directory,
   SI 3.6.0.5, legacy SI 3.5.1.8 and the official CDN Main/RF/Dongle images into
   `dist/kit`, checking every pinned SHA-256.
2. `verify-kit` checks only local files; no hardware is touched.
3. `update-controller` reads command-1 identity over the `37d7:2401` vendor HID
   interface (legacy 7.1 or GPA6 7.2), plans phases with `planner.py`, and sends
   the official SwitchUsb request (`0x1F <chip_module>`) before each phase.
   Phase order is fixed: SI (`chip_module=2`, `chip_type=9`), RF
   (`1`, `2`), Main (`0`, `5`). After each phase it waits for reconnect and
   verifies exact target versions.
4. SI transition is `057e:2009` -> `4c4a:2342 BR23 UBOOT1.00`. Linux may need
   the USB-storage rescan/rebind helper, which touches only that device's
   interface.
5. Linux starts `linux_bridge/server.py`, which binds `127.0.0.1`, authenticates
   a per-run token and forwards vendor-only SCSI CDBs via SG_IO to the verified
   `/dev/sgN`. `linux_bridge/bridge.c` is our proxy DLL placed under the
   original JL DLL name; the official original is renamed `.orig.dll`. Only the
   configured raw drive letter is intercepted.
6. Official `FirmwareConsole.exe` runs natively on Windows or under Wine on
   Linux. Success requires return code 0, a success token in stdout, no
   `failed` token, empty stderr, and a post-restart version/feature check.
7. `update-receiver` is a separate dongle-mode operation (`chip_module=6`,
   `chip_type=2`) with its own pre/post version checks.
