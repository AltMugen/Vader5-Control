# Native stick filter controls

On qualified 7.2.2.8 GPA6 firmware the app probes read-only command 03. The
request is the normal 32-byte, full-checksum GPA6 body plus HID report ID 0.
A known eight-byte normal response advertises selector capabilities 0x70 in
byte 5 and their live flags in byte 6, with reserved bytes zero and the
configured sleep minutes in byte 9. Selectors 5 (0x10) and 7 (0x40) use
command 13 with two payload bytes, selector and 0/1. Its one-byte result
returns the value, not the selector. Both routes use the firmware's
actual existing filter settings. Auto-center selector 6 is not changed
by this app. No compact legacy frame is sent to GPA6.

The native route is selected only when that complete, non-corrupt capability
report and scoped hardware identity are verified. If DBCF/RBCF are present,
their values must agree with 03; writes use 13, never the older private A4.
Read-only polling checks both 03 state and A3 settlement; a changed scope,
failed persistence, unexpected neighbor bit or ambiguous ACK stops the
sequence. No write retries, no A7 for filter changes. Consecutive identical
03 reads use the existing read-only 07 barrier to avoid radio duplicate
suppression. The private records remain compatible with existing firmware.

Upstream's native-only restoration can also be handled, but only if A3
positively says the private record is absent (status 4, zero length/CRC).
The app checks actual effective 03 readback and does not claim flash
persistence. Malformed or inconsistent capability responses are never a
reason to fall back to private writes. Older custom firmware that does not
answer 03 still uses its existing verified DBCF/RBCF path; a new 03 response
before an old-route write invalidates the snapshot. Stock 7.2 without either
qualified extension remains non-writable for the filters.

The single bottom Apply and explicit confirmation are unchanged. Only changed
parameters are written, each with a scoped backup, independent readback and
partial failure handling. Linux and Windows share the same logical Session
framing. USB/dongle integration of these restored commands must still be
verified on the physical controller; synthetic tests validate exact requests,
all three paths, lost ACKs, disconnection/scope, status errors and no replay.
