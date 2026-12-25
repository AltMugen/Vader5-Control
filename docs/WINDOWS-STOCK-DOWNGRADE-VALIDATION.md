# Windows stock SI downgrade verification

On December 25, 2026, a physical Windows F5 with Main 7.1.5.4, factory SI 3.6.0.5 and RF 1.0.4.8 underwent an explicitly confirmed stock SI 3.5.1.8 update using native 1d13370. The pre-confirmation and post-confirmation source checks passed and programming completed. A transport failure interrupted the second post-program read; no write or reset was retried.

The new 3fc721e executable performed the separate read-only verify-si-written diagnostic. It verified all 524288 physical bytes, including the exact factory target and unchanged original tail. Normal return to the same controller, port and Main/SI/RF versions was independently confirmed. The expected downgrade result was SI 3.5.1.8. No other chip was written in this test.

The normal 3fc721e path uses one complete expected-byte read-only comparison and a bounded retry for transient read failures. This verifies the actual recovered downgrade and the diagnostic path, not an uninterrupted 3fc721e write/reset sequence or the opposite SI upgrade on Windows. The source whitelist, before-write backup and explicit confirmation remain mandatory. No private source data, backup hashes, serials or device identifiers are included.
