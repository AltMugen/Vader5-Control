"""Draft / snapshot / local file separation and capability-view tests."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import synthetic
from vader5qt import compat, model, service

lighting = compat.lighting


def read_snapshot(transport):
    return service.read_device_snapshot(
        probe_custom=True, receiver_factory=synthetic.session_factory(transport))


def old_gtk_preset(frames=10, colors=8, period=0):
    return {
        'effect': 'frames',
        'frames': [['#%02x%02x%02x' % (f * 17, led * 21 % 256, 0x55)
                    for led in range(10)] for f in range(frames)],
        'colors': ['#%02x0000' % (i * 30) for i in range(colors)],
        'transition': 'smooth',
        'brightness': 100,
        'period': period,
    }


class DraftSnapshotLocalTests(unittest.TestCase):
    def test_first_read_creates_draft_but_reread_never_overwrites_it(self):
        state = model.AppState()
        transport_one = synthetic.FakeGpa6Transport()
        snap_one = read_snapshot(transport_one)
        self.assertTrue(state.apply_snapshot(snap_one))
        self.assertEqual(state.draft.effect, 'solid')
        self.assertEqual(state.draft.brightness, 60)
        self.assertFalse(state.draft_dirty)
        self.assertEqual(state.draft_source, 'Снимок устройства')

        state.set_effect('breathing')
        state.set_brightness(33)
        state.set_period(0)
        state.set_color(0, '#abcdef')
        self.assertTrue(state.draft_dirty)
        preserved = state.draft
        frame_before = state.frame_index

        transport_two = synthetic.FakeGpa6Transport(blocks={
            **synthetic.make_blocks(),
            4: synthetic.lght_block(3, 91, 77, ((1, 2, 3), (4, 5, 6))),
        })
        snap_two = read_snapshot(transport_two)
        self.assertFalse(state.apply_snapshot(snap_two))
        self.assertEqual(state.draft, preserved)
        self.assertTrue(state.draft_dirty)
        self.assertEqual(state.frame_index, frame_before)
        self.assertEqual(state.snapshot.config.brightness, 91)
        self.assertEqual(state.snapshot.config.effect, 'gradient')

        # Explicit button replaces the draft from the updated snapshot.
        state.take_snapshot_into_draft()
        self.assertEqual(state.draft.effect, 'gradient')
        self.assertEqual(state.draft.brightness, 91)
        self.assertFalse(state.draft_dirty)
        self.assertEqual(state.draft_source, 'Снимок устройства')

    def test_local_preset_loading_updates_draft_only_and_survives_reread(self):
        state = model.AppState()
        transport = synthetic.FakeGpa6Transport()
        snap_one = read_snapshot(transport)
        state.apply_snapshot(snap_one)
        snapshot_before = state.snapshot
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'legacy-presets.json'
            path.write_text(json.dumps({
                'Мой пресет': old_gtk_preset(10, 8, 0),
            }, ensure_ascii=False), encoding='utf-8')
            catalog = state.load_preset_file(path)
            self.assertEqual(catalog.names, ('Мой пресет',))
            self.assertIs(state.snapshot, snapshot_before)
            self.assertEqual(state.draft.effect, 'solid')

            state.load_preset('Мой пресет')
            self.assertEqual(state.snapshot, snapshot_before)
            self.assertEqual(state.draft.effect, 'frames')
            self.assertEqual(state.draft.period, 0)
            self.assertEqual(len(state.draft.colors), 8)
            self.assertEqual(len(state.draft.frames), 10)
            self.assertTrue(state.draft_dirty)
            self.assertIn('legacy-presets.json', state.draft_source)
            preset_draft = state.draft

            snap_two = read_snapshot(synthetic.FakeGpa6Transport(blocks={
                **synthetic.make_blocks(),
                4: synthetic.lght_block(2, 12, 20, ((9, 8, 7),)),
            }))
            self.assertFalse(state.apply_snapshot(snap_two))
            self.assertEqual(state.draft, preset_draft)
            self.assertIsNot(state.snapshot, snapshot_before)
            self.assertEqual(state.snapshot.config.brightness, 12)

    def test_save_current_draft_as_legacy_json_and_reload(self):
        state = model.AppState()
        state.set_effect('per_led')
        state.fill_frame('#123456')
        state.set_brightness(80)
        state.set_period(0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'saved.json'
            state.save_current_preset(path, 'Новый')
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertIn('Новый', data)
            self.assertEqual(data['Новый']['period'], 0)
            self.assertEqual(data['Новый']['frames'][0][0], '#123456')
            loaded = model.AppState()
            loaded.load_preset_file(path)
            loaded.load_preset('Новый')
            self.assertEqual(loaded.draft.effect, 'per_led')
            self.assertEqual(loaded.draft.frames[0], state.draft.frames[0])
            self.assertEqual(loaded.draft.brightness, 80)

    def test_draft_editing_limits_and_errors(self):
        state = model.AppState()
        state.set_effect('frames')
        for _ in range(9):
            state.add_frame_copy()
        self.assertEqual(len(state.draft.frames), 10)
        with self.assertRaises(model.UserError):
            state.add_frame_copy()
        state.set_transition('breathing')
        # Existing 10 frames remain as a loaded draft; adding more is limited.
        with self.assertRaises(model.UserError):
            state.add_frame_copy()
        state.set_frame_index(2)
        state.fill_frame('#ff0000')
        state.move_frame(-1)
        self.assertEqual(state.frame_index, 1)
        state.delete_frame()
        self.assertEqual(len(state.draft.frames), 9)
        with self.assertRaises(model.UserError):
            state.set_frame_color(0, 0, 'oops')
        state.set_effect('gradient')
        while len(state.draft.colors) < 8:
            state.add_color()
        with self.assertRaises(model.UserError):
            state.add_color()
        with self.assertRaises(model.UserError):
            state.set_color(0, '#fff')
        rotated = state.draft.colors[1:]
        state.rotate_colors(1)
        self.assertEqual(state.draft.colors[0], rotated[0])
        while len(state.draft.colors) > 2:
            state.remove_color()
        with self.assertRaises(model.UserError):
            state.remove_color()

    def test_capabilities_independent_of_lght_solid_owner_question(self):
        transport = synthetic.FakeGpa6Transport()
        snapshot = read_snapshot(transport)
        self.assertEqual(snapshot.config.effect, 'solid')
        summary = model.snapshot_summary(snapshot)
        self.assertIn('solid', summary['ownershipNote'])
        self.assertIn('не определяет владельца', summary['ownershipNote'])
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        # Kind 8/9 availability comes from A3 digest/codec, not from LGHT mode.
        self.assertEqual(rows[8]['state'], 'available')
        self.assertEqual(rows[9]['state'], 'available')
        self.assertEqual(rows[10]['state'], 'absent')
        # A solid LGHT snapshot is drafted as solid (no fake custom owner).
        draft = model.draft_from_snapshot(snapshot)
        self.assertEqual(draft.effect, 'solid')


if __name__ == '__main__':
    unittest.main()
