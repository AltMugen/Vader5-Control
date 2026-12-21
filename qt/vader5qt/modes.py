"""Ready-made lighting modes and pure preview renderers (no device I/O).

All wire codecs remain in the real ``gui/dynamic_lighting.py`` module.  This
file only composes LTCF/LTRX/Animation dataclasses and renders approximate
UI previews for the Qt Quick interface.
"""
import colorsys
from dataclasses import replace
import math

from . import compat

codec = compat.dynamic_lighting


def hex_rgb(value):
    if isinstance(value, (tuple, list)):
        return tuple(max(0, min(255, int(component))) for component in value[:3])
    text = str(value).lstrip('#')
    if len(text) != 6:
        raise ValueError('color')
    try:
        return tuple(bytes.fromhex(text))
    except ValueError as error:
        raise ValueError('color') from error


def rgb_hex(color):
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(component))) for component in color[:3])


def scale_color(color, factor):
    r, g, b = hex_rgb(color)
    factor = max(0.0, min(1.0, float(factor)))
    return (round(r * factor), round(g * factor), round(b * factor))


def add_color(base, extra):
    return tuple(max(0, min(255, a + b)) for a, b in zip(base, extra))


# ---------------------------------------------------------------------------
# Built-in / ready mode catalog metadata
# ---------------------------------------------------------------------------

STOCK_MODES = (
    {'mode_id': 'stock_default', 'effect': 'default', 'title': 'По умолчанию',
     'subtitle': 'Штатный заводской эффект LGHT v2', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
    {'mode_id': 'stock_flow', 'effect': 'flow', 'title': 'Радуга',
     'subtitle': 'Плавный поток цветов по 10 каналам', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
    {'mode_id': 'stock_breathing', 'effect': 'breathing', 'title': 'Дыхание',
     'subtitle': 'Плавное затухание выбранной палитры', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
    {'mode_id': 'stock_gradient', 'effect': 'gradient', 'title': 'Градиент',
     'subtitle': 'Переход между 2–8 цветами палитры', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
    {'mode_id': 'stock_solid', 'effect': 'solid', 'title': 'Статика',
     'subtitle': 'Один цвет на все каналы', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
    {'mode_id': 'stock_off', 'effect': 'off', 'title': 'Выключить',
     'subtitle': 'Погасить подсветку корпуса', 'category': 'stock',
     'kind': 'standard', 'group': 'Штатные', 'badge': 'Штатный'},
)

READY_MODES = (
    {'mode_id': 'ours_tilt_neon', 'title': 'Неоновый наклон',
     'subtitle': 'LTCF v2 · точка следует за наклоном', 'category': 'ours',
     'kind': 'ltc', 'group': 'Наклон', 'badge': 'Наш режим',
     'quick': {'color': 'dot', 'brightness': 'dot', 'speed': 'refresh'}},
    {'mode_id': 'ours_tilt_sunset', 'title': 'Закатный наклон',
     'subtitle': 'LTCF v2 · тёплый шарик по оси Y', 'category': 'ours',
     'kind': 'ltc', 'group': 'Наклон', 'badge': 'Наш режим',
     'quick': {'color': 'dot', 'brightness': 'dot', 'speed': 'refresh'}},
    {'mode_id': 'ours_charge_strip', 'title': 'Заряд · полоса',
     'subtitle': 'LTCF v2 · индикатор заряда по каналам', 'category': 'ours',
     'kind': 'ltc', 'group': 'Заряд', 'badge': 'Наш режим',
     'quick': {'color': 'charge', 'brightness': 'charge', 'speed': 'refresh'}},
    {'mode_id': 'ours_charge_event', 'title': 'Заряд · событие',
     'subtitle': 'LTCF v2 · вспышка подключения и заряд', 'category': 'ours',
     'kind': 'ltc', 'group': 'Заряд', 'badge': 'Наш режим',
     'quick': {'color': 'charge', 'brightness': 'charge', 'speed': 'refresh'}},
    {'mode_id': 'ours_tilt_cyan_blue', 'title': 'Ледяной наклон',
     'subtitle': 'Синяя точка на голубом фоне',
     'category': 'ours', 'kind': 'ltc', 'group': 'Наклон', 'badge': 'Наш режим',
     'quick': {'color': 'dot', 'brightness': 'dot', 'speed': 'refresh'}},
    {'mode_id': 'ours_charge_center', 'title': 'Заряд от центра',
     'subtitle': 'Шкала заряда от центра к краям',
     'category': 'ours', 'kind': 'ltc', 'group': 'Заряд', 'badge': 'Наш режим',
     'quick': {'color': 'charge', 'brightness': 'charge', 'speed': 'refresh'}},
    {'mode_id': 'ours_buttons_flash', 'title': 'Кнопки · A — вспышка',
     'subtitle': 'LTRX v1 · красная реакция на A', 'category': 'ours',
     'kind': 'ltrx', 'group': 'Кнопки', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_buttons_waves', 'title': 'Кнопки · волны',
     'subtitle': 'LTRX v1 · волна от края и плавный отклик', 'category': 'ours',
     'kind': 'ltrx', 'group': 'Кнопки', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_gamepad', 'title': 'Триггеры, волна и заряд',
     'subtitle': 'LT и RT · волна A/B/X/Y · заряд по Mode на 2 с',
     'category': 'ours', 'kind': 'ltrx', 'group': 'Триггеры', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_triggers_scale', 'title': 'Триггеры · шкала LT/RT',
     'subtitle': 'LTRX v1 · kind 5 шкала от края к центру по 5 LED',
     'category': 'ours', 'kind': 'ltrx', 'group': 'Триггеры', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_triggers_fill', 'title': 'Триггеры · заливка LT/RT',
     'subtitle': 'LTRX v1 · kind 6 аналоговая заливка своей половины',
     'category': 'ours', 'kind': 'ltrx', 'group': 'Триггеры', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_triggers_battery', 'title': 'Триггеры · батарея (Mode)',
     'subtitle': 'LTRX v1 · kind 7 батарея поверх, Mode 2 с, цвета LTCF',
     'category': 'ours', 'kind': 'ltrx', 'group': 'Триггеры', 'badge': 'Наш режим',
     'quick': {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}},
    {'mode_id': 'ours_static_neon', 'title': 'Неоновая лента',
     'subtitle': 'Статика по каналам · 10 независимых LED', 'category': 'ours',
     'kind': 'standard', 'group': 'Статика', 'badge': 'Наш режим',
     'quick': {'color': 'frame', 'brightness': 'standard', 'speed': 'standard'}},
    {'mode_id': 'ours_static_warm', 'title': 'Тёплый спектр',
     'subtitle': 'Статика по каналам · янтарь и медь', 'category': 'ours',
     'kind': 'standard', 'group': 'Статика', 'badge': 'Наш режим',
     'quick': {'color': 'frame', 'brightness': 'standard', 'speed': 'standard'}},
    {'mode_id': 'ours_frames_wave', 'title': '10 кадров · волна',
     'subtitle': 'LANT 329 байт · 10 кадров × 10 LED', 'category': 'ours',
     'kind': 'standard', 'group': 'Кадры', 'badge': 'Наш режим',
     'quick': {'color': 'frame', 'brightness': 'standard', 'speed': 'standard'}},
    {'mode_id': 'ours_frames_pulse', 'title': '10 кадров · пульс',
     'subtitle': 'LANT 329 байт · дыхание пятью кадрами', 'category': 'ours',
     'kind': 'standard', 'group': 'Кадры', 'badge': 'Наш режим',
     'quick': {'color': 'frame', 'brightness': 'standard', 'speed': 'standard'}},
)

# Keep example IDs readable by older drafts, but out of the regular library.
ALL_MODES = STOCK_MODES + READY_MODES
ADVANCED_EXAMPLES = {'ours_buttons_flash', 'ours_triggers_battery', 'ours_gamepad'}
READY_MODES = tuple(item for item in READY_MODES if item['mode_id'] not in ADVANCED_EXAMPLES)
_MODE_BY_ID = {item['mode_id']: item for item in ALL_MODES}


def builtin_mode(mode_id):
    return _MODE_BY_ID.get(mode_id)


STOCK_PALETTES = {
    'default': ('#829def', '#829def', '#829def'),
    'flow': ('#9d83ff', '#5cdaed', '#f67eab'),
    'breathing': ('#9d83ff', '#5cdaed'),
    'gradient': ('#9d83ff', '#5cdaed', '#f67eab'),
    'solid': ('#9d83ff',),
    'off': ('#555e70',),
}

STATIC_NEON = (
    '#ff3b6b', '#ff7a45', '#ffd23f', '#9be15d', '#37d5d6',
    '#4aa8ff', '#7c6cff', '#b46cff', '#ff5cc8', '#ff4f8b',
)
STATIC_WARM = (
    '#ffb703', '#fb8500', '#ff7b00', '#ff9e00', '#ffd000',
    '#ff8800', '#e85d04', '#f48c06', '#ffba08', '#faa307',
)


def _wave_frames():
    frames = []
    for frame in range(10):
        row = []
        for led in range(10):
            hue = (led * 0.085 + frame * 0.05) % 1.0
            wave = 0.22 + 0.78 * max(0.0, math.sin(math.pi * ((led / 10.0 - frame / 10.0) % 1.0)))
            r, g, b = colorsys.hsv_to_rgb(hue, 0.82, 1.0)
            row.append(rgb_hex((round(r * wave * 255), round(g * wave * 255), round(b * wave * 255))))
        frames.append(tuple(row))
    return tuple(frames)


def _pulse_frames():
    # Five colour frames; transition=breathing doubles them to 10 wire frames.
    palette = ('#00d9ff', '#6c7bff', '#b46cff', '#ff5cc8', '#ff9d5c')
    frames = []
    for index, color in enumerate(palette):
        frames.append(tuple(color for _ in range(10)))
    return tuple(frames)


def standard_mode_fields(mode_id):
    """Return LightingDraft-compatible kwargs for a standard draft mode."""
    if mode_id in ('ours_static_neon', 'ours_static_warm'):
        colors = STATIC_NEON if mode_id.endswith('neon') else STATIC_WARM
        frames = (tuple(colors),)
        return {
            'effect': 'per_led', 'brightness': 100, 'period': 50,
            'colors': ('#ff3b6b', '#37d5d6', '#b46cff'), 'frames': frames,
            'transition': 'smooth',
        }
    if mode_id == 'ours_frames_wave':
        return {
            'effect': 'frames', 'brightness': 100, 'period': 30,
            'colors': ('#00d9ff', '#7c6cff', '#ff5cc8'), 'frames': _wave_frames(),
            'transition': 'smooth',
        }
    if mode_id == 'ours_frames_pulse':
        return {
            'effect': 'frames', 'brightness': 90, 'period': 25,
            'colors': ('#00d9ff', '#b46cff', '#ff9d5c'), 'frames': _pulse_frames(),
            'transition': 'breathing',
        }
    meta = _MODE_BY_ID.get(mode_id)
    effect = meta['effect'] if meta else 'flow'
    colors = STOCK_PALETTES.get(effect, STOCK_PALETTES['flow'])
    return {
        'effect': effect, 'brightness': 75, 'period': 50,
        'colors': colors, 'frames': (tuple([colors[0]] * 10),),
        'transition': 'smooth',
    }


def _tilt_neon_config():
    base = codec.default_config()
    background = tuple(
        (14 + index * 3, 5 + index, 44 + index * 9) for index in range(10))
    charge = replace(base.charge, mode=codec.CHARGE_OFF)
    return replace(
        base, background=background, axis=0, direction=-1, center_counts=0,
        range_counts=4096, smoothing_ms=100, width_q8=384, tail_q8=1024,
        dot_color=(0, 196, 255), dot_brightness=100, mask=(255,) * 10,
        refresh_ms=40, charge=charge).validate()


def _tilt_sunset_config():
    base = codec.default_config()
    background = tuple(
        (44 + index * 10, 10 + index * 2, 18 + index * 2) for index in range(10))
    charge = replace(base.charge, mode=codec.CHARGE_OFF)
    return replace(
        base, background=background, axis=1, direction=1, center_counts=0,
        range_counts=3800, smoothing_ms=140, width_q8=320, tail_q8=896,
        dot_color=(255, 156, 54), dot_brightness=95, mask=(255,) * 10,
        refresh_ms=45, charge=charge).validate()


def charge_palette(count):
    return {
        1: ((0, 255, 0),),
        2: ((255, 0, 0), (0, 255, 0)),
        3: ((255, 0, 0), (255, 155, 0), (0, 255, 0)),
        4: ((255, 0, 0), (255, 95, 0), (255, 210, 0), (0, 255, 0)),
    }[count]


def _charge_strip_config():
    base = codec.default_config()
    charge = replace(
        base.charge, mode=codec.CHARGE_ALWAYS, layout=codec.CHARGE_STRIP,
        event_duration_ms=3000, brightness=100, empty_mv=3200, full_mv=3800,
        direction=1, band_count=3, band_mv=(0, 3375, 3723, 0),
        band_colors=charge_palette(3) + ((0, 0, 0),),
        has_background=False, background=((0, 0, 0),) * 10)
    return replace(
        base, background=((9, 12, 22),) * 10, axis=0, direction=-1,
        center_counts=0, range_counts=4096, smoothing_ms=100, width_q8=256,
        tail_q8=768, dot_color=(0, 190, 255), dot_brightness=0,
        mask=(255,) * 10, refresh_ms=50, charge=charge).validate()


def _charge_event_config():
    base = codec.default_config()
    background = tuple((10 + i * 4, 12 + i * 6, 28 + i * 8) for i in range(10))
    charge = replace(
        base.charge, mode=codec.CHARGE_EVENT, layout=codec.CHARGE_ALL,
        event_duration_ms=3500, brightness=90, empty_mv=3200, full_mv=3800,
        direction=-1, band_count=4, band_mv=(3000, 3350, 3600, 3800),
        band_colors=charge_palette(4),
        has_background=True, background=tuple((5 + i * 2, 8 + i * 2, 20 + i * 3) for i in range(10)))
    return replace(
        base, background=background, axis=2, direction=1, center_counts=0,
        range_counts=4096, smoothing_ms=120, width_q8=256, tail_q8=768,
        dot_color=(120, 110, 255), dot_brightness=0, mask=(255,) * 10,
        refresh_ms=50, charge=charge).validate()


def _tilt_cyan_blue_config():
    base = codec.default_config()
    charge = replace(base.charge, mode=codec.CHARGE_OFF)
    return replace(
        base, background=((0, 255, 255),) * 10, axis=0, direction=-1,
        center_counts=0, range_counts=4096, smoothing_ms=100, width_q8=256,
        tail_q8=768, dot_color=(0, 0, 255), dot_brightness=100,
        mask=(255,) * 10, refresh_ms=50, charge=charge).validate()


def _charge_center_config():
    base = codec.default_config()
    charge = replace(
        base.charge, mode=codec.CHARGE_BACKGROUND, layout=codec.CHARGE_CENTER,
        event_duration_ms=3000, brightness=100, empty_mv=3200, full_mv=3800,
        direction=1, band_count=3, band_mv=(0, 3375, 3723, 0),
        band_colors=charge_palette(3) + ((0, 0, 0),),
        has_background=False, background=((0, 0, 0),) * 10)
    return replace(
        base, background=((8, 10, 20),) * 10, axis=0, direction=-1,
        center_counts=0, range_counts=4096, smoothing_ms=100, width_q8=256,
        tail_q8=768, dot_color=(0, 190, 255), dot_brightness=0,
        mask=(255,) * 10, refresh_ms=50, charge=charge).validate()


def _gamepad_config():
    slots = (
        codec.ReactionSlot(codec.REACTION_ANALOG_SCALE, 1 << 12, (255,0,0), 100, 1),
        codec.ReactionSlot(codec.REACTION_ANALOG_SCALE, 1 << 13, (0,255,0), 100, 1),
        codec.ReactionSlot(codec.REACTION_BATTERY_OVERLAY, 1 << 25, (0,0,0), 100, 2000),
        codec.ReactionSlot(codec.REACTION_WAVE_CENTER, 432, (255,0,120), 100, 500),
    ) + (codec.ReactionSlot(),) * 4
    return codec.LightingReactionsConfig(slots=slots).validate()


def _triggers_scale_config():
    slots = (
        codec.ReactionSlot(codec.REACTION_ANALOG_SCALE, 1 << 12,
                           (0, 217, 255), 100, 0),
        codec.ReactionSlot(codec.REACTION_ANALOG_SCALE, 1 << 13,
                           (255, 90, 120), 100, 0),
    ) + (codec.ReactionSlot(),) * 6
    return codec.LightingReactionsConfig(slots=slots).validate()


def _triggers_fill_config():
    slots = (
        codec.ReactionSlot(codec.REACTION_ANALOG_FILL, 1 << 12,
                           (60, 230, 140), 100, 0),
        codec.ReactionSlot(codec.REACTION_ANALOG_FILL, 1 << 13,
                           (255, 180, 60), 100, 0),
    ) + (codec.ReactionSlot(),) * 6
    return codec.LightingReactionsConfig(slots=slots).validate()


def _triggers_battery_config():
    slots = (
        codec.ReactionSlot(
            codec.REACTION_BATTERY_OVERLAY,
            codec.REACTION_BATTERY_OVERLAY_DEFAULT_BUTTON,
            (255, 255, 255), 100,
            codec.REACTION_BATTERY_OVERLAY_DEFAULT_DURATION),
    ) + (codec.ReactionSlot(),) * 7
    return codec.LightingReactionsConfig(slots=slots).validate()


def _buttons_flash_config():
    slots = (
        codec.ReactionSlot(codec.REACTION_SWITCH, 1 << 4, (255, 48, 72), 100, 550),
    ) + (codec.ReactionSlot(),) * 7
    return codec.LightingReactionsConfig(slots=slots).validate()


def _buttons_waves_config():
    slots = (
        codec.ReactionSlot(codec.REACTION_WAVE_EDGE, (1 << 4) | (1 << 5),
                           (0, 205, 255), 92, 850),
        codec.ReactionSlot(codec.REACTION_SMOOTH, 1 << 10, (160, 105, 255), 80, 700),
        codec.ReactionSlot(),
        codec.ReactionSlot(codec.REACTION_WAVE_CENTER, 1 << 8, (255, 185, 55), 85, 900),
    ) + (codec.ReactionSlot(),) * 4
    return codec.LightingReactionsConfig(slots=slots).validate()


_LTC_BUILDERS = {
    'ours_tilt_neon': _tilt_neon_config,
    'ours_tilt_sunset': _tilt_sunset_config,
    'ours_charge_strip': _charge_strip_config,
    'ours_charge_event': _charge_event_config,
    'ours_tilt_cyan_blue': _tilt_cyan_blue_config,
    'ours_charge_center': _charge_center_config,
}
_LTRX_BUILDERS = {
    'ours_buttons_flash': _buttons_flash_config,
    'ours_buttons_waves': _buttons_waves_config,
    'ours_gamepad': _gamepad_config,
    'ours_triggers_scale': _triggers_scale_config,
    'ours_triggers_fill': _triggers_fill_config,
    'ours_triggers_battery': _triggers_battery_config,
}


def ready_ltc_config(mode_id):
    return _LTC_BUILDERS[mode_id]()


def ready_ltrx_config(mode_id):
    return _LTRX_BUILDERS[mode_id]()


# ---------------------------------------------------------------------------
# Pure preview renderers
# ---------------------------------------------------------------------------

def _blend_pixel(background, foreground, alpha):
    alpha = max(0.0, min(1.0, float(alpha)))
    if alpha <= 0.0:
        return list(background)
    return [round(background[c] * (1.0 - alpha) + foreground[c] * alpha)
            for c in range(3)]


def _charge_band_color(charge, battery):
    level_mv = charge.empty_mv + max(0.0, min(1.0, float(battery))) * (
        charge.full_mv - charge.empty_mv)
    band = 0
    for index in range(charge.band_count):
        if index == 0 or level_mv >= charge.band_mv[index]:
            band = index
    return scale_color(charge.band_colors[band], charge.brightness / 100.0)


def _charge_lit_count(battery):
    battery = max(0.0, min(1.0, float(battery)))
    if battery <= 0.0:
        return 0
    if battery >= 1.0:
        return 10
    return min(10, int(math.ceil(battery * 10 - 1e-9)))


def _charge_pair_order(direction):
    pairs = ((4, 5), (3, 6), (2, 7), (1, 8), (0, 9))
    return pairs if direction >= 0 else tuple(reversed(pairs))


def _render_charge_pixels(config, battery, fallback=None):
    """Approximate firmware charge frame for all three layouts.

    ``CHARGE_CENTER`` fills symmetric pairs from the middle outwards; when the
    battery level ends inside a pair both LEDs receive a half-brightness step.
    """
    charge = config.charge
    color = _charge_band_color(charge, battery)
    background = [list(hex_rgb(c)) for c in config.background]
    if fallback is not None:
        background = [list(hex_rgb(c)) for c in fallback]
    if charge.layout == codec.CHARGE_ALL:
        return [list(color) for _ in range(10)]
    if charge.has_background:
        background = [list(hex_rgb(c)) for c in charge.background]

    lit = _charge_lit_count(battery)
    pixels = [list(pixel) for pixel in background]
    if charge.layout == codec.CHARGE_CENTER:
        full_pairs, half = divmod(lit, 2)
        for pair_index, pair in enumerate(_charge_pair_order(charge.direction)):
            if pair_index < full_pairs:
                factor = 1.0
            elif pair_index == full_pairs and half:
                factor = 0.5
            else:
                continue
            for index in pair:
                pixels[index] = _blend_pixel(background[index], color, factor)
        return pixels

    order = range(10) if charge.direction >= 0 else range(9, -1, -1)
    for position, index in enumerate(order):
        if position < lit:
            pixels[index] = list(color)
    return pixels


def preview_ltc(config, cycle=0.0, battery=0.65, *, masked=True):
    """Approximate 10-channel preview of a DynamicLightingConfig."""
    cycle = float(cycle) % 1.0
    background = [list(hex_rgb(color)) for color in config.background]
    charge = config.charge
    under_dot = charge.mode == codec.CHARGE_BACKGROUND
    charge_active = (under_dot or charge.mode == codec.CHARGE_ALWAYS or
                     (charge.mode in (codec.CHARGE_EVENT, codec.CHARGE_COMBO)
                      and cycle < 0.62))
    if charge_active and (under_dot or charge.brightness > 0):
        if under_dot:
            pixels = _render_charge_pixels(config, battery, fallback=background)
        elif charge.layout == codec.CHARGE_ALL:
            band_color = _charge_band_color(charge, battery)
            pixels = [list(band_color) for _ in range(10)]
        else:
            pixels = _render_charge_pixels(config, battery, fallback=background)
    else:
        pixels = [list(pixel) for pixel in background]

    dot_visible = (config.dot_brightness > 0 and
                   (under_dot or not charge_active))
    if dot_visible:
        position = (cycle * 10.0) if config.direction >= 0 else (10.0 - cycle * 10.0)
        span = max(0.6, config.width_q8 / 256.0)
        tail = max(0.0, config.tail_q8 / 256.0)
        dot = hex_rgb(config.dot_color)
        for index in range(10):
            if config.mask[index] == 0:
                continue
            distance = abs(index + 0.5 - position)
            if distance <= span:
                weight = 1.0
            elif tail > 0 and distance <= span + tail:
                weight = 1.0 - (distance - span) / tail
            else:
                weight = 0.0
            if weight > 0:
                alpha = (config.dot_brightness / 100.0) * weight
                pixels[index] = _blend_pixel(pixels[index], dot, alpha)
    return [rgb_hex(scale_color(pixel, config.mask[i] / 255.0 if masked else 1.0))
            for i, pixel in enumerate(pixels)]


def _analog_channels(bit):
    if bit == 12:  # LT: left half, outer edge 0 -> centre 4
        return list(range(5))
    return [9, 8, 7, 6, 5]  # RT: right half, outer edge 9 -> centre 5


def preview_ltrx(config, cycle=0.0, base=None, mask=None, ltc_config=None,
                 battery=0.65, lt=None, rt=None):
    """Approximate 10-channel preview of button/trigger reactions over a base.

    Supply an unmasked base. Firmware applies the mask once after composition.
    """
    cycle = float(cycle) % 1.0
    if base is not None:
        pixels = [list(hex_rgb(color)) for color in list(base)[:10]]
        while len(pixels) < 10:
            pixels.append([10, 14, 24])
    else:
        pixels = [[10, 14, 24] for _ in range(10)]
    ltc = ltc_config if ltc_config is not None else codec.default_config()
    left_level = cycle if lt is None else max(0.0, min(1.0, float(lt)))
    right_level = cycle if rt is None else max(0.0, min(1.0, float(rt)))
    overlay_active = False
    for slot in config.slots:
        if slot.kind == codec.REACTION_OFF or slot.button_mask == 0:
            continue
        if slot.kind in codec.REACTION_ANALOG_KINDS:
            for bit, level in ((12, left_level), (13, right_level)):
                if not (slot.button_mask & (1 << bit)):
                    continue
                for j, index in enumerate(_analog_channels(bit)):
                    alpha = level
                    if slot.kind == codec.REACTION_ANALOG_SCALE:
                        alpha = max(0.0, min(1.0, 5 * level - j))
                    pixels[index] = _blend_pixel(
                        pixels[index], slot.color, alpha * slot.brightness / 100.0)
            continue
        if slot.kind == codec.REACTION_BATTERY_OVERLAY:
            if cycle < 0.62:
                overlay_active = True
            continue
        if slot.kind == codec.REACTION_SWITCH:
            strength = [1.0 if cycle < 0.55 else 0.0] * 10
        elif slot.kind == codec.REACTION_SMOOTH:
            level = math.sin(cycle * math.pi) ** 2
            strength = [level] * 10
        elif slot.kind == codec.REACTION_WAVE_EDGE:
            pos = (cycle * 2.0) % 1.0 * 11.0 - 1.0
            strength = [max(0.0, 1.0 - abs(i - pos) / 2.2) if pos < 11 else 0.0
                        for i in range(10)]
        elif slot.kind == codec.REACTION_WAVE_CENTER:
            spread = cycle * 6.0
            strength = [max(0.0, 1.0 - abs(abs(i - 4.5) - spread) / 2.0)
                        for i in range(10)]
        else:
            strength = [0.0] * 10
        color = scale_color(slot.color, slot.brightness / 100.0)
        for index in range(10):
            if strength[index] > 0:
                pixels[index] = list(add_color(
                    pixels[index], scale_color(color, strength[index])))
    if overlay_active:
        pixels = _render_charge_pixels(ltc, battery, fallback=[(0, 0, 0)] * 10)
    return [rgb_hex(scale_color(pixel, mask[i] / 255.0) if mask is not None else pixel)
            for i, pixel in enumerate(pixels)]


def preview_animation(config, cycle=0.0):
    """Preview an AnimationConfig: 10 channels from its 10x10 frame matrix."""
    cycle = float(cycle) % 1.0
    frames = config.frames
    if not frames:
        return ['#000000'] * 10
    if len(frames) == 1:
        frame = frames[0]
        return [rgb_hex(scale_color(frame[i], config.mask[i] / 255.0))
                for i in range(10)]
    position = cycle * len(frames)
    index = int(position) % len(frames)
    fraction = position - int(position)
    next_index = (index + 1) % len(frames)
    result = []
    for led in range(10):
        a = hex_rgb(frames[index][led])
        b = hex_rgb(frames[next_index][led])
        mixed = tuple(round(a[c] * (1 - fraction) + b[c] * fraction)
                      for c in range(3))
        result.append(rgb_hex(scale_color(mixed, config.mask[led] / 255.0)))
    return result
