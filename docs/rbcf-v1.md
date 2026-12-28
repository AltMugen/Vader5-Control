# Stick rebound suppression (RBCF v1)

The independent global RBCF setting controls suppression of opposite-direction
stick overshoot after release from the edge. DBCF kind 13 remains the separate
near-center jitter filter. Neither setting replaces stick calibration.

Only an explicit fresh qualified GPA6 read can expose RBCF (A3 kind 14).
The exact eight-byte record is `RBCF`, version 1, effective enabled (0/1),
status (0 settled / 1 pending / 2 failed), reserved zero. Older/unknown
firmware hides the control; there is no default assumption or implicit write.
Changing the toggle creates a local draft scoped to the read snapshot.

Apply backs up the old record and checks access and scope before sending a
single guarded A4 transaction. Pending disables edits. A4 ACK alone is not
success: bounded read-only polling checks settled status, desired effective
value and an unchanged scope plus other records, including DBCF. Errors
invalidate the cached snapshot; no A7 and no automatic write retry.

Offline tests: `python -m unittest discover -s qt/tests` and
`QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python qt/tests/rebound_ui_smoke.py /tmp/rbcf-ui`.
Physical persistence and rebound behavior require hardware measurement.
