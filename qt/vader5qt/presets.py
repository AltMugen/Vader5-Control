"""Standalone loader/writer for the old GTK local lighting preset JSON.

Old GTK stored a mapping ``name -> {effect, frames, colors, transition,
brightness, period}`` at ``~/.config/vader5-control/lighting-presets.json``.
This module never opens that path implicitly; callers pass an explicit path.
The new validator intentionally accepts formats that the old GTK loader
rejected or clipped: up to 10 frames x 10 LEDs, up to 8 colours and speed 0.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import tempfile


HEX_COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
EFFECTS = ('default', 'flow', 'breathing', 'gradient', 'solid', 'off',
           'per_led', 'frames')
TRANSITIONS = ('smooth', 'breathing')
MAX_FRAMES = 10
CHANNELS = 10
MAX_COLORS = 8
MAX_SPEED = 255


class PresetError(ValueError):
    """Human-readable local preset format error."""


def normalize_color(value, what='цвет'):
    if not isinstance(value, str) or not HEX_COLOR.fullmatch(value):
        raise PresetError(f'{what}: ожидается цвет вида #rrggbb')
    return value.lower()


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate_frames(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_FRAMES:
        raise PresetError(f'кадры: нужно от 1 до {MAX_FRAMES} кадров')
    frames = []
    for frame_index, frame in enumerate(value):
        if not isinstance(frame, list) or len(frame) != CHANNELS:
            raise PresetError(
                f'кадр {frame_index + 1}: нужно ровно {CHANNELS} цветов (LED)')
        frames.append(tuple(normalize_color(color, f'кадр {frame_index + 1}')
                            for color in frame))
    return tuple(frames)


def validate_colors(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_COLORS:
        raise PresetError(f'цвета: нужно от 1 до {MAX_COLORS} цветов')
    return tuple(normalize_color(color, 'цвет') for color in value)


@dataclass(frozen=True)
class LightingPreset:
    name: str
    effect: str
    brightness: int
    period: int
    colors: tuple
    frames: tuple
    transition: str

    @classmethod
    def from_raw(cls, name, value):
        if not isinstance(name, str) or not name.strip():
            raise PresetError('пустое имя пресета')
        if not isinstance(value, dict):
            raise PresetError('ожидается объект пресета')
        effect = value.get('effect')
        if effect not in EFFECTS:
            raise PresetError('неизвестный эффект')
        brightness = value.get('brightness')
        if not _is_int(brightness) or not 0 <= brightness <= 100:
            raise PresetError('яркость должна быть целым числом 0–100')
        # Old GTK files use "period"; accept "speed" as a friendly alias.
        raw_period = value.get('period', value.get('speed'))
        if not _is_int(raw_period) or not 0 <= raw_period <= MAX_SPEED:
            raise PresetError('скорость/период должна быть целым числом 0–255')
        colors = validate_colors(value.get('colors'))
        frames = validate_frames(value.get('frames'))
        transition = value.get('transition')
        if transition not in TRANSITIONS:
            raise PresetError('переход должен быть smooth или breathing')
        return cls(name=name.strip(), effect=effect, brightness=brightness,
                   period=raw_period, colors=colors, frames=frames,
                   transition=transition)

    def to_dict(self):
        """Serialize in the legacy GTK-compatible mapping value shape."""
        return {
            'effect': self.effect,
            'frames': [[color for color in frame] for frame in self.frames],
            'colors': list(self.colors),
            'transition': self.transition,
            'brightness': self.brightness,
            'period': self.period,
        }


@dataclass(frozen=True)
class PresetFile:
    path: Path
    presets: dict
    warnings: tuple

    @property
    def names(self):
        return tuple(self.presets)


def load_preset_file(path):
    path = Path(path).expanduser()
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as error:
        raise PresetError(f'Не удалось открыть файл пресетов: {error}') from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise PresetError(f'Файл пресетов не является корректным JSON: {error}') from error
    if not isinstance(data, dict):
        raise PresetError('Ожидается JSON-объект «имя пресета → настройки» старого GTK')
    presets = {}
    warnings = []
    for raw_name, raw_value in data.items():
        try:
            preset = LightingPreset.from_raw(raw_name, raw_value)
        except PresetError as error:
            shown = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else 'без имени'
            warnings.append(f'«{shown}» пропущен: {error}')
            continue
        presets[preset.name] = preset
    return PresetFile(path=path, presets=presets, warnings=tuple(warnings))


def write_preset_file(path, presets):
    path = Path(path).expanduser()
    checked = {}
    for raw_name, preset in presets.items():
        if isinstance(preset, LightingPreset):
            value = preset.to_dict()
            checked[preset.name] = value
        else:
            value = LightingPreset.from_raw(raw_name, preset).to_dict()
            checked[raw_name.strip()] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(checked, ensure_ascii=False, indent=2)
    descriptor, temp_name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp',
                                              dir=str(path.parent))
    temp = Path(temp_name)
    try:
        with open(descriptor, 'w', encoding='utf-8') as stream:
            stream.write(payload)
            stream.write('\n')
        temp.replace(path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return path


def upsert_preset_file(path, name, preset):
    path = Path(path).expanduser()
    if path.exists():
        catalog = load_preset_file(path)
        presets = dict(catalog.presets)
    else:
        presets = {}
    checked = LightingPreset.from_raw(name, preset.to_dict() if isinstance(preset, LightingPreset) else preset)
    presets[checked.name] = checked
    write_preset_file(path, presets)
    return PresetFile(path=path, presets=presets, warnings=())
