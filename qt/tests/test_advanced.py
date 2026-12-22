"""Synthetic tests for Presets-grid modes, Advanced LTCF/LTRX/LANT and drafts."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import synthetic
from vader5qt import advanced_store, compat, model, modes, service

lighting = compat.lighting
codec = compat.dynamic_lighting
HEX = re.compile(r'^#[0-9a-f]{6}$')


def read_snapshot(transport, probe=True):
    return service.read_device_snapshot(
        probe_custom=probe, receiver_factory=synthetic.session_factory(transport))


class PresetGridTests(unittest.TestCase):
    def test_grid_has_stock_local_and_ready_tiles_with_swatches(self):
        state = model.AppState()
        tiles = model.preset_tiles(state)
        self.assertEqual(sum(1 for t in tiles if t['category'] == 'stock'), 6)
        self.assertEqual(sum(1 for t in tiles if t['category'] == 'ours'), 13)
        self.assertEqual(sum(1 for t in tiles if t['category'] == 'local'), 0)
        groups = {t.get('group') for t in tiles if t['category'] == 'ours'}
        self.assertEqual(groups, {'Наклон', 'Заряд', 'Кнопки', 'Триггеры', 'Статика', 'Кадры'})
        for tile in tiles:
            self.assertEqual(len(tile['swatch']), 10)
            self.assertTrue(all(HEX.fullmatch(c) for c in tile['swatch']))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'local.json'
            path.write_text(json.dumps({'Мой пресет': {
                'effect': 'frames', 'frames': [['#ff0000'] * 10],
                'colors': ['#ff0000'], 'transition': 'smooth',
                'brightness': 80, 'period': 0}}, ensure_ascii=False),
                encoding='utf-8')
            state.load_preset_file(path)
            tiles = model.preset_tiles(state)
            local = [t for t in tiles if t['category'] == 'local']
            self.assertEqual(len(local), 1)
            self.assertEqual(local[0]['mode_id'], 'local:Мой пресет')
            state.select_mode('local:Мой пресет')
            self.assertEqual(state.draft.effect, 'frames')
            self.assertEqual(state.draft.period, 0)
            self.assertEqual(state.preview_kind, 'standard')

    def test_ready_modes_select_and_quick_controls_modify_real_codecs(self):
        state = model.AppState()
        state.select_mode('ours_tilt_neon')
        self.assertEqual(state.selected_kind, 'ltc')
        self.assertEqual(state.ltc_source, 'Режим «Неоновый наклон»')
        state.set_quick_color('#112233')
        self.assertEqual(state.ltc_draft.dot_color, (0x11, 0x22, 0x33))
        state.set_quick_brightness(40)
        self.assertEqual(state.ltc_draft.mask, (102,) * 10)
        self.assertEqual(state.ltc_draft.dot_brightness, 100)
        self.assertEqual(state.quick_map()['brightnessTarget'], 'all')
        self.assertEqual(state.quick_map()['brightness'], 40)
        state.set_quick_speed(20)
        self.assertEqual(state.ltc_draft.refresh_ms, 80)
        preview = model.preview_for(state, False, 0.35)
        self.assertEqual(len(preview), 10)
        self.assertTrue(all(HEX.fullmatch(c) for c in preview))

        state.select_mode('ours_charge_strip')
        self.assertEqual(state.selected_kind, 'ltc')
        state.set_quick_color('#22cc88')
        self.assertEqual(state.ltc_draft.charge.band_colors[2], (0x22, 0xcc, 0x88))
        state.set_quick_brightness(55)
        self.assertEqual(state.ltc_draft.mask, (140,) * 10)
        self.assertEqual(state.ltc_draft.charge.brightness, 100)
        state.set_quick_speed(10)
        self.assertEqual(state.ltc_draft.refresh_ms, 90)

        state.select_mode('ours_buttons_waves')
        self.assertEqual(state.selected_kind, 'ltrx')
        self.assertEqual(state.ltrx_draft.slots[0].button_mask, (1 << 4) | (1 << 5))
        state.set_quick_color('#abcdef')
        self.assertEqual(state.ltrx_draft.slots[0].color, (0xab, 0xcd, 0xef))
        reactions = state.ltrx_draft
        state.set_quick_brightness(60)
        self.assertEqual(state.ltc_draft.mask, (153,) * 10)
        self.assertEqual(state.ltrx_draft, reactions)
        self.assertEqual(state.quick_map()['brightness'], 60)
        self.assertEqual(state.preview_kind, 'ltrx')
        state.set_quick_speed(30)
        self.assertEqual(state.ltrx_draft.slots[0].duration_ms, 100 + 30 * 19)
        preview = model.preview_for(state, True, 0.25)
        self.assertEqual(len(preview), 10)
        self.assertTrue(all(HEX.fullmatch(c) for c in preview))

        state.select_mode('ours_static_neon')
        self.assertEqual(state.draft.effect, 'per_led')
        self.assertEqual(len(state.draft.frames[0]), 10)
        state.set_quick_color('#ff0000')
        self.assertEqual(state.draft.frames[0][0], '#ff0000')
        state.set_quick_brightness(50)
        self.assertEqual(state.draft.brightness, 50)
        state.set_quick_speed(0)
        self.assertEqual(state.draft.period, 0)

    def test_ltc_all_channel_brightness_and_collapsible_mask_controls(self):
        state = model.AppState()
        state.select_mode('ours_tilt_neon')
        full_cfg = state.ltc_draft
        self.assertEqual(model.ltc_map(state)['maskPercent'], 100)
        state.set_ltc_brightness_all(50)
        self.assertEqual(state.ltc_draft.mask, (128,) * 10)
        self.assertEqual(state.ltc_draft.dot_brightness, full_cfg.dot_brightness)
        self.assertEqual(model.ltc_map(state)['maskPercent'], 50)
        self.assertEqual(state.quick_map()['brightness'], 50)
        # The mask scales the whole composed frame, not just the dot.
        full = modes.preview_ltc(full_cfg, 0.35)
        half = modes.preview_ltc(state.ltc_draft, 0.35)
        for before, after in zip(full, half):
            scaled = modes.scale_color(modes.hex_rgb(before), 128 / 255.0)
            self.assertEqual(after, modes.rgb_hex(scaled))
        self.assertNotEqual(full, half)

        state.set_ltc_mask(0, 10)
        self.assertEqual(state.ltc_draft.mask, (10,) + (128,) * 9)
        self.assertEqual(model.ltc_map(state)['maskPercent'], 46)
        state.set_ltc_mask_all(255)
        self.assertEqual(state.ltc_draft.mask, (255,) * 10)
        state.set_quick_brightness(0)
        self.assertEqual(state.ltc_draft.mask, (0,) * 10)
        self.assertEqual(state.quick_map()['brightness'], 0)

    def test_animation_all_channel_brightness_and_mask_controls(self):
        state = model.AppState()
        state.selected_kind = 'animation'
        self.assertEqual(state.quick_map()['brightnessTarget'], 'all')
        self.assertEqual(model.animation_map(state)['maskPercent'], 100)
        state.set_quick_brightness(25)
        self.assertEqual(state.animation_draft.mask, (64,) * 10)
        self.assertEqual(state.quick_map()['brightness'], 25)
        self.assertEqual(model.animation_map(state)['maskPercent'], 25)
        state.set_animation_mask(0, 10)
        self.assertEqual(state.animation_draft.mask, (10,) + (64,) * 9)
        self.assertEqual(model.animation_map(state)['maskPercent'], 23)
        state.set_animation_brightness_all(50)
        self.assertEqual(state.animation_draft.mask, (128,) * 10)
        self.assertEqual(model.animation_map(state)['maskPercent'], 50)

    def test_prepare_advanced_for_selection_syncs_static_and_frames(self):
        state = model.AppState()
        state.select_mode('ours_static_neon')
        state.set_quick_brightness(40)
        self.assertEqual(state.prepare_advanced_for_selection(), 1)
        self.assertEqual(state.ltc_draft.mask, (102,) * 10)
        self.assertEqual(state.ltc_draft.dot_brightness, 0)
        self.assertEqual(state.ltc_draft.charge.mode, codec.CHARGE_OFF)
        self.assertEqual(state.ltc_draft.background[0], (255, 59, 107))
        self.assertEqual(len(state.ltc_draft.background), 10)

        state.select_mode('ours_frames_wave')
        state.draft = model.replace(state.draft, period=30, brightness=40)
        self.assertEqual(state.prepare_advanced_for_selection(), 5)
        self.assertEqual(len(state.animation_draft.frames), 10)
        self.assertEqual(state.animation_draft.interval, 7)
        self.assertEqual(state.animation_draft.mask, (102,) * 10)
        self.assertEqual(state.animation_draft.frames[0][0],
                         modes.hex_rgb(modes._wave_frames()[0][0]))
        self.assertEqual(model.preview_channels(state.draft, 0, False, 0.0),
                         modes.preview_animation(state.animation_draft, 0.0))

        state.select_mode('ours_frames_pulse')
        self.assertEqual(state.prepare_advanced_for_selection(), 5)
        self.assertEqual(len(state.animation_draft.frames), 10)
        self.assertEqual(state.animation_draft.interval, 8)
        self.assertEqual(state.animation_draft.mask, (230,) * 10)
        self.assertEqual(state.animation_draft.frames[1], ((0, 0, 0),) * 10)

    def test_frames_preset_quick_brightness_uses_uniform_lant_mask(self):
        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            include_kind10=True, lsta=synthetic.lsta_bytes(owner=2, flags=2)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_frames_wave')
        state.set_quick_brightness(40)
        self.assertEqual(state.quick_map()['brightness'], 40)
        self.assertEqual(state.quick_map()['brightnessTarget'], 'all')
        target = state.build_target_for('standard')
        self.assertIsInstance(target, lighting.CustomAnimationRecord)
        cfg = target.config
        self.assertEqual(cfg.mask, (102,) * 10)
        self.assertEqual(cfg.frames[0][0],
                         modes.hex_rgb(modes._wave_frames()[0][0]))
        self.assertEqual(cfg.frames[2][0],
                         modes.hex_rgb(modes._wave_frames()[2][0]))
        self.assertEqual(state.prepare_advanced_for_selection(), 5)
        self.assertEqual(state.animation_draft.mask, (102,) * 10)
        self.assertEqual(state.animation_draft.frames[0][0], cfg.frames[0][0])

    def test_frames_snapshot_restores_master_brightness_from_mask(self):
        frames = tuple(tuple(modes.hex_rgb(color) for color in frame)
                       for frame in modes._wave_frames())
        config = codec.AnimationConfig(frames=frames, interval=7,
                                       mask=(102,) * 10).validate()
        blocks = synthetic.make_blocks(
            include_kind10=True, lsta=synthetic.lsta_bytes(owner=2, flags=2))
        blocks[4] = synthetic.lght_block(0, 60, 50, ())
        blocks[10] = config.encode()
        snapshot = read_snapshot(synthetic.FakeGpa6Transport(blocks=blocks))
        draft = model.draft_from_snapshot(snapshot)
        self.assertEqual(draft.effect, 'frames')
        self.assertEqual(draft.brightness, 40)
        self.assertEqual(draft.frames[0][0], modes._wave_frames()[0][0])
        preview = model.preview_channels(draft, 0, False, 0.0)
        self.assertEqual(preview, modes.preview_animation(config, 0.0))


class AdvancedCodecWorkflowTests(unittest.TestCase):
    def test_ltc_full_parameters_validate_encode_apply_and_backup(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_tilt_neon')
        state.set_ltc_background(0, '#102030')
        state.set_ltc_dot_color('#aabbcc')
        state.set_ltc_dot_brightness(47)
        state.set_ltc_mask(0, 128)
        state.set_ltc_scalar('axis', 2)
        state.set_ltc_scalar('direction', 1)
        state.set_ltc_scalar('center_counts', -1234)
        state.set_ltc_scalar('range_counts', 5000)
        state.set_ltc_scalar('smoothing_ms', 0)
        state.set_ltc_scalar('width_q8', 300)
        state.set_ltc_scalar('tail_q8', 0)
        state.set_ltc_scalar('refresh_ms', 33)
        state.set_ltc_charge('mode', codec.CHARGE_COMBO)
        state.set_ltc_charge('layout', codec.CHARGE_ALL)
        state.set_ltc_charge('event_duration_ms', 1500)
        state.set_ltc_charge('brightness', 55)
        state.set_ltc_charge('empty_mv', 3000)
        state.set_ltc_charge('full_mv', 4200)
        state.set_ltc_charge('direction', -1)
        state.set_ltc_charge('band_count', 4)
        for index, value in enumerate((2500, 3200, 3600, 4000)):
            state.set_ltc_band_mv(index, value)
        for index, value in enumerate(('#010203', '#040506', '#070809', '#0a0b0c')):
            state.set_ltc_band_color(index, value)
        state.set_ltc_charge_has_background(True)
        state.set_ltc_charge_background(0, '#112233')
        target = state.build_target_for('ltc')
        self.assertIsInstance(target, lighting.DynamicLightingRecord)
        self.assertEqual(len(target.raw), 137)
        cfg = target.config
        self.assertEqual(cfg.background[0], (0x10, 0x20, 0x30))
        self.assertEqual(cfg.dot_color, (0xaa, 0xbb, 0xcc))
        self.assertEqual(cfg.dot_brightness, 47)
        self.assertEqual(cfg.mask[0], 128)
        self.assertEqual((cfg.axis, cfg.direction, cfg.center_counts, cfg.range_counts),
                         (2, 1, -1234, 5000))
        self.assertEqual(cfg.smoothing_ms, 0)
        self.assertEqual(cfg.width_q8, 300)
        self.assertEqual(cfg.tail_q8, 0)
        self.assertEqual(cfg.refresh_ms, 33)
        self.assertEqual(cfg.charge.mode, codec.CHARGE_COMBO)
        self.assertEqual(cfg.charge.layout, codec.CHARGE_ALL)
        self.assertEqual(cfg.charge.band_count, 4)
        self.assertEqual(cfg.charge.band_colors[3], (0x0a, 0x0b, 0x0c))
        self.assertTrue(cfg.charge.has_background)
        self.assertEqual(cfg.charge.background[0], (0x11, 0x22, 0x33))
        self.assertEqual(cfg.encode(), target.raw)

        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
            self.assertEqual(result, target)
            self.assertEqual(transport.blocks[8], target.raw)
            self.assertIn((8, target.raw), transport.writes)
            self.assertEqual(transport.saves, [b'\x01\x00'])
            names = sorted(path.name for path in Path(directory).glob('*.json'))
            self.assertEqual(len(names), 2)
            self.assertIn('применён', model.apply_message('ltc', result))
            self.assertIn('LTCF', model.apply_message('ltc', result))

    def test_ltc_invalid_parameter_rejected_without_mutating_draft(self):
        state = model.AppState()
        state.select_mode('ours_tilt_neon')
        before = state.ltc_draft
        with self.assertRaises(model.UserError):
            state.set_ltc_scalar('range_counts', 0)
        self.assertEqual(state.ltc_draft, before)
        with self.assertRaises(model.UserError):
            state.set_ltc_scalar('axis', 3)
        with self.assertRaises(model.UserError):
            state.set_ltc_charge('brightness', 200)
        state.set_ltc_charge('band_count', 4)
        self.assertEqual(state.ltc_draft.charge.band_count, 4)
        self.assertGreater(state.ltc_draft.charge.band_mv[3],
                           state.ltc_draft.charge.band_mv[2])
        with self.assertRaises(model.UserError):
            state.set_ltc_charge('empty_mv', 4000)  # must stay below full_mv
        original_mask = state.ltc_draft.mask
        state.ltc_static_only()
        self.assertEqual(state.ltc_draft.dot_brightness, 0)
        self.assertEqual(state.ltc_draft.charge.mode, codec.CHARGE_OFF)
        self.assertEqual(state.ltc_draft.mask, original_mask)

    def test_ltrx_full_parameters_encode_apply_and_semantics(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_buttons_flash')
        state.reaction_example(1)
        state.set_reaction_kind(1, codec.REACTION_WAVE_CENTER)
        state.toggle_reaction_button(1, 0)   # add Up
        state.toggle_reaction_button(1, 4)   # remove A, keep Up
        state.set_reaction_color(1, '#0a141e')
        state.set_reaction_brightness(1, 77)
        state.set_reaction_duration(1, 1234)
        target = state.build_target_for('ltrx')
        self.assertIsInstance(target, lighting.DynamicReactionsRecord)
        self.assertEqual(len(target.raw), 97)
        self.assertEqual(target.config.slots[0].kind, codec.REACTION_SWITCH)
        self.assertEqual(target.config.slots[0].button_mask, 1 << 4)
        self.assertEqual(target.config.slots[1].kind, codec.REACTION_WAVE_CENTER)
        self.assertEqual(target.config.slots[1].button_mask, 1 << 0)
        self.assertEqual(target.config.slots[1].color, (10, 20, 30))
        self.assertEqual(target.config.slots[1].brightness, 77)
        self.assertEqual(target.config.slots[1].duration_ms, 1234)
        self.assertEqual(target.config.encode(), target.raw)
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
            self.assertEqual(transport.blocks[9], target.raw)
            self.assertIn((9, target.raw), transport.writes)
            self.assertEqual(transport.saves, [b'\x01\x00'])
            message = model.apply_message('ltrx', result)
            self.assertIn('kind9', message)
            self.assertIn('активирует LTCF', message)
            names = sorted(path.name for path in Path(directory).glob('*.json'))
            self.assertEqual(len(names), 2)
        with self.assertRaises(model.UserError):
            state.toggle_reaction_button(0, 4)  # cannot leave active slot with zero mask
        state.clear_reaction_slot(0)
        self.assertEqual(state.ltrx_draft.slots[0].kind, codec.REACTION_OFF)

    def test_animation_kind10_advanced_apply_and_separate_mode_message(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(include_kind10=True,
                                         lsta=synthetic.lsta_bytes(owner=2, flags=2)))
        snapshot = read_snapshot(transport)
        self.assertEqual(snapshot.lsta.owner_key, 'lant')
        self.assertTrue(snapshot.capabilities.animation.available)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.take_snapshot_into_animation()
        state.set_animation_color(0, 0, '#ff0000')
        state.set_animation_interval(5)
        state.set_animation_mask(0, 128)
        state.add_animation_frame()
        state.fill_animation_frame('#00ff00')
        state.select_animation_cell(1, 4)
        self.assertEqual(state.animation_frame_index, 1)
        self.assertEqual(state.animation_led_index, 4)
        target = state.build_target_for('animation')
        self.assertIsInstance(target, lighting.CustomAnimationRecord)
        self.assertEqual(len(target.raw), 329)
        cfg = target.config
        self.assertEqual(len(cfg.frames), 2)
        self.assertEqual(cfg.frames[0][0], (255, 0, 0))
        self.assertEqual(cfg.frames[1][0], (0, 255, 0))
        self.assertEqual(cfg.interval, 5)
        self.assertEqual(cfg.mask[0], 128)
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
            self.assertEqual(transport.blocks[10], target.raw)
            self.assertIn((10, target.raw), transport.writes)
            self.assertEqual(transport.saves, [b'\x01\x00'])
            message = model.apply_message('animation', result)
            self.assertIn('LANT', message)
            self.assertIn('отдельный режим', message)
            names = sorted(path.name for path in Path(directory).glob('*.json'))
            self.assertEqual(len(names), 2)

    def test_animation_without_kind10_is_fail_closed(self):
        transport = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(
                include_kind10=False,
                lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_frames_wave')
        state.prepare_advanced_for_selection()
        self.assertFalse(state.can_apply_for('animation'))
        with self.assertRaises(lighting.LightingError) as caught:
            state.build_target_for('animation')
        self.assertEqual(caught.exception.key, 'rgb_unsupported')
        self.assertIn('kind 10', caught.exception.detail)
        self.assertEqual(transport.writes, [])


class AdvancedDraftPersistenceTests(unittest.TestCase):
    def test_local_save_load_roundtrip_uses_real_codecs_and_keeps_snapshot(self):
        state = model.AppState()
        state.select_mode('ours_tilt_neon')
        state.set_ltc_dot_color('#123456')
        state.select_mode('ours_buttons_flash')
        state.set_reaction_color(0, '#654321')
        state.select_mode('ours_frames_wave')
        state.prepare_advanced_for_selection()
        state.set_animation_interval(9)
        state.select_mode('stock_gradient')
        state.set_quick_color('#abcdef')
        state.set_brightness(61)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'advanced.json'
            saved = state.save_advanced_file(path)
            self.assertEqual(Path(saved), path)
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(data['format'], advanced_store.FORMAT)
            self.assertEqual(data['version'], 1)
            self.assertEqual(len(bytes.fromhex(data['ltc'])), 137)
            self.assertEqual(len(bytes.fromhex(data['ltrx'])), 97)
            self.assertEqual(len(bytes.fromhex(data['animation'])), 329)

            loaded = model.AppState()
            snapshot_before = loaded.snapshot
            loaded.load_advanced_file(path)
            self.assertIs(loaded.snapshot, snapshot_before)
            self.assertEqual(loaded.ltc_draft, state.ltc_draft)
            self.assertEqual(loaded.ltrx_draft, state.ltrx_draft)
            self.assertEqual(loaded.animation_draft, state.animation_draft)
            self.assertEqual(loaded.draft, state.draft)
            self.assertTrue(loaded.ltc_dirty and loaded.ltrx_dirty
                            and loaded.animation_dirty and loaded.draft_dirty)
            self.assertTrue(loaded.ltc_source.startswith('Локальный файл'))
            bad = Path(directory) / 'bad.json'
            bad.write_text('{"format":"other"}', encoding='utf-8')
            with self.assertRaises(model.UserError):
                loaded.load_advanced_file(bad)

    def test_reading_preserves_all_drafts_and_first_profile1_snapshot(self):
        transport_one = synthetic.FakeGpa6Transport(
            blocks=synthetic.make_blocks(lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot_one = read_snapshot(transport_one)
        state = model.AppState()
        state.apply_snapshot(snapshot_one)
        self.assertTrue(model.snapshot_summary(state.snapshot, state)['originalPreset1Saved'])

        state.select_mode('ours_tilt_neon')
        state.set_ltc_dot_color('#111111')
        state.select_mode('ours_buttons_flash')
        state.set_reaction_color(0, '#222222')
        state.select_mode('ours_frames_wave')
        state.prepare_advanced_for_selection()
        state.set_animation_interval(6)
        state.select_mode('stock_solid')
        state.set_quick_color('#333333')
        before = {
            'draft': state.draft, 'ltc': state.ltc_draft,
            'ltrx': state.ltrx_draft, 'anim': state.animation_draft,
        }

        transport_two = synthetic.FakeGpa6Transport(blocks={
            **synthetic.make_blocks(include_kind10=True,
                                    lsta=synthetic.lsta_bytes(owner=2, dirty=0, flags=2)),
            4: synthetic.lght_block(2, 88, 42, ((9, 8, 7), (6, 5, 4))),
        })
        snapshot_two = read_snapshot(transport_two)
        self.assertFalse(state.apply_snapshot(snapshot_two))
        self.assertEqual(state.draft, before['draft'])
        self.assertEqual(state.ltc_draft, before['ltc'])
        self.assertEqual(state.ltrx_draft, before['ltrx'])
        self.assertEqual(state.animation_draft, before['anim'])
        self.assertEqual(state.snapshot.config.effect, 'breathing')
        # Original preset/profile-1 snapshot is the FIRST read, not overwritten.
        original = state.original_preset1_snapshot()
        self.assertEqual(original.config.raw, snapshot_one.config.raw)
        self.assertNotEqual(original.config.raw, snapshot_two.config.raw)
        state.restore_original_preset1()
        self.assertEqual(state.draft.effect, 'solid')
        self.assertEqual(state.draft.brightness, 60)
        self.assertIn('профиль 1', state.draft_source)
        self.assertEqual(state.snapshot.config.effect, 'breathing')

        # Explicit buttons can pull each current snapshot record into its draft.
        state.take_snapshot_into_ltc()
        state.take_snapshot_into_ltrx()
        state.take_snapshot_into_animation()
        self.assertFalse(state.ltc_dirty)
        self.assertFalse(state.ltrx_dirty)
        self.assertFalse(state.animation_dirty)
        self.assertEqual(state.animation_draft, snapshot_two.capabilities.animation.record.config)

    def test_ltrx_and_ltc_editing_marks_preview_and_dirty(self):
        state = model.AppState()
        state.set_ltc_dot_color('#010203')
        self.assertEqual(state.preview_kind, 'ltc')
        self.assertTrue(state.ltc_dirty)
        state.set_reaction_kind(0, codec.REACTION_SMOOTH)
        self.assertEqual(state.preview_kind, 'ltrx')
        self.assertTrue(state.ltrx_dirty)
        self.assertEqual(state.ltrx_draft.slots[0].button_mask, 1 << 4)
        self.assertEqual(state.ltrx_draft.slots[0].duration_ms, 500)


if __name__ == '__main__':
    unittest.main()
