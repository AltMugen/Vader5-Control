# Sticks: one page Apply

The GPA6 Sticks page shows active-profile axes and the two independent global
filters DBCF/RBCF. One Apply at the bottom applies only modified sections.
Changing a checkbox or curve changes only the draft; Reset clears this page's
draft, not triggers or other pages. Legacy hardware remains unchanged.

XMUL and DBCF/RBCF are separate firmware transactions, not atomic. Before the
first write the app qualifies identity, access, active profile, all record
fingerprints and each requested source. For a curve change, the existing
profile-switch confirmation is shown once. Writes are ordered axes, DBCF,
RBCF, skipping unchanged sections. Each uses its original backup and exact
readback guards. The next step uses only the fresh verified snapshot. Axis
A7 requests saving; flash is not independently verified. Each global filter
uses its own asynchronous verified persistence, no A7.

Any failure stops the sequence immediately. The result names verified,
unconfirmed, and not-started steps. There is no automatic replay or rollback.
A read-only reconciliation retains unresolved drafts only if all records
match the last verified scope exactly; otherwise the snapshot is invalidated
and the user must reread. Pending overlapping XMUL drafts in mapping or
vibration must be finished first rather than silently overwritten.
