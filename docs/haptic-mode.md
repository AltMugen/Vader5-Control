# HAPT trigger mode

The Vibration page displays the stored and selected effective HAPT modes by
name. Presets and temporary overrides can select a different effect from the
stored profile. Effective mode is the selected HAPT effect, not measured
physical feedback; the independent HCFG source and game input still apply.

On a qualified, freshly read custom GPA6 profile with exact HCFG v1 and HAPT
v2 records, each LT/RT can be independently changed between Off and Wave
through an explicit confirmation. Unknown/Program modes, preset, override or
unknown parameter bytes are read-only. Same-mode selections are no-ops; an
existing Wave is not rewritten. Off → Wave uses the documented 00 40 01.
The command is stock profile area 0, target side 0/1, 0x53. Kind 6 remains
read-only through A3, never generic A4. The full 64-byte source is backed up,
scope/identity/access and unrelated records are checked before and after the
single command. No retries or A7. The firmware schedules persistence after
30 seconds; live RAM readback is verified, not durable flash. During this
time keep the controller connected and do not switch profiles.

The normal Apply buttons for mapping, axes and vibration curves remain
guarded, explicit and confirmed without a separate arming checkbox.
