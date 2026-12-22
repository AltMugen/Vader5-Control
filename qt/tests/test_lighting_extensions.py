"""Tests for extended LTCF/LTRX modes, LSTA support flag, presets and preview."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import synthetic
from vader5qt import compat, model, modes, service

lighting = compat.lighting
codec = compat.dynamic_lighting


def read_snapshot(transport):
    return service.read_device_snapshot(
        probe_custom=True, receiver_factory=synthetic.session_factory(transport))


class LstaExtensionGateTests(unittest.TestCase):
    def test_flag_bit2_controls_apply_and_service_write(self):
        plain = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=1)))
        snapshot = read_snapshot(plain)
        self.assertFalse(model.snapshot_supports_extensions(snapshot))
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_tilt_cyan_blue')
        self.assertFalse(state.can_apply_for('ltc'))
        self.assertEqual(model.snapshot_summary(snapshot, state)['lstaExtensions'], False)
        with self.assertRaises(lighting.LightingError) as caught:
            state.build_target_for('ltc')
        self.assertEqual(caught.exception.key, 'rgb_unsupported')
        self.assertIn('flags & 2', caught.exception.detail)
        state.select_mode('ours_triggers_scale')
        self.assertFalse(state.can_apply_for('ltrx'))
        self.assertFalse(state.can_apply_for('animation'))
        target = lighting.DynamicLightingRecord(
            'receiver', 0, codec.default_config().encode())
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(lighting.LightingError):
                service.apply_target(
                    snapshot, target, backup_dir=directory,
                    receiver_factory=synthetic.session_factory(plain))
        self.assertEqual(plain.writes, [])
        self.assertEqual(plain.saves, [])
        rows = {row['kind']: row for row in model.capability_rows(snapshot)}
        self.assertIn('расширения: нет', rows[11]['detail'])

        enabled = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        ok_snapshot = read_snapshot(enabled)
        self.assertTrue(model.snapshot_supports_extensions(ok_snapshot))
        ok_state = model.AppState()
        ok_state.apply_snapshot(ok_snapshot)
        ok_state.select_mode('ours_tilt_cyan_blue')
        self.assertTrue(ok_state.can_apply_for('ltc'))
        ok_target = ok_state.build_target_for('ltc')
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                ok_snapshot, ok_target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(enabled))
        self.assertEqual(len(result.raw), 137)
        self.assertIn((8, result.raw), enabled.writes)

    def test_new_ltrx_preset_builds_97_bytes_and_applies_with_flag2(self):
        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=2)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.select_mode('ours_triggers_battery')
        self.assertTrue(state.can_apply_for('ltrx'))
        target = state.build_target_for('ltrx')
        self.assertIsInstance(target, lighting.DynamicReactionsRecord)
        self.assertEqual(len(target.raw), 97)
        self.assertEqual(target.config.slots[0].kind, 7)
        self.assertEqual(target.config.slots[0].button_mask, 1 << 25)
        self.assertEqual(target.config.slots[0].duration_ms, 2000)
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, target, backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
        self.assertEqual(result.raw, target.raw)
        self.assertIn((9, target.raw), transport.writes)
        self.assertEqual(transport.saves, [b'\x01\x00'])

    def test_legacy_layers_and_analog_wire_duration(self):
        old = read_snapshot(synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=0))))
        state = model.AppState()
        state.apply_snapshot(old)
        state.select_mode('ours_buttons_flash')
        self.assertTrue(state.can_apply_for('ltrx'))
        state.select_mode('ours_triggers_scale')
        self.assertFalse(state.can_apply_for('ltrx'))
        decoded = codec.LightingReactionsConfig.decode(state.ltrx_draft.encode())
        self.assertEqual(decoded.slots[0].duration_ms, 1)
        state.select_mode('ours_gamepad')
        self.assertEqual([x.kind for x in state.ltrx_draft.slots[:4]], [5,5,7,4])

    def test_standard_lght_still_applies_without_extension_flag(self):
        transport = synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=0, flags=0)))
        snapshot = read_snapshot(transport)
        state = model.AppState()
        state.apply_snapshot(snapshot)
        state.set_effect('gradient')
        self.assertTrue(state.can_apply_for('standard'))
        with tempfile.TemporaryDirectory() as directory:
            result = service.apply_target(
                snapshot, state.build_target(), backup_dir=directory,
                receiver_factory=synthetic.session_factory(transport))
        self.assertEqual(result.effect, 'gradient')


class ReadyExtendedPresetTests(unittest.TestCase):
    def test_new_presets_are_in_normal_grid_without_beta(self):
        state = model.AppState()
        tiles = {tile['mode_id']: tile for tile in model.preset_tiles(state)}
        expected = {
            'ours_tilt_cyan_blue': 'ltc',
            'ours_charge_center': 'ltc',
            'ours_triggers_scale': 'ltrx',
            'ours_triggers_fill': 'ltrx',
        }
        for mode_id, kind in expected.items():
            self.assertIn(mode_id, tiles)
            self.assertEqual(tiles[mode_id]['category'], 'ours')
            self.assertEqual(tiles[mode_id]['kind'], kind)
            self.assertFalse(tiles[mode_id].get('beta'))
            self.assertEqual(len(tiles[mode_id]['swatch']), 10)
        for example in ('ours_buttons_flash', 'ours_triggers_battery', 'ours_gamepad'):
            self.assertNotIn(example, tiles)
        self.assertFalse(tiles['ours_tilt_neon'].get('beta'))

    def test_new_preset_configs(self):
        state = model.AppState()
        state.select_mode('ours_tilt_cyan_blue')
        cfg = state.ltc_draft
        self.assertEqual(cfg.background, ((0, 255, 255),) * 10)
        self.assertEqual(cfg.dot_color, (0, 0, 255))
        self.assertEqual(cfg.dot_brightness, 100)
        self.assertEqual(cfg.charge.mode, codec.CHARGE_OFF)

        state.select_mode('ours_charge_center')
        charge = state.ltc_draft.charge
        self.assertEqual(charge.mode, codec.CHARGE_BACKGROUND)
        self.assertEqual(charge.layout, codec.CHARGE_CENTER)
        self.assertEqual(charge.direction, 1)

        state.select_mode('ours_triggers_scale')
        slots = state.ltrx_draft.slots
        self.assertEqual(slots[0].kind, codec.REACTION_ANALOG_SCALE)
        self.assertEqual(slots[1].kind, codec.REACTION_ANALOG_SCALE)
        self.assertEqual(slots[0].button_mask, 1 << 12)
        self.assertEqual(slots[1].button_mask, 1 << 13)
        self.assertNotEqual(slots[0].color, slots[1].color)
        self.assertEqual(slots[0].duration_ms, 1)

        state.select_mode('ours_triggers_fill')
        self.assertEqual(state.ltrx_draft.slots[0].kind, codec.REACTION_ANALOG_FILL)
        self.assertEqual(state.ltrx_draft.slots[1].button_mask, 1 << 13)

        state.select_mode('ours_triggers_battery')
        slot = state.ltrx_draft.slots[0]
        self.assertEqual(slot.kind, codec.REACTION_BATTERY_OVERLAY)
        self.assertEqual(slot.button_mask, 1 << 25)
        self.assertEqual(slot.duration_ms, 2000)


class ExtendedEditorTests(unittest.TestCase):
    def test_ltc_mini_presets_and_charge_options(self):
        state = model.AppState()
        state.apply_ltc_mini_preset('cyan_blue')
        self.assertEqual(state.ltc_draft.background, ((0, 255, 255),) * 10)
        self.assertEqual(state.ltc_draft.dot_color, (0, 0, 255))
        state.apply_ltc_mini_preset('new_charge')
        self.assertEqual(state.ltc_draft.charge.mode, 4)
        self.assertEqual(state.ltc_draft.charge.layout, 2)
        self.assertEqual(state.ltc_draft.charge.direction, 1)
        state.apply_ltc_mini_preset('new_charge_reverse')
        self.assertEqual(state.ltc_draft.charge.direction, -1)
        with self.assertRaises(model.UserError):
            state.apply_ltc_mini_preset('unknown')
        state.set_ltc_charge('mode', 4)
        state.set_ltc_charge('layout', 2)
        self.assertEqual(state.ltc_draft.charge.mode, 4)
        self.assertEqual(state.ltc_draft.charge.layout, 2)
        self.assertIn('От центра', model.CHARGE_LAYOUT_LABELS[2])
        self.assertIn('фон', model.CHARGE_MODE_LABELS[4])

    def test_reaction_editor_new_kinds_mask_and_defaults(self):
        state = model.AppState()
        state.set_reaction_kind(0, codec.REACTION_ANALOG_SCALE)
        slot = state.ltrx_draft.slots[0]
        self.assertEqual(slot.kind, 5)
        self.assertEqual(slot.button_mask, 1 << 12)
        self.assertEqual(slot.duration_ms, 1)
        with self.assertRaises(model.UserError):
            state.toggle_reaction_button(0, 4)
        state.toggle_reaction_button(0, 13)
        self.assertEqual(state.ltrx_draft.slots[0].button_mask, (1 << 12) | (1 << 13))
        state.set_reaction_duration(0, 777)  # ignored, still encoded
        self.assertEqual(state.ltrx_draft.slots[0].duration_ms, 777)
        self.assertTrue(model.ltrx_map(state)['slots'][0]['analog'])
        self.assertTrue(model.ltrx_map(state)['slots'][0]['durationIgnored'])

        state.clear_reaction_slot(1)
        state.set_reaction_kind(1, codec.REACTION_BATTERY_OVERLAY)
        slot = state.ltrx_draft.slots[1]
        self.assertEqual(slot.kind, 7)
        self.assertEqual(slot.button_mask, 1 << 25)
        self.assertEqual(slot.duration_ms, 2000)
        self.assertTrue(model.ltrx_map(state)['slots'][1]['batteryOverlay'])
        state.set_reaction_kind(2, codec.REACTION_ANALOG_FILL)
        self.assertEqual(state.ltrx_draft.slots[2].kind, 6)
        with self.assertRaises(model.UserError):
            state.set_reaction_kind(0, 99)


class ExtendedPreviewTests(unittest.TestCase):
    def test_dot_alpha_blend_replaces_background_at_100_and_tail_symmetric(self):
        base = codec.default_config()
        cfg = replace(
            base, background=((0, 255, 255),) * 10, direction=1,
            center_counts=0, range_counts=4096, width_q8=256, tail_q8=768,
            dot_color=(0, 0, 255), dot_brightness=100, mask=(255,) * 10,
            charge=replace(base.charge, mode=codec.CHARGE_OFF)).validate()
        preview = modes.preview_ltc(cfg, 4 / 9)
        self.assertEqual(preview[4], '#0000ff')  # exact replacement at 100%
        half = replace(cfg, dot_brightness=50)
        self.assertEqual(modes.preview_ltc(half, 4 / 9)[4], '#007fff')
        # Symmetric tail on both sides of the dot.
        narrow = replace(cfg, background=((0, 0, 0),) * 10, width_q8=1,
                         tail_q8=512, center_counts=0, range_counts=4096).validate()
        for direction in (1, -1):
            symmetric = replace(narrow, direction=direction,
                                center_counts=0, range_counts=4096).validate()
            tail = modes.preview_ltc(symmetric, 0.5)
            self.assertEqual(tail[3], tail[6], (direction, tail))
            self.assertNotEqual(tail[3], '#000000')

    def test_charge_layout2_center_pairs_half_last_step_and_direction(self):
        base = codec.default_config()
        charge = replace(
            base.charge, mode=codec.CHARGE_ALWAYS, layout=codec.CHARGE_CENTER,
            brightness=100, empty_mv=0, full_mv=10000, direction=1,
            band_count=1, band_mv=(0, 0, 0, 0),
            band_colors=((255, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)),
            has_background=False)
        cfg = replace(base, background=((0, 0, 0),) * 10, dot_brightness=0,
                      charge=charge).validate()
        pixels = modes.preview_ltc(cfg, 0.0, battery=0.5, charging=True)
        self.assertEqual(pixels[4], '#ff0000')
        self.assertEqual(pixels[5], '#ff0000')
        self.assertEqual(pixels[3], '#ff0000')
        self.assertEqual(pixels[6], '#ff0000')
        self.assertEqual(pixels[2], pixels[7])
        self.assertNotIn(pixels[2], ('#000000', '#ff0000'))
        self.assertEqual(pixels[1], '#000000')
        self.assertEqual(pixels[8], '#000000')
        reverse = replace(cfg, charge=replace(
            cfg.charge, direction=-1,
            band_mv=(0, 0, 0, 0), band_count=1)).validate()
        back = modes.preview_ltc(reverse, 0.0, battery=0.5, charging=True)
        self.assertEqual(back[0], '#ff0000')
        self.assertEqual(back[9], '#ff0000')
        self.assertEqual(back[4], '#000000')

    def test_mode4_constant_charge_background_under_dot(self):
        base = codec.default_config()
        charge = replace(
            base.charge, mode=codec.CHARGE_BACKGROUND, layout=codec.CHARGE_ALL,
            brightness=100, band_count=1, band_mv=(0, 0, 0, 0),
            band_colors=((255, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)))
        cfg = replace(
            base, background=((0, 255, 255),) * 10, direction=1,
            width_q8=256, tail_q8=0, dot_color=(0, 0, 255),
            dot_brightness=100, mask=(255,) * 10, charge=charge).validate()
        pixels = modes.preview_ltc(cfg, 4 / 9)
        self.assertEqual(pixels[4], '#0000ff')
        self.assertEqual(pixels[0], '#ff0000')

    def test_analog_trigger_preview_scale_fill_and_battery_overlay(self):
        base = codec.default_config()
        black = ('#000000',) * 10
        scale = codec.LightingReactionsConfig(slots=(
            codec.ReactionSlot(codec.REACTION_ANALOG_SCALE, 1 << 12,
                               (255, 0, 0), 100, 0),
        ) + (codec.ReactionSlot(),) * 7)
        full = modes.preview_ltrx(scale, 0.0, base=black, lt=1.0, rt=0.0)
        self.assertEqual(full, ['#ff0000'] * 5 + list(black[:5]))
        partial = modes.preview_ltrx(scale, base=['#0000ff'] * 10, lt=0.5)
        self.assertEqual(partial[:5], ['#ff0000', '#ff0000', '#81007d', '#0000ff', '#0000ff'])
        zero = modes.preview_ltrx(scale, 0.0, base=black, lt=0.0, rt=0.0)
        self.assertEqual(zero, list(black))

        fill = codec.LightingReactionsConfig(slots=(
            codec.ReactionSlot(codec.REACTION_ANALOG_FILL, 1 << 13,
                               (0, 255, 0), 100, 0),
        ) + (codec.ReactionSlot(),) * 7)
        half = modes.preview_ltrx(fill, 0.0, base=black, lt=0.0, rt=0.5)
        self.assertEqual(half[5:], ['#007f00'] * 5)

        ltc = replace(
            base, charge=replace(
                base.charge, mode=codec.CHARGE_OFF, layout=codec.CHARGE_ALL,
                brightness=100, band_count=1, band_mv=(0, 0, 0, 0),
                band_colors=((255, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0))))
        overlay = codec.LightingReactionsConfig(slots=(
            codec.ReactionSlot(codec.REACTION_BATTERY_OVERLAY, 1 << 25,
                               (0, 0, 0), 100, 2000),
        ) + (codec.ReactionSlot(),) * 7)
        shown = modes.preview_ltrx(overlay, 0.0, base=black, ltc_config=ltc, reaction_slot=0, reaction_active=True)
        self.assertEqual(shown, ['#ff0000'] * 10)
        hidden = modes.preview_ltrx(overlay, 0.9, base=black, ltc_config=ltc)
        self.assertEqual(hidden, list(black))


    def test_blue_cyan_idle_never_displays_unpressed_battery_overlay(self):
        # Synthetic palette, not a customer's profile. An enabled battery
        # reaction does not run until the user explicitly demonstrates it.
        base = codec.default_config()
        charge = replace(base.charge, mode=codec.CHARGE_OFF,
                         layout=codec.CHARGE_ALL, band_count=1,
                         band_mv=(0, 0, 0, 0), brightness=100,
                         band_colors=((255, 190, 0),) + ((0, 0, 0),) * 3)
        state = model.AppState()
        state.ltc_draft = replace(base, background=((0, 0, 180),) * 10,
                                  dot_color=(0, 240, 240), dot_brightness=100,
                                  mask=(128,) * 10, charge=charge).validate()
        state.ltrx_draft = codec.LightingReactionsConfig(slots=(
            codec.ReactionSlot(codec.REACTION_BATTERY_OVERLAY, 1 << 25,
                               (0, 0, 0), 100, 1000),
        ) + (codec.ReactionSlot(),) * 7).validate()
        state.preview_kind = 'ltrx'
        idle = model.preview_for(state, False, 0.35, battery=0.5, slot=0)
        self.assertEqual(idle, modes.preview_ltc(state.ltc_draft, 0.5, 0.5))
        self.assertEqual(idle, model.preview_for(state, False, 0.8, battery=0.5))
        self.assertTrue(all(modes.hex_rgb(pixel)[0] == 0 for pixel in idle))
        self.assertEqual(model.preview_for(state, True, 0.1, battery=0.5, slot=0),
                         ['#805f00'] * 10)
        self.assertEqual(model.preview_for(state, False, 0.1, battery=0.5, slot=0), idle)

    def test_charge_requires_actual_charging_or_explicit_event(self):
        base = codec.default_config()
        charge = replace(base.charge, mode=codec.CHARGE_ALWAYS, layout=codec.CHARGE_ALL,
                         brightness=100, band_count=1, band_mv=(0, 0, 0, 0),
                         band_colors=((255, 190, 0),) + ((0, 0, 0),) * 3)
        cfg = replace(base, background=((0, 0, 180),) * 10, dot_brightness=0,
                      mask=(255,) * 10, charge=charge).validate()
        self.assertEqual(modes.preview_ltc(cfg, battery=0.5), ['#0000b4'] * 10)
        self.assertEqual(modes.preview_ltc(cfg, battery=0.5, charging=True), ['#ffbe00'] * 10)
        event = replace(cfg, charge=replace(charge, mode=codec.CHARGE_EVENT))
        self.assertEqual(modes.preview_ltc(event, cycle=0.1, battery=0.5), ['#0000b4'] * 10)
        self.assertEqual(modes.preview_ltc(event, battery=0.5, charge_event=True), ['#ffbe00'] * 10)
        background = replace(cfg, charge=replace(charge, mode=codec.CHARGE_BACKGROUND))
        self.assertEqual(modes.preview_ltc(background, battery_valid=False), ['#0000b4'] * 10)
        self.assertEqual(modes.preview_ltc(background, battery=0.5), ['#ffbe00'] * 10)

    def test_owner_drives_clean_refresh_and_pending_drafts_survive(self):
        state = model.AppState()
        def snap(owner):
            return read_snapshot(synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
                include_kind10=True, lsta=synthetic.lsta_bytes(owner=owner, flags=2))))
        for owner, expected in ((1, 'ltc'), (2, 'animation'), (0, 'standard'), (1, 'ltc')):
            self.assertTrue(state.apply_snapshot(snap(owner)))
            self.assertEqual((state.selected_kind, state.preview_kind), (expected, expected))
        self.assertEqual(model.draft_map(state)['effectLabel'], 'Расширенная подсветка')
        state.set_ltc_dot_color('#1267fe')
        self.assertFalse(state.apply_snapshot(snap(0)))
        self.assertEqual(state.ltc_draft.dot_color, (18, 103, 254))

    def test_battery_overlay_uses_snapshot_and_shared_palette(self):
        state = model.AppState()
        snap = read_snapshot(synthetic.FakeGpa6Transport(blocks=synthetic.make_blocks(
            lsta=synthetic.lsta_bytes(owner=1, flags=2))))
        state.apply_snapshot(replace(snap, info={'dialect': 'gpa6', 'battery_level': 10}))
        state.set_reaction_kind(0, codec.REACTION_BATTERY_OVERLAY)
        state.set_charge_palette()
        self.assertEqual(model.preview_for(state, playing=True, cycle=0.1, slot=0), ['#00ff00'] * 10)
        state.set_charge_palette('#aa00cc')
        self.assertEqual(model.preview_for(state, playing=True, cycle=0.1, slot=0, battery=0.3),
                         ['#aa00cc'] * 3 + ['#000000'] * 7)
        self.assertEqual(len(state.ltc_draft.charge.band_colors), 4)


class QmlExtensionMarkerTests(unittest.TestCase):
    def test_ui_has_extension_controls(self):
        root = Path(__file__).resolve().parents[1] / 'qml'
        text = '\n'.join(path.read_text(encoding='utf-8')
                         for path in root.glob('*.qml'))
        for needle in ('Бета', 'applyLtcMiniPreset', 'cyan_blue',
                       'new_charge', 'extensionsSupported', 'LSTA flags & 2',
                       'slotButtons()', 'Новый заряд', 'durationIgnored',
                       'Сохранить LTCF', 'Яркость',
                       'setLtcBrightnessAll', 'ltcMaskExpanded',
                       'setAnimationBrightnessAll', 'animationMaskExpanded'):
            self.assertIn(needle, text, needle)


if __name__ == '__main__':
    unittest.main()
