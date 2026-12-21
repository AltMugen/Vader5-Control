"""Standalone tests of old-GTK JSON preset compatibility."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5qt import presets


def ten_frame_preset(frame_count=10, color_count=8, period=0):
    frames = []
    for frame in range(frame_count):
        frames.append(['#%02x%02x%02x' % (frame * 20, led * 20 % 256, 0x40)
                       for led in range(10)])
    colors = ['#%02x%02x%02x' % (i * 30, 255 - i * 20, i * 10)
              for i in range(color_count)]
    return {
        'effect': 'frames',
        'frames': frames,
        'colors': colors,
        'transition': 'smooth',
        'brightness': 100,
        'period': period,
    }


class PresetLoadingTests(unittest.TestCase):
    def test_loads_ten_frames_ten_leds_eight_colors_and_speed_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'presets.json'
            path.write_text(json.dumps({
                'Широкая палитра': ten_frame_preset(10, 8, 0),
                'Старый пресет': {
                    'effect': 'gradient', 'frames': [['#FFAA00'] * 10],
                    'colors': ['#112233', '#445566'], 'transition': 'breathing',
                    'brightness': 55, 'period': 15,
                },
            }, ensure_ascii=False), encoding='utf-8')
            catalog = presets.load_preset_file(path)
            self.assertEqual(catalog.warnings, ())
            self.assertEqual(set(catalog.names), {'Широкая палитра', 'Старый пресет'})
            wide = catalog.presets['Широкая палитра']
            self.assertEqual(len(wide.frames), 10)
            self.assertTrue(all(len(frame) == 10 for frame in wide.frames))
            self.assertEqual(len(wide.colors), 8)
            self.assertEqual(wide.period, 0)
            old = catalog.presets['Старый пресет']
            self.assertEqual(old.frames[0][0], '#ffaa00')
            self.assertEqual(old.period, 15)

    def test_invalid_entries_skipped_with_warnings(self):
        good = ten_frame_preset()
        bad_color = ten_frame_preset()
        bad_color['colors'][0] = 'red'
        too_many_frames = ten_frame_preset()
        too_many_frames['frames'].append(['#000000'] * 10)
        too_many_colors = ten_frame_preset()
        too_many_colors['colors'].append('#ffffff')
        bad_period = ten_frame_preset()
        bad_period['period'] = 256
        bool_brightness = ten_frame_preset()
        bool_brightness['brightness'] = True
        bad_effect = ten_frame_preset()
        bad_effect['effect'] = 'disco'
        raw = {
            'ok': good,
            'bad_color': bad_color,
            'too_many_frames': too_many_frames,
            'too_many_colors': too_many_colors,
            'bad_period': bad_period,
            'bool_brightness': bool_brightness,
            'bad_effect': bad_effect,
            'not_object': ['x'],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'presets.json'
            path.write_text(json.dumps(raw), encoding='utf-8')
            catalog = presets.load_preset_file(path)
            self.assertEqual(catalog.names, ('ok',))
            self.assertEqual(len(catalog.warnings), 7)

    def test_speed_alias_and_ten_breathing_frames_load_as_draft(self):
        value = ten_frame_preset(10, 8, 0)
        del value['period']
        value['speed'] = 0
        value['transition'] = 'breathing'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'presets.json'
            path.write_text(json.dumps({'p': value}), encoding='utf-8')
            catalog = presets.load_preset_file(path)
            preset = catalog.presets['p']
            self.assertEqual(preset.period, 0)
            self.assertEqual(len(preset.frames), 10)

    def test_roundtrip_preserves_gtk_keys_and_is_atomic(self):
        preset = presets.LightingPreset.from_raw('roundtrip', ten_frame_preset())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'out.json'
            presets.write_preset_file(path, {'roundtrip': preset})
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(data['roundtrip']['period'], 0)
            self.assertEqual(len(data['roundtrip']['colors']), 8)
            self.assertEqual(len(data['roundtrip']['frames']), 10)
            loaded = presets.load_preset_file(path)
            self.assertEqual(loaded.presets['roundtrip'], preset)
            self.assertEqual([p.name for p in path.parent.iterdir()], ['out.json'])

    def test_bad_json_and_root_raise_russian_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.json'
            path.write_text('{not json', encoding='utf-8')
            with self.assertRaises(presets.PresetError) as caught:
                presets.load_preset_file(path)
            self.assertIn('JSON', str(caught.exception))
            path.write_text('[]', encoding='utf-8')
            with self.assertRaises(presets.PresetError):
                presets.load_preset_file(path)
            with self.assertRaises(presets.PresetError):
                presets.load_preset_file(Path(directory) / 'missing.json')


if __name__ == '__main__':
    unittest.main()
