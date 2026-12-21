"""Synthetic tests for read-only kind-11 LSTA ownership and fail-closed old firmware."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import synthetic
from vader5qt import model, service


class LstaParseTests(unittest.TestCase):
    def test_valid_lsta_owners_dirty_and_save_error_flag(self):
        for owner, key, label in ((0, 'lght', 'LGHT'), (1, 'ltcf', 'LTCF'), (2, 'lant', 'LANT')):
            status = model.parse_lsta(synthetic.lsta_bytes(owner=owner, dirty=1, flags=1))
            self.assertTrue(status.available)
            self.assertEqual(status.owner, owner)
            self.assertEqual(status.owner_key, key)
            self.assertIn(label, status.owner_label)
            self.assertTrue(status.dirty)
            self.assertTrue(status.save_error)
            self.assertEqual(status.flags, 1)
        clean = model.parse_lsta(synthetic.lsta_bytes(owner=1, dirty=0, flags=0))
        self.assertFalse(clean.dirty)
        self.assertFalse(clean.save_error)
        self.assertFalse(clean.supports_extensions)
        ext = model.parse_lsta(synthetic.lsta_bytes(owner=1, dirty=0, flags=2))
        self.assertTrue(ext.available)
        self.assertTrue(ext.supports_extensions)
        self.assertFalse(ext.save_error)

    def test_invalid_lsta_never_guesses_owner(self):
        bad_blobs = [
            synthetic.lsta_bytes()[:7],
            synthetic.lsta_bytes() + b'\x00',
            synthetic.lsta_bytes(magic=b'LSTB'),
            synthetic.lsta_bytes(version=2),
            synthetic.lsta_bytes(owner=3),
            synthetic.lsta_bytes(dirty=2),
        ]
        for raw in bad_blobs:
            status = model.parse_lsta(raw)
            self.assertFalse(status.available, raw.hex())
            self.assertEqual(status.owner_key, 'unknown')
            self.assertEqual(status.owner_label, 'Не определён')


class LstaServiceTests(unittest.TestCase):
    def _read(self, transport, probe=True):
        return service.read_device_snapshot(
            probe_custom=probe, receiver_factory=synthetic.session_factory(transport))

    def test_kind11_read_via_read_ram_and_kind10_lant_329(self):
        blobs = synthetic.make_blocks(
            include_kind10=True,
            lsta=synthetic.lsta_bytes(owner=1, dirty=1, flags=1))
        transport = synthetic.FakeGpa6Transport(blocks=blobs)
        snapshot = self._read(transport)
        self.assertEqual(transport.ram_reads, [(11, 0)])
        self.assertEqual(transport.writes, [])
        self.assertEqual(transport.saves, [])
        self.assertIsNotNone(snapshot.lsta)
        self.assertTrue(snapshot.lsta.available)
        self.assertEqual(snapshot.lsta.owner_key, 'ltcf')
        self.assertTrue(snapshot.lsta.dirty)
        self.assertTrue(snapshot.lsta.save_error)
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertEqual(rows[11]['state'], 'available')
        self.assertEqual(rows[11]['length'], '8')
        self.assertIn('LTCF', rows[11]['detail'])
        self.assertIn('dirty: да', rows[11]['detail'])
        self.assertIn('ошибка сохранения: да', rows[11]['detail'])
        self.assertEqual(rows[10]['state'], 'available')
        self.assertEqual(rows[10]['length'], '329')
        self.assertIn('отдельный режим', rows[10]['detail'])
        summary = model.snapshot_summary(snapshot)
        self.assertTrue(summary['lstaAvailable'])
        self.assertEqual(summary['lightingOwnerKey'], 'ltcf')
        self.assertIn('LTCF', summary['lightingOwner'])
        self.assertTrue(summary['lstaDirty'])
        self.assertTrue(summary['lstaSaveError'])
        self.assertIn('flags 0x01', summary['lstaNote'])

    def test_old_firmware_without_kind11_does_not_guess_owner(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(include_kind10=False, include_kind11=False))
        snapshot = self._read(transport)
        self.assertEqual(transport.ram_reads, [])
        self.assertIsNotNone(snapshot.lsta)
        self.assertFalse(snapshot.lsta.available)
        self.assertEqual(snapshot.lsta.owner_key, 'unknown')
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertEqual(rows[11]['state'], 'absent')
        self.assertIn('не угадывается', rows[11]['detail'])
        summary = model.snapshot_summary(snapshot)
        self.assertEqual(summary['lightingOwnerKey'], 'unknown')
        self.assertEqual(summary['lightingOwner'], 'Не определён')
        self.assertFalse(summary['lstaAvailable'])
        self.assertIn('не угадывается', summary['lstaNote'])
        # Only a read-only digest for kind 11 was attempted, no chunk read.
        chunk_11 = [
            payload for command, payload in transport.commands
            if command == 0xa3 and len(payload) >= 2 and payload[0] == 0
            and payload[1] == 11
        ]
        self.assertEqual(chunk_11, [])

    def test_malformed_lsta_size_and_envelope_fail_closed(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes(magic=b'BAD!')))
        snapshot = self._read(transport)
        self.assertFalse(snapshot.lsta.available)
        self.assertEqual(snapshot.lsta.owner_key, 'unknown')
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertEqual(rows[11]['state'], 'error')
        self.assertEqual(rows[11]['stateLabel'], 'Формат LSTA')
        self.assertEqual(model.snapshot_summary(snapshot)['lightingOwnerKey'], 'unknown')

        short_transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=b'LSTA\x01\x01\x00'))
        short_snapshot = self._read(short_transport)
        self.assertEqual(short_transport.ram_reads, [])
        self.assertFalse(short_snapshot.lsta.available)
        short_rows = {row['kind']: row for row in model.capability_rows(short_snapshot)}
        self.assertEqual(short_rows[11]['state'], 'mismatch')
        self.assertIn('8', short_rows[11]['detail'])
        self.assertEqual(model.snapshot_summary(short_snapshot)['lightingOwnerKey'], 'unknown')

    def test_disabled_extended_probe_sends_no_kind11_requests(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes()))
        snapshot = self._read(transport, probe=False)
        self.assertEqual(transport.ram_reads, [])
        kind11 = [
            payload for command, payload in transport.commands
            if command == 0xa3 and len(payload) >= 2 and payload[1] == 11
        ]
        self.assertEqual(kind11, [])
        self.assertFalse(snapshot.lsta.available)
        self.assertEqual(snapshot.lsta.reason, 'disabled')
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertEqual(rows[11]['state'], 'disabled')


if __name__ == '__main__':
    unittest.main()
