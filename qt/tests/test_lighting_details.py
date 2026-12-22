"""Navigation must not mutate independent lighting settings."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5qt import model, compat

class LightingDetailTests(unittest.TestCase):
    def test_standard_selection_keeps_other_layers_intact(self):
        for effect in ('solid', 'frames', 'per_led'):
            state = model.AppState()
            state.set_ltc_background(0, '#123456')
            state.set_effect(effect)
            before = (state.draft, state.ltc_draft, state.animation_draft,
                      state.draft_dirty, state.ltc_dirty, state.animation_dirty,
                      state.selected_kind, state.selected_mode_id)
            self.assertEqual(state.detail_step_for_selection(), 6 if effect in ("frames", "per_led") else 1)
            self.assertEqual(before, (state.draft, state.ltc_draft, state.animation_draft,
                                     state.draft_dirty, state.ltc_dirty, state.animation_dirty,
                                     state.selected_kind, state.selected_mode_id))

    def test_relevant_layer_focused(self):
        state = model.AppState()
        state.select_mode('ours_tilt_neon')
        self.assertEqual(state.detail_step_for_selection(), 2)
        for tile in model.preset_tiles(state):
            if tile.get('group') == 'Заряд':
                state.select_mode(tile['mode_id'])
                if state._quick_target().get('color') == 'charge' and state.selected_kind == 'ltc':
                    self.assertEqual(state.detail_step_for_selection(), 3)
        state.selected_kind = 'ltrx'
        self.assertEqual(state.detail_step_for_selection(), 4)
        state.selected_kind = 'animation'
        self.assertEqual(state.detail_step_for_selection(), 5)

    def test_all_user_sections_remain_accessible(self):
        self.assertEqual({key for key, _ in model.LTCF_STEPS}, {1, 2, 3, 4, 5, 6})
