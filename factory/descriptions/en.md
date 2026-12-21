# Draft description (EN)

**Vader 5 Pro — factory transition to the 7.2.2.8 set.** This local utility
prepares the official Space Station 4.2.2.3 inputs and official Flydigi images,
verifies every SHA-256, and updates the wired controller strictly in the order
**SI/JL 3.6.0.5 -> RF 1.0.4.8 -> Main 7.2.2.8**. Main is never installed
first: new Main with old SI 3.5.1.7/3.5.1.8 breaks the auxiliary board. The USB
receiver (dongle) 0.4.8.5 is updated separately by `update-receiver` in dongle
mode, with checks before and after.

- On Windows it runs the stock `FirmwareConsole.exe` with `jl_firmware_upgrade_x64.dll`.
- On Linux/Wine a local SCSI bridge intercepts only the DLL's raw `\\?\D:`
  access and forwards verified commands through SG_IO to the exact same BR23
  physical USB port. Other disks are never exposed.
- If Linux reports xHCI descriptor error -75, use a USB-C OTG hub; the tool can
  also rescan/rebind only the target USB Mass Storage interface to `usb-storage`.
- Proprietary images and DLLs stay only in local `dist/` and are not tracked in Git.

Close Steam, games, Space Station and other controller software first. Keep USB
connected during flashing. This is not a recovery tool: after a failure do not
blindly retry flashing.
