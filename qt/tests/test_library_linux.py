"""Local preset round trips and simulated SDL input. No hardware writes."""
from pathlib import Path
import sys
import tempfile
import unittest
import json
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5qt import advanced_store, compat, model

backend = compat.backend


class LibraryTests(unittest.TestCase):
    def test_round_trip_all_modes(self):
        for mode, kind in [('stock_solid', 'standard'), ('ours_tilt_neon', 'ltc'),
                           ('ours_buttons_waves', 'ltrx'), ('ours_frames_wave', 'animation')]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                state = model.AppState()
                state.select_mode(mode)
                if kind == 'animation':
                    state.prepare_advanced_for_selection()
                if kind in ('ltc', 'ltrx'):
                    state.set_ltc_dot_color('#0055ff')
                    state.set_reaction_kind(0, 7)
                name = 'Мой / пресет 1'
                state.save_named(Path(directory), name, kind)
                loaded = model.AppState()
                loaded.saved_presets, invalid = advanced_store.read_library(Path(directory))
                self.assertFalse(invalid)
                tiles = [t for t in model.preset_tiles(loaded) if t['category'] == 'local']
                self.assertEqual(len(tiles), 1)
                self.assertEqual(tiles[0]['title'], name)
                loaded.select_mode(tiles[0]['mode_id'])
                self.assertEqual(loaded.preview_kind, kind)
                self.assertEqual(loaded.selected_kind, kind)
                self.assertEqual(model.preview_for(state), model.preview_for(loaded))
                if kind in ('ltc', 'ltrx'):
                    self.assertEqual(loaded.ltc_draft.encode(), state.ltc_draft.encode())
                    self.assertEqual(loaded.ltrx_draft.encode(), state.ltrx_draft.encode())

    def test_duplicate_invalid_and_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            state = model.AppState()
            with self.assertRaises(ValueError):
                state.save_named(directory, ' ', 'standard')
            state.save_named(directory, 'Test', 'standard')
            with self.assertRaises(FileExistsError):
                state.save_named(directory, 'test', 'standard')
            state.save_named(directory, 'TEST', 'standard', True)
            (directory / 'bad.json').write_text('{')
            library, invalid = advanced_store.read_library(directory)
            self.assertEqual(invalid, ['bad.json'])
            self.assertEqual([x.name for x in library.values()], ['TEST'])


class PadctlTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux sysfs')
    def test_virtual_target_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / 'class/input'
            for event, path in [('event1','virtual/input'), ('event2','pci')]:
                device = root / 'devices' / path / 'input1'
                (device / 'id').mkdir(parents=True)
                (device / 'id/vendor').write_text('045e')
                (device / 'id/product').write_text('0b00')
                (inputs / event).mkdir(parents=True)
                (inputs / event / 'device').symlink_to(device)
            self.assertTrue(backend.padctl_output('/dev/input/event1', inputs))
            self.assertFalse(backend.padctl_output('/dev/input/event2', inputs))
            self.assertFalse(backend.padctl_output('/dev/hidraw1', inputs))

    def test_logical_buttons(self):
        class SDL:
            def SDL_GetGamepadButton(self, pad, index):
                return index in (0, 11, 16, 18)
        self.assertEqual(backend.padctl_buttons(SDL(), 1), {'a', 'up', 'm1', 'm3'})


class WholePresetTests(unittest.TestCase):
    def make(self):
        import synthetic
        from vader5qt import service
        blocks = synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2))
        blocks[9] = model.modes.ready_ltrx_config('ours_buttons_waves').encode()
        transport = synthetic.FakeGpa6Transport(blocks=blocks)
        factory = synthetic.session_factory(transport)
        snap = service.read_device_snapshot(probe_custom=True, receiver_factory=factory)
        state = model.AppState()
        state.apply_snapshot(snap)
        return state, transport, factory

    def test_isolated_layers_single_save(self):
        from vader5qt import service
        for mode in ('ours_tilt_neon', 'ours_static_warm', 'ours_triggers_scale'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory, mock.patch.object(compat.lighting.time,'time_ns',return_value=12345):
                state, transport, factory = self.make()
                state.select_mode('ours_charge_strip')
                state.select_mode(mode)
                state.set_quick_brightness(40)
                self.assertTrue(state.can_apply_selected())
                targets = state.paired_targets()
                service.apply_preset(state.snapshot, targets, directory, factory)
                self.assertEqual(len(transport.saves), 1)
                saved=list(Path(directory).rglob("rgb-*.json"));self.assertEqual(len(saved),2)
                self.assertEqual({json.loads(x.read_text())["format"] for x in saved},{"ltcf","ltrx"})
                self.assertEqual(transport.blocks[8], targets[0].raw)
                self.assertEqual(targets[0].config.mask, (102,) * 10)
                self.assertEqual(transport.blocks[9], targets[1].raw)
                if mode == 'ours_triggers_scale':
                    self.assertEqual(targets[0].config.dot_brightness, 0)
                    self.assertEqual(targets[0].config.charge.mode, 0)
                else:
                    self.assertFalse(any(slot.kind for slot in targets[1].config.slots))

    def test_stale_second_record_before_first_write(self):
        from vader5qt import service
        state, transport, factory = self.make()
        state.select_mode('ours_tilt_neon')
        transport.blocks[9] = model.codec.default_reactions().encode()
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(compat.lighting.time,'time_ns',return_value=12345):
            with self.assertRaises(compat.lighting.LightingError):
                service.apply_preset(state.snapshot, state.paired_targets(), directory, factory)
        self.assertEqual(transport.writes, [])
        self.assertEqual(transport.saves, [])

    def test_second_write_failure_never_commits_partial_settings(self):
        from vader5qt import service
        state, transport, factory = self.make()
        state.select_mode('ours_tilt_neon')
        def failing_factory(device):
            receiver = factory(device)
            real_write = receiver.write_ram_gpa6
            def fail_second(kind, *args, **kwargs):
                if kind == 9:
                    raise OSError('injected transport failure')
                return real_write(kind, *args, **kwargs)
            receiver.write_ram_gpa6 = fail_second
            return receiver
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(OSError):
                service.apply_preset(state.snapshot, state.paired_targets(), directory, failing_factory)
        self.assertEqual([kind for kind, raw in transport.writes], [8])
        self.assertEqual(transport.saves, [])


if __name__ == '__main__':
    unittest.main()
