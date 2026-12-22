"""Pure preview tests for per-channel static and frame animation."""
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vader5qt import model

HEX = re.compile(r'^#[0-9a-f]{2}[0-9a-f]{2}[0-9a-f]{2}$')


class PreviewTests(unittest.TestCase):
    def test_per_channel_static_preview_uses_all_ten_channels_and_brightness(self):
        colors = ['#%02x%02x%02x' % (i * 25, 255 - i * 20, 64) for i in range(10)]
        draft = model.LightingDraft(effect='per_led', brightness=50,
                                    frames=(tuple(colors),))
        preview = model.preview_channels(draft, 0, False, 0.0)
        self.assertEqual(len(preview), 10)
        self.assertEqual(preview[0], '#008020')
        self.assertEqual(preview[3], '#266220')
        self.assertTrue(all(HEX.fullmatch(color) for color in preview))
        draft_off = model.LightingDraft(effect='per_led', brightness=0,
                                        frames=(tuple(colors),))
        self.assertEqual(set(model.preview_channels(draft_off, 0, False, 0.0)),
                         {'#000000'})

    def test_frames_preview_static_and_animated(self):
        frame_a = tuple(['#ff0000'] * 10)
        frame_b = tuple(['#0000ff'] * 10)
        draft = model.LightingDraft(effect='frames', brightness=100,
                                    frames=(frame_a, frame_b), transition='smooth')
        static = model.preview_channels(draft, 1, False, 0.7)
        self.assertEqual(static, ['#0000ff'] * 10)
        start = model.preview_channels(draft, 0, True, 0.0)
        quarter = model.preview_channels(draft, 0, True, 0.25)
        self.assertEqual(start, ['#ff0000'] * 10)
        self.assertEqual(quarter, ['#800080'] * 10)
        self.assertTrue(all(HEX.fullmatch(color) for color in quarter))

        breathing = model.LightingDraft(effect='frames', brightness=100,
                                        frames=(frame_a, frame_b), transition='breathing')
        mid = model.preview_channels(breathing, 0, True, 0.25)
        self.assertEqual(mid, ['#ff0000'] * 10)
        dim = model.preview_channels(breathing, 0, True, 0.0)
        self.assertEqual(dim, ['#000000'] * 10)

    def test_off_is_black_and_animated_frames_honor_brightness(self):
        off = model.LightingDraft(effect='off', brightness=100)
        self.assertEqual(model.preview_channels(off), ['#000000'] * 10)
        draft = model.LightingDraft(effect='frames', brightness=50,
                                    frames=(('#ff0000',) * 10, ('#0000ff',) * 10))
        self.assertEqual(model.preview_channels(draft, 0, True, 0.25), ['#400040'] * 10)

    def test_paused_lant_preview_uses_selected_exact_frame(self):
        state = model.AppState()
        from vader5qt import compat
        state.animation_draft = compat.dynamic_lighting.AnimationConfig(
            frames=(((255, 0, 0),) * 10, ((0, 0, 255),) * 10),
            mask=(255,) * 10).validate()
        state.animation_frame_index = 1
        state.preview_kind = 'animation'
        self.assertEqual(model.preview_for(state, False, 0.35), ['#0000ff'] * 10)

    def test_all_effects_return_ten_valid_colors(self):
        frames = model._default_frames()
        for effect in model.EFFECT_KEYS:
            draft = model.LightingDraft(effect=effect, brightness=73,
                                        period=25, frames=frames,
                                        colors=('#ff0000', '#00ff00', '#0000ff'))
            for cycle in (0.0, 0.37, 0.9):
                preview = model.preview_channels(draft, 0, True, cycle)
                self.assertEqual(len(preview), 10, effect)
                self.assertTrue(all(HEX.fullmatch(color) for color in preview),
                                (effect, preview))
        gradient = model.LightingDraft(effect='gradient', brightness=100,
                                       colors=tuple('#%02x0000' % (i * 30) for i in range(8)))
        preview = model.preview_channels(gradient, 0, False, 0.0)
        self.assertEqual(len(set(preview)), 10)


if __name__ == '__main__':
    unittest.main()
