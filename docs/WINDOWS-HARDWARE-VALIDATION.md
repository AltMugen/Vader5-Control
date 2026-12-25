# Windows hardware validation: native flasher 9178594

Validated by the project owner and supervising agent on December 25, 2026 using a physical Flydigi Vader 5 Pro (F5) and Windows 11 x64 native executable, elevated for BR23 access. Exact build commit `91785945a855d38e1fbadb9d11b31260d97af783` (Windows SHA-256 `00b3f16dbab1001252cc0424f692fbb54f419f5b0c8f1277168292c22c796fa8`).

- Source reported Main 7.1.5.4 / SI 3.6.0.5 / RF 1.0.4.8. Source SI contained previously validated waiting/startup RGB-only modifications to factory 3.6.0.5.
- Explicit compatible-lighting-source opt-in and exact original SI 3.6.0.5 UFW reference and target. Normal dry-run passed; no update mode entered in dry-run.
- Actual native workflow verified the pinned loader, fresh matching full SI reads and newly saved private backup, source structure and original code/layout/marker; separate interactive write confirmation required.
- Stock SI 3.6.0.5 target readback verified byte-for-byte; all 290816 bytes outside the 233472-byte stock firmware prefix preserved. No other chip written by this test.
- Reset response timed out during USB transition, but no repeat was sent; unchanged normal controller identity, port, reported Main/SI/RF versions and CRC were verified. CLI exit 0 confirmed success.

This confirms the narrowly scoped Windows same-version **factory restoration** path for validated RGB-only modifications under legacy Main with RF 1.0.4.8, not generic third-party SI code, arbitrary bootloader/VM compatibility, other hardware revisions, or additional Windows update sequences. Factory legacy/upgrades retain their own eligibility and physical test requirements. Private source bytes, backup digests, device identifiers, and personal palette values are deliberately not published.

The executable, its source bundle and build identity are unchanged; this is a separate provenance note only.
