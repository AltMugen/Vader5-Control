"""Synthetic offline tests for the read-only A3 snapshot and apply service."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import synthetic
from vader5qt import compat, model, service

lighting = compat.lighting
codec = compat.dynamic_lighting


class SnapshotServiceTests(unittest.TestCase):
    def test_reads_identity_kinds_4_5_8_9_10_with_expected_fixtures_read_only(self):
        transport = synthetic.FakeGpa6Transport()
        snapshot = service.read_device_snapshot(
            probe_custom=True, receiver_factory=synthetic.session_factory(transport))
        self.assertEqual(snapshot.dialect, 'gpa6')
        self.assertIsNotNone(snapshot.config)
        self.assertEqual(snapshot.config.effect, 'solid')
        self.assertEqual(snapshot.config.brightness, 60)
        self.assertEqual(snapshot.config.colors, ['#123456'])
        # Only read commands were sent; no A4 write and no A7 save.
        commands = [command for command, _payload in transport.commands]
        self.assertNotIn(0xa4, commands)
        self.assertNotIn(0xa7, commands)
        self.assertEqual(transport.writes, [])
        self.assertEqual(transport.saves, [])
        self.assertEqual(snapshot.probes[4].status, 0)
        self.assertEqual(snapshot.probes[4].total, len(synthetic.lght_block()))
        self.assertEqual(snapshot.probes[5].status, 0)
        self.assertEqual(snapshot.probes[5].total, 912)      # XMUL variable length
        self.assertEqual(snapshot.probes[8].total, 137)      # LTCF v2
        self.assertEqual(snapshot.probes[9].total, 97)       # LTRX v1
        self.assertEqual(snapshot.probes[10].status, 4)      # kind 10 absent
        capabilities = snapshot.capabilities
        self.assertTrue(capabilities.lighting.available)
        self.assertEqual(len(capabilities.lighting.record.raw), 137)
        self.assertTrue(capabilities.reactions.available)
        self.assertEqual(len(capabilities.reactions.record.raw), 97)
        self.assertFalse(capabilities.animation.available)

        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertEqual(set(rows), {4, 5, 8, 9, 10, 11})
        self.assertEqual(rows[4]['state'], 'available')
        self.assertIn('solid', rows[4]['detail'])
        self.assertIn('не определяет', model.KIND_META[4]['note'])
        self.assertEqual(rows[5]['state'], 'available')
        self.assertEqual(rows[5]['length'], '912')
        self.assertIn('переменной длины', rows[5]['detail'])
        self.assertEqual(rows[8]['state'], 'available')
        self.assertEqual(rows[8]['length'], '137')
        self.assertIn('LTCF v2', rows[8]['detail'])
        self.assertEqual(rows[9]['state'], 'available')
        self.assertEqual(rows[9]['length'], '97')
        self.assertIn('LTRX v1', rows[9]['detail'])
        self.assertEqual(rows[10]['state'], 'absent')
        self.assertEqual(rows[10]['status'], '4')
        self.assertIn('kind 10', rows[10]['note'])
        self.assertEqual(rows[11]['state'], 'absent')
        self.assertIn('не угадывается', rows[11]['detail'])

    def test_disabled_custom_probe_sends_no_kind_8_9_10_digest(self):
        transport = synthetic.FakeGpa6Transport()
        snapshot = service.read_device_snapshot(
            probe_custom=False, receiver_factory=synthetic.session_factory(transport))
        custom_digests = [
            payload for command, payload in transport.commands
            if command == 0xa3 and len(payload) >= 2 and payload[0] == 1
            and payload[1] in (8, 9, 10)
        ]
        self.assertEqual(custom_digests, [])
        self.assertEqual(transport.writes, [])
        self.assertFalse(snapshot.capabilities.lighting.available)
        self.assertEqual(snapshot.capabilities.lighting.reason, 'disabled')
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        for kind in (8, 9, 10):
            self.assertEqual(rows[kind]['state'], 'disabled')

    def test_before_any_read_capability_rows_are_unknown_and_no_io(self):
        state = model.AppState()
        rows = model.capability_rows(state.snapshot)
        self.assertEqual([row['kind'] for row in rows], [4, 5, 8, 9, 10, 11])
        self.assertTrue(all(row['state'] == 'unknown' for row in rows))
        self.assertFalse(state.can_apply())
        self.assertEqual(state.preset_file, None)


class ApplyServiceTests(unittest.TestCase):
    def _snapshot(self, transport):
        return service.read_device_snapshot(
            probe_custom=True, receiver_factory=synthetic.session_factory(transport))

    def test_per_channel_static_routes_through_kind_8_and_updates_only_kind_8(self):
        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = self._snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.set_effect('per_led')
        state.fill_frame('#ff8040')
        state.set_brightness(50)
        target = state.build_target()
        self.assertIsInstance(target, lighting.DynamicLightingRecord)
        self.assertEqual(len(target.raw), 137)
        cfg = target.config
        self.assertEqual(cfg.dot_brightness, 0)
        self.assertEqual(cfg.charge.mode, codec.CHARGE_OFF)
        self.assertEqual(cfg.mask, (128,) * 10)
        self.assertEqual(cfg.background, ((255, 128, 64),) * 10)

        lght_before = transport.blocks[4]
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
            self.assertEqual(result, target)
            self.assertEqual(transport.blocks[8], target.raw)
            self.assertEqual(transport.blocks[4], lght_before)
            self.assertIn((8, target.raw), transport.writes)
            self.assertEqual(transport.saves, [b'\x01\x00'])
            names = sorted(path.name for path in Path(directory).glob('*.json'))
            self.assertEqual(len(names), 2)
            self.assertTrue(any(name.startswith('mapping-before-rgb-') for name in names))
            saved = list(Path(directory).glob('rgb-*.json'))
            self.assertEqual(len(saved), 1)
            self.assertIn('"format": "ltcf"', saved[0].read_text(encoding='utf-8'))

    def test_frame_animation_without_kind_10_fails_closed_without_any_write(self):
        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            include_kind10=False, lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = self._snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.set_effect('frames')
        state.fill_frame('#00ff00')
        state.add_frame_copy()
        state.set_frame_color(1, 0, '#ff0000')
        with self.assertRaises(lighting.LightingError) as caught:
            state.build_target()
        self.assertEqual(caught.exception.key, 'rgb_unsupported')
        self.assertIn('kind 10', caught.exception.detail)
        commands_before = len(transport.commands)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(lighting.LightingError):
                service.apply_target(
                    snapshot, state.build_target(), backup_dir=directory,
                    receiver_factory=synthetic.session_factory(transport))
        self.assertEqual(transport.writes, [])
        self.assertEqual(transport.saves, [])
        self.assertEqual(len(transport.commands), commands_before)

    def test_standard_gpa6_apply_accepts_speed_zero_and_eight_colors(self):
        transport = synthetic.FakeGpa6Transport()
        snapshot = self._snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.set_effect('gradient')
        state.set_period(0)
        state.set_brightness(42)
        colors = ['#%02x%02x%02x' % (i * 30, 20, 255 - i * 25) for i in range(8)]
        state._replace_draft(colors=tuple(colors))
        target = state.build_target()
        self.assertIsInstance(target, lighting.Gpa6Config)
        self.assertEqual(target.effect, 'gradient')
        self.assertEqual(target.period, 0)
        self.assertEqual(target.colors, colors)
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
            self.assertEqual(result, target)
            self.assertEqual(transport.blocks[4], target.raw)
            self.assertEqual(transport.writes, [(4, target.raw)])
            self.assertEqual(transport.saves, [b'\x01\x00'])


if __name__ == '__main__':
    unittest.main()
