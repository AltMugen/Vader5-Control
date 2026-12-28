"""Pure state, draft/snapshot/local-file separation, capability view and preview.

No Qt or HID I/O is imported here.  All wire formats are delegated to the real
``gui/dynamic_lighting.py`` and ``gui/lighting.py`` modules through compat.py.
"""
from dataclasses import dataclass, replace
import colorsys
import math
from pathlib import Path
import time

from . import advanced_store, compat, modes
from .presets import (LightingPreset, PresetError, PresetFile, load_preset_file,
                      upsert_preset_file)


lighting = compat.lighting
codec = compat.dynamic_lighting

EFFECTS = (
    ('default', 'По умолчанию'),
    ('flow', 'Радуга'),
    ('breathing', 'Дыхание'),
    ('gradient', 'Градиент'),
    ('solid', 'Статика'),
    ('off', 'Выключить'),
    ('per_led', 'Статика по каналам'),
    ('frames', 'Покадровая анимация'),
)
EFFECT_LABELS = dict(EFFECTS)
EFFECT_KEYS = tuple(key for key, _label in EFFECTS)
TRANSITIONS = (('smooth', 'Плавный'), ('breathing', 'Дыхание'))
TRANSITION_LABELS = dict(TRANSITIONS)

A3_KINDS = (4, 5, 8, 9, 10, 11)
KIND_META = {
    4: {
        'title': 'LGHT v2 · штатная подсветка',
        'expected': 'переменная длина',
        'note': ('A3 kind 4. Длина блока зависит от эффекта и числа цветов. '
                 'Режим LGHT solid не определяет владельца подсветки.'),
    },
    5: {
        'title': 'XMUL · mapping',
        'expected': 'переменная длина',
        'note': ('A3 kind 5. XMUL переменной длины: фиксированный размер '
                 'не проверяется, показывается фактическая длина из A3.'),
    },
    8: {
        'title': 'LTCF v2 · расширенная подсветка',
        'expected': '137 байт',
        'note': ('A3 kind 8. 10-канальный фон, наклон, заряд и комбинации. '
                 'Применение kind 8 активирует LTCF.'),
    },
    9: {
        'title': 'LTRX v1 · реакции на кнопки',
        'expected': '97 байт',
        'note': ('A3 kind 9. Восемь слотов реакций. Применение kind 9 '
                 'активирует LTCF.'),
    },
    10: {
        'title': 'LANT · покадровая анимация',
        'expected': '329 байт',
        'note': ('A3 kind 10. 10 кадров × 10 LED. Отдельный режим LANT; '
                 'запись только при подтверждённой поддержке прошивки.'),
    },
    11: {
        'title': 'LSTA · владелец и статус (read-only)',
        'expected': '8 байт',
        'note': ('A3 kind 11. LSTA + version=1 + owner (0 LGHT, 1 LTCF, 2 LANT) '
                 '+ dirty (0/1) + flags (бит 0 — ошибка сохранения, '
                 'бит 1 — поддержка новых расширений). '
                 'На прошивках без kind 11 владелец не угадывается.'),
    },
}
CUSTOM_KINDS = (8, 9, 10, 11)
EXPECTED_CUSTOM_SIZES = {
    8: codec.LTCF_V2_SIZE,
    9: codec.LTRX_SIZE,
    10: codec.ANIMATION_SIZE,
    11: 8,
}
CAPABILITY_REASONS = {
    'disabled': 'опрос расширенных записей отключён',
    'probe': 'нет связи с устройством',
    'legacy': 'требуется GPA6',
    'identity': 'устройство не прошло проверку GPA6',
    'unsupported': 'прошивка не поддерживает запись',
    'format': 'запись повреждена или имеет другой размер',
}
OWNERSHIP_NOTE = ('Владелец подсветки определяется только валидной LSTA '
                  '(A3 kind 11, read-only). На прошивках без kind 11 владелец '
                  'не угадывается; режим LGHT solid не определяет владельца подсветки.')

CHARGE_MODES = (
    (codec.CHARGE_OFF, 'Выключен'),
    (codec.CHARGE_ALWAYS, 'Всегда при заряде'),
    (codec.CHARGE_EVENT, 'Событие'),
    (codec.CHARGE_COMBO, 'Событие + заряд'),
    (codec.CHARGE_BACKGROUND, 'Постоянный фон под точкой'),
)
CHARGE_LAYOUTS = (
    (codec.CHARGE_STRIP, 'Полоса'),
    (codec.CHARGE_ALL, 'Вся подсветка'),
    (codec.CHARGE_CENTER, 'От центра к краям'),
)
CHARGE_MODE_LABELS = dict(CHARGE_MODES)
CHARGE_LAYOUT_LABELS = dict(CHARGE_LAYOUTS)
LTC_AXES = ((0, '0 · X'), (1, '1 · Y'), (2, '2 · Z'))
LTC_AXIS_LABELS = dict(LTC_AXES)
REACTION_KINDS = (
    (codec.REACTION_OFF, 'Выключена'),
    (codec.REACTION_SWITCH, 'Переключение (цвет на всё время)'),
    (codec.REACTION_SMOOTH, 'Плавно (появление и затухание)'),
    (codec.REACTION_WAVE_EDGE, 'Волна от края (0→9)'),
    (codec.REACTION_WAVE_CENTER, 'Волна от центра (край←центр)'),
    (codec.REACTION_ANALOG_SCALE, 'Аналоговая шкала LT/RT (5 LED)'),
    (codec.REACTION_ANALOG_FILL, 'Аналоговая заливка половины LT/RT'),
    (codec.REACTION_BATTERY_OVERLAY, 'Батарея поверх (цвета LTCF)'),
)
REACTION_KIND_LABELS = dict(REACTION_KINDS)
LTCF_STEPS = (
    (6, 'Каналы и кадры'),
    (1, 'Фон и яркость'),
    (2, 'Наклон'),
    (3, 'Заряд'),
    (4, 'Реакции на кнопки'),
    (5, 'Кадры анимации'),
)


ERROR_MESSAGES = {
    "global_format": "Формат общих настроек не поддерживается.",
    "global_verify": "Общие настройки не прошли проверку обратным чтением.",
    'rgb_missing': 'Совместимый приёмник не найден. Подключите USB-донгл и включите геймпад в режиме донгла.',
    'rgb_multiple': 'Подключено несколько донглов. Оставьте один для настройки подсветки.',
    'rgb_permission': 'Нет доступа к HID. Выдайте права на hidraw (vader5 n) и переподключите донгл.',
    'rgb_busy': 'Подсветку уже настраивает другое приложение или экземпляр Vader5 Control.',
    'rgb_timeout': 'Геймпад не ответил. Разбудите его и закройте Steam и Padctl.',
    'rgb_write': 'Не удалось отправить команду геймпаду.',
    'rgb_format': 'Формат конфигурации не поддерживается. Запись остановлена.',
    'rgb_profile': 'Профиль геймпада изменился. Считайте настройки повторно.',
    'rgb_stale': 'Настройки геймпада изменились извне. Считайте их повторно перед применением.',
    'rgb_checksum': 'Ошибка контрольной суммы ответа геймпада.',
    'rgb_colors': 'Проверьте цвета: для LGHT v2 — 1–8 (для градиента минимум 2), для legacy — 1–5.',
    'rgb_frames': 'Нужны 1–10 кадров по 10 цветов; для дыхания — не более 5 цветных кадров.',
    'rgb_verify': 'Обратное чтение не совпало с отправленными настройками. Считайте подсветку повторно.',
    'rgb_save': 'Геймпад не подтвердил сохранение подсветки.',
    'rgb_unsupported': 'Операция не поддерживается этой версией прошивки.',
    'rgb_preview': 'Предпросмотр не синхронизирован с геймпадом.',
    'device_owned': 'Геймпад используется другим приложением. Закройте его и повторите операцию.',
    'device_format': 'Геймпад вернул неизвестный формат данных.',
    'access_unsupported': 'Запись разрешения не поддерживается этой версией прошивки.',
    'access_verify': 'Геймпад не подтвердил изменение доступа.',
    'input_format': 'Не поддерживается формат настроек или нарушен диапазон значений.',
    'input_xmul8_layout': 'Редактор кривых не поддерживает эту структуру XMUL v8. Не преобразовывайте профиль вручную.',
    'input_verify': 'Обратное чтение не совпало. Считайте состояние заново; резервная копия сохранена.',
    'motor_format': 'Формат настроек моторов этой прошивки пока не поддерживается. Профиль не изменён.',
    'motor_verify': 'Обратное чтение настроек моторов не совпало. Повторите чтение; резервная копия сохранена.',
    'tester_native': 'Переключитесь в Native для проверки физических кнопок.',
    'tester_steam': 'Закройте Steam перед запуском тестера.',
    'tester_missing': 'Vader 5 Pro недоступен через SDL. Проверьте подключение и разрешение сторонним приложениям.',
    'motor_hint': 'Для отдельной проверки триггеров нужен донгл и закрытые Steam/Padctl. Вибрация длится 0,3 с.',
    'bt_timeout': 'Геймпад выбран, но поток ввода не появился. Разбудите его и повторите подключение.',
    'bt_failed': 'Не удалось настроить Bluetooth-подключение.',
}


class UserError(RuntimeError):
    """Validation/state error with a ready-to-display Russian message."""


def describe_error(error):
    if isinstance(error, UserError):
        return str(error)
    if isinstance(error, (PresetError, advanced_store.AdvancedStoreError)):
        return str(error)
    key = getattr(error, 'key', None)
    detail = getattr(error, 'detail', '') or ''
    if key in ERROR_MESSAGES:
        if key in ('rgb_unsupported', 'rgb_verify') and detail:
            return f'{ERROR_MESSAGES[key]} {detail}'
        return ERROR_MESSAGES[key]
    if isinstance(error, codec.LightingCodecError):
        return f'Проверьте параметры: {error}'
    if isinstance(error, OSError):
        return f'Ошибка ввода-вывода: {error}'
    return str(error) or error.__class__.__name__


@dataclass(frozen=True)
class DigestProbe:
    """One read-only A3 digest result (never a write capability by itself)."""
    kind: int
    status: int | None = None
    slot: int | None = None
    total: int | None = None
    crc: int | None = None
    error: str | None = None
    disabled: bool = False


@dataclass(frozen=True)
class LstaStatus:
    """Parsed read-only kind-11 8-byte LSTA status; never guessed."""
    available: bool = False
    reason: str = ''
    version: int | None = None
    owner: int | None = None
    dirty: bool = False
    flags: int = 0
    raw: bytes = b''
    detail: str = ''

    @property
    def save_error(self):
        return bool(self.flags & 1)

    @property
    def supports_extensions(self):
        return bool(self.flags & 2)

    @property
    def extensions(self):
        return self.supports_extensions

    @property
    def extensions_supported(self):
        return self.supports_extensions

    @property
    def owner_key(self):
        return {0: 'lght', 1: 'ltcf', 2: 'lant'}.get(self.owner, 'unknown')

    @property
    def owner_label(self):
        return {0: 'LGHT (штатная)', 1: 'LTCF (расширенная)',
                2: 'LANT (кадры)'}.get(self.owner, 'Не определён')


LSTA_OWNER_LABELS = {0: 'LGHT (штатная)', 1: 'LTCF (расширенная)', 2: 'LANT (кадры)'}


def snapshot_supports_extensions(snapshot):
    """LSTA flags bit 1 (mask 2) is the firmware contract for new records."""
    lsta = getattr(snapshot, 'lsta', None) if snapshot is not None else None
    return bool(lsta is not None and lsta.available and (lsta.flags & 2))


def supports_layer(snapshot, config=None):
    if snapshot_supports_extensions(snapshot):
        return True
    status = getattr(snapshot, 'lsta', None)
    if status is None or not status.available or status.flags:
        return False
    charge = getattr(config, 'charge', None)
    if charge and (charge.mode == codec.CHARGE_BACKGROUND or charge.layout == codec.CHARGE_CENTER):
        return False
    return not any(slot.kind >= codec.REACTION_ANALOG_SCALE for slot in getattr(config, 'slots', ()))


EXTENSIONS_REQUIRED = ('Новая расширенная подсветка не подтверждена прошивкой: '
                       'нужен LSTA flags & 2.')


def parse_lsta(raw):
    """Parse the exact 8-byte read-only LSTA record (no extra protocol)."""
    raw = bytes(raw)
    if len(raw) != 8:
        return LstaStatus(False, 'format', raw=raw,
                          detail='LSTA: ожидается ровно 8 байт')
    if raw[:4] != b'LSTA':
        return LstaStatus(False, 'format', raw=raw,
                          detail='LSTA: неверная сигнатура')
    version, owner, dirty, flags = raw[4], raw[5], raw[6], raw[7]
    if version != 1:
        return LstaStatus(False, 'format', raw=raw,
                          detail='LSTA: поддерживается только version=1')
    if owner not in (0, 1, 2):
        return LstaStatus(False, 'format', raw=raw,
                          detail='LSTA: неизвестный owner')
    if dirty not in (0, 1):
        return LstaStatus(False, 'format', raw=raw,
                          detail='LSTA: dirty должен быть 0 или 1')
    return LstaStatus(True, '', version=version, owner=owner,
                      dirty=bool(dirty), flags=flags, raw=raw)


@dataclass(frozen=True)
class DeviceSnapshot:
    """Everything explicitly read from the controller; never edited by drafts."""
    info: dict
    dialect: str
    config: object | None
    probes: dict
    capabilities: object | None
    read_at: float = 0.0
    lsta: LstaStatus | None = None
    state_token: tuple | None = None
    global_raw: bytes | None = None
    dbcf: object | None = None
    rbcf: object | None = None
    stock_stick_options: bytes | None = None


@dataclass(frozen=True)
class LightingDraft:
    effect: str = 'flow'
    brightness: int = 75
    period: int = 50
    colors: tuple = ('#9d83ff', '#5cdaed', '#f67eab')
    frames: tuple = (tuple(['#9d83ff'] * 10),)
    transition: str = 'smooth'

    def to_preset(self, name):
        return LightingPreset.from_raw(name, {
            'effect': self.effect,
            'brightness': self.brightness,
            'period': self.period,
            'colors': list(self.colors),
            'frames': [list(frame) for frame in self.frames],
            'transition': self.transition,
        })

    @property
    def frame_count(self):
        return len(self.frames)

    def current_frame(self, index):
        index = max(0, min(int(index), len(self.frames) - 1))
        return self.frames[index]


def _valid_hex(value):
    return (isinstance(value, str) and len(value) == 7 and value.startswith('#')
            and all(c in '0123456789abcdefABCDEF' for c in value[1:]))


def _normalized_hex(value, fallback='#000000'):
    return value.lower() if _valid_hex(value) else fallback


def _hex_rgb(value):
    if not _valid_hex(value):
        raise UserError('Цвет должен быть в формате #rrggbb.')
    return tuple(bytes.fromhex(value[1:]))


def _rgb_hex(color):
    return modes.rgb_hex(color)


def _percent_to_mask(value):
    """Map 0..100% to the LTCF/LANT per-channel mask value 0..255."""
    value = max(0, min(100, int(value)))
    return (value * 255 + 50) // 100


def _mask_percent(mask):
    """Average per-channel mask value as 0..100% for the master slider."""
    values = tuple(mask)
    if not values:
        return 0
    total = sum(int(value) for value in values)
    return (total * 100 + (len(values) * 255) // 2) // (len(values) * 255)


def _int_value(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UserError(f'{label}: ожидается целое число.')
    if isinstance(value, float) and not value.is_integer():
        raise UserError(f'{label}: ожидается целое число.')
    return int(value)


def _default_frames():
    return (tuple(['#9d83ff'] * 10),)


def default_draft():
    return LightingDraft()


def draft_from_preset(preset):
    return LightingDraft(
        effect=preset.effect,
        brightness=preset.brightness,
        period=preset.period,
        colors=preset.colors,
        frames=preset.frames,
        transition=preset.transition,
    )


def _normalize_frames(raw_frames):
    frames = []
    if isinstance(raw_frames, (list, tuple)):
        for frame in raw_frames[:10]:
            if not isinstance(frame, (list, tuple)) or len(frame) != 10:
                continue
            frames.append(tuple(_normalized_hex(color) for color in frame))
    if not frames:
        return _default_frames()
    return tuple(frames)


def draft_from_snapshot(snapshot):
    """Build a fresh standard draft from a snapshot, without touching it."""
    if snapshot is None or snapshot.config is None:
        return default_draft()
    config = snapshot.config
    effect = getattr(config, 'effect', 'flow')
    if effect not in EFFECT_LABELS:
        effect = 'flow'
    brightness = getattr(config, 'brightness', 75)
    period = getattr(config, 'period', 50)
    colors = tuple(_normalized_hex(color, '#9d83ff')
                   for color in getattr(config, 'colors', ()) if _valid_hex(color))
    colors = colors[:8]
    if not colors:
        colors = default_draft().colors
    frames = _default_frames()
    transition = 'breathing' if effect == 'breathing' else 'smooth'
    try:
        if getattr(config, 'supports_frames', False):
            keyframes = config.keyframes
            if isinstance(keyframes, (list, tuple)) and 1 <= len(keyframes) <= 10:
                frames = _normalize_frames(keyframes)
            if getattr(config, 'independent_channels', False):
                if len(keyframes) == 1:
                    effect = 'per_led'
                elif len(keyframes) > 1:
                    effect = 'frames'
    except Exception:
        pass
    saved = None
    try:
        if snapshot.capabilities is not None:
            saved = lighting.saved_standard_effect(config, snapshot.capabilities)
    except Exception:
        saved = None
    if saved:
        effect = saved.get('effect', effect)
        if effect not in EFFECT_LABELS:
            effect = 'solid'
        if 'frames' in saved:
            frames = _normalize_frames(saved['frames'])
        if 'brightness' in saved:
            brightness = saved['brightness']
        if 'period' in saved:
            period = saved['period']
        if 'transition' in saved:
            transition = saved['transition']
    brightness = max(0, min(100, int(brightness))) if isinstance(brightness, (int, float)) else 75
    period = max(0, min(255, int(period))) if isinstance(period, (int, float)) else 50
    if transition not in TRANSITION_LABELS:
        transition = 'smooth'
    if effect == 'gradient' and len(colors) < 2:
        colors = tuple(colors) + ('#5cdaed',)
    return LightingDraft(effect=effect, brightness=int(brightness), period=int(period),
                         colors=tuple(colors), frames=frames, transition=transition)


def snapshot_key(snapshot):
    """Endpoint identity and active slot, not just a firmware version.

    GPA6 does not expose a board UID through the GUI's existing commands.
    The HID endpoint identifies this device instance; include protocol and
    component versions to avoid transferring drafts across firmware changes.
    """
    if snapshot is None or snapshot.config is None:
        return None
    info = snapshot.info or {}
    endpoint = getattr(snapshot.config, 'device', None)
    versions = tuple(info.get(name) for name in (
        'firmware_value', 'receiver_firmware', 'board_firmware',
        'aux_firmware', 'radio_firmware', 'device_type'))
    return (endpoint, snapshot.dialect, versions, snapshot.config.profile)


class AppState:
    _DRAFT_FIELDS = (
        'draft', 'draft_initialized', 'draft_dirty', 'draft_source', 'frame_index',
        'ltc_draft', 'ltc_initialized', 'ltc_dirty', 'ltc_source',
        'ltrx_draft', 'ltrx_initialized', 'ltrx_dirty', 'ltrx_source',
        'animation_draft', 'animation_initialized', 'animation_dirty', 'animation_source',
        'animation_frame_index', 'animation_led_index', 'selected_mode_id',
        'selected_kind', 'preview_kind', 'selected_preset', 'advanced_file',
    )
    """Holds separate device snapshot, standard/custom drafts and local files."""
    def __init__(self):
        self.snapshot = None
        self.snapshot_fresh = False
        self.draft_key = None
        self.profile_drafts = {}
        self.previous_draft_key = None
        self.draft = default_draft()
        self.draft_initialized = False
        self.draft_dirty = False
        self.draft_source = 'Новый черновик'
        self.preset_file = None
        self.selected_preset = None
        self.frame_index = 0

        self.ltc_draft = codec.default_config()
        self.ltc_initialized = False
        self.ltc_dirty = False
        self.ltc_source = 'Новый черновик LTCF'
        self.ltrx_draft = codec.default_reactions()
        self.ltrx_initialized = False
        self.ltrx_dirty = False
        self.ltrx_source = 'Новый черновик LTRX'
        self.animation_draft = codec.default_animation()
        self.animation_initialized = False
        self.animation_dirty = False
        self.animation_source = 'Новый черновик LANT'
        self.animation_frame_index = 0
        self.animation_led_index = 0

        self.originals = {}
        self.selected_mode_id = 'stock_flow'
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        self.advanced_file = ''
        self.saved_presets = {}

    # -- snapshot ---------------------------------------------------------
    def _draft_bundle(self):
        return {name: getattr(self, name) for name in self._DRAFT_FIELDS}

    def _restore_bundle(self, bundle):
        for name in self._DRAFT_FIELDS:
            setattr(self, name, bundle[name])

    def invalidate_snapshot(self):
        """Retain the historical snapshot/drafts, but block all writes."""
        self.snapshot_fresh = False

    def previous_draft_label(self):
        if not self.snapshot_fresh or self.previous_draft_key is None:
            return ''
        if self.previous_draft_key == self.draft_key:
            return ''
        # Explicit cross-slot copy only on the same endpoint and firmware.
        if self.draft_key is None or self.previous_draft_key[:-1] != self.draft_key[:-1]:
            return ''
        return str(self.previous_draft_key[-1] + 1)

    def copy_previous_profile_draft(self):
        if not self.previous_draft_label():
            raise UserError('Нет черновика другого профиля этого устройства.')
        bundle = self.profile_drafts[self.previous_draft_key].copy()
        # Only dirty layers are deliberately copied; untouched records stay in
        # the destination profile. No device I/O happens at this stage.
        for prefix, fields in (
            ('draft', ('draft', 'draft_initialized', 'draft_dirty', 'draft_source', 'frame_index')),
            ('ltc', ('ltc_draft', 'ltc_initialized', 'ltc_dirty', 'ltc_source')),
            ('ltrx', ('ltrx_draft', 'ltrx_initialized', 'ltrx_dirty', 'ltrx_source')),
            ('animation', ('animation_draft', 'animation_initialized', 'animation_dirty',
                           'animation_source', 'animation_frame_index', 'animation_led_index'))):
            flag = 'draft_dirty' if prefix == 'draft' else prefix + '_dirty'
            if bundle[flag]:
                for name in fields:
                    setattr(self, name, bundle[name])
        self.selected_kind = bundle['selected_kind']
        self.preview_kind = bundle['preview_kind']
        # Do not implicitly apply a paired preset from a different profile.
        self.selected_mode_id = ''

    def apply_snapshot(self, snapshot):
        """Refresh clean records; dirty drafts stay bound to the exact profile."""
        key = snapshot_key(snapshot)
        if key is not None:
            self.originals.setdefault(key, snapshot)
        if self.draft_key is not None and key != self.draft_key:
            old = self._draft_bundle()
            if any(old[name] for name in ('draft_dirty', 'ltc_dirty', 'ltrx_dirty', 'animation_dirty')):
                self.profile_drafts[self.draft_key] = old
                self.previous_draft_key = self.draft_key
            else:
                self.profile_drafts.pop(self.draft_key, None)
            self._restore_bundle(self.profile_drafts.pop(key, AppState()._draft_bundle()))
        self.draft_key = key
        self.snapshot = snapshot
        self.snapshot_fresh = key is not None
        fresh = not any((self.draft_dirty, self.ltc_dirty, self.ltrx_dirty,
                         self.animation_dirty))
        if not self.draft_dirty:
            self.draft = draft_from_snapshot(snapshot)
            self.draft_source = 'Снимок устройства'
            self.draft_dirty = False
            self.draft_initialized = True
            self.frame_index = 0
        caps = getattr(snapshot, 'capabilities', None) if snapshot is not None else None
        if not self.ltc_dirty:
            cap = getattr(caps, 'lighting', None)
            record = cap.record if cap is not None and cap.available else None
            self.ltc_draft = record.config if record is not None else codec.default_config()
            self.ltc_source = 'Снимок устройства' if record is not None else 'Новый черновик LTCF'
            self.ltc_dirty = False
            self.ltc_initialized = True
        if not self.ltrx_dirty:
            cap = getattr(caps, 'reactions', None)
            record = cap.record if cap is not None and cap.available else None
            self.ltrx_draft = record.config if record is not None else codec.default_reactions()
            self.ltrx_source = 'Снимок устройства' if record is not None else 'Новый черновик LTRX'
            self.ltrx_dirty = False
            self.ltrx_initialized = True
        if not self.animation_dirty:
            cap = getattr(caps, 'animation', None)
            record = cap.record if cap is not None and cap.available else None
            self.animation_draft = record.config if record is not None else codec.default_animation()
            self.animation_source = 'Снимок устройства' if record is not None else 'Новый черновик LANT'
            self.animation_dirty = False
            self.animation_initialized = True
            self.animation_frame_index = 0
            self.animation_led_index = 0
        if fresh:
            status = getattr(snapshot, 'lsta', None)
            owner = status.owner_key if status and status.available else None
            self.selected_kind = 'standard'
            for key, attr, kind in (('ltcf', 'lighting', 'ltc'), ('lant', 'animation', 'animation')):
                cap = getattr(caps, attr, None)
                if owner == key and cap and cap.available and cap.record is not None:
                    self.selected_kind = kind
            self.preview_kind = self.selected_kind
            self.selected_mode_id = ''
        return fresh

    def take_snapshot_into_draft(self):
        if self.snapshot is None or self.snapshot.config is None:
            raise UserError('Сначала выполните явное чтение устройства кнопкой «Считать с устройства».')
        self.draft = draft_from_snapshot(self.snapshot)
        self.draft_source = 'Снимок устройства'
        self.draft_dirty = False
        self.draft_initialized = True
        self.frame_index = 0
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'

    def _snapshot_capability_config(self, kind):
        if self.snapshot is None:
            raise UserError('Сначала выполните явное чтение устройства кнопкой «Считать с устройства».')
        caps = getattr(self.snapshot, 'capabilities', None)
        cap = getattr(caps, {'ltc': 'lighting', 'ltrx': 'reactions', 'animation': 'animation'}.get(kind, ''), None)
        if cap is None or not cap.available or cap.record is None:
            label = {'ltc': 'LTCF v2 (kind 8)', 'ltrx': 'LTRX v1 (kind 9)',
                     'animation': 'LANT (kind 10)'}[kind]
            raise UserError(f'Запись {label} недоступна в текущем снимке устройства.')
        return cap.record.config

    def take_snapshot_into_ltc(self):
        config = self._snapshot_capability_config('ltc')
        self.ltc_draft = config
        self.ltc_source = 'Снимок устройства · LTCF'
        self.ltc_dirty = False
        self.ltc_initialized = True
        self.preview_kind = 'ltc'

    def take_snapshot_into_ltrx(self):
        config = self._snapshot_capability_config('ltrx')
        self.ltrx_draft = config
        self.ltrx_source = 'Снимок устройства · LTRX'
        self.ltrx_dirty = False
        self.ltrx_initialized = True
        self.preview_kind = 'ltrx'

    def take_snapshot_into_animation(self):
        config = self._snapshot_capability_config('animation')
        self.animation_draft = config
        self.animation_source = 'Снимок устройства · LANT'
        self.animation_dirty = False
        self.animation_initialized = True
        self.preview_kind = 'animation'

    def original_preset1_snapshot(self):
        key = snapshot_key(self.snapshot)
        if not self.snapshot_fresh or key is None or key[-1] != 0:
            return None
        return self.originals.get(key)

    def restore_original_preset1(self):
        original = self.original_preset1_snapshot()
        if original is None or original.config is None:
            raise UserError('Откат профиля 1 доступен только на этом устройстве при активном профиле 1 и свежем снимке.')
        self.draft = draft_from_snapshot(original)
        self.draft_source = 'Исходный снимок · профиль 1'
        self.draft_dirty = True
        self.draft_initialized = True
        self.frame_index = 0
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'

    # -- local preset files ----------------------------------------------
    def load_preset_file(self, path):
        catalog = load_preset_file(path)
        self.preset_file = catalog
        self.selected_preset = catalog.names[0] if catalog.names else None
        return catalog

    def load_preset(self, name=None):
        if self.preset_file is None:
            raise UserError('Файл локальных пресетов ещё не загружен.')
        name = self.selected_preset if name is None else name
        if name not in self.preset_file.presets:
            raise UserError('Пресет не найден в загруженном файле.')
        preset = self.preset_file.presets[name]
        self.draft = draft_from_preset(preset)
        self.draft_source = f'Пресет «{name}» · {Path(self.preset_file.path).name}'
        self.draft_dirty = True
        self.draft_initialized = True
        self.frame_index = 0
        self.selected_preset = name
        self.selected_mode_id = f'local:{name}'
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return preset

    def save_current_preset(self, path, name):
        if not isinstance(name, str) or not name.strip():
            raise UserError('Укажите имя пресета.')
        preset = self.draft.to_preset(name.strip())
        catalog = upsert_preset_file(path, preset.name, preset)
        self.preset_file = catalog
        self.selected_preset = preset.name
        return preset

    def save_advanced_file(self, path):
        if not path:
            raise UserError('Укажите путь для сохранения расширенного черновика.')
        try:
            saved = advanced_store.save_advanced_file(
                path, standard=self.draft, ltc=self.ltc_draft,
                ltrx=self.ltrx_draft, animation=self.animation_draft)
        except advanced_store.AdvancedStoreError as error:
            raise UserError(str(error)) from error
        self.advanced_file = str(saved)
        return saved

    def load_advanced_file(self, path):
        if not path:
            raise UserError('Укажите путь к файлу расширенного черновика.')
        try:
            bundle = advanced_store.load_advanced_file(path)
        except advanced_store.AdvancedStoreError as error:
            raise UserError(str(error)) from error
        self._use_bundle(bundle, Path(path).name)
        self.advanced_file = str(Path(path).expanduser())
        return bundle

    def _use_bundle(self, bundle, name):
        if bundle.standard is not None:
            self.draft = draft_from_preset(bundle.standard)
            self.draft_source = f'Локальный файл · {name}'
            self.draft_dirty = True
            self.draft_initialized = True
            self.selected_kind = 'standard'
        if bundle.ltc is not None:
            self.ltc_draft = bundle.ltc
            self.ltc_source = f'Локальный файл · {name} · LTCF'
            self.ltc_dirty = True
            self.ltc_initialized = True
        if bundle.ltrx is not None:
            self.ltrx_draft = bundle.ltrx
            self.ltrx_source = f'Локальный файл · {name} · LTRX'
            self.ltrx_dirty = True
            self.ltrx_initialized = True
        if bundle.animation is not None:
            self.animation_draft = bundle.animation
            self.animation_source = f'Локальный файл · {name} · LANT'
            self.animation_dirty = True
            self.animation_initialized = True

    def save_named(self, directory, name, kind, overwrite=False):
        name = name.strip()
        key = advanced_store.preset_key(name)
        if kind not in ('standard', 'ltc', 'ltrx', 'animation'):
            raise UserError('Неизвестный режим подсветки.')
        path = directory / (key + '.json')
        layers = kind in ('ltc', 'ltrx')
        advanced_store.save_advanced_file(
            path, name=name, kind=kind, overwrite=overwrite,
            standard=self.draft if kind == 'standard' else None,
            ltc=self.ltc_draft if layers else None,
            ltrx=self.ltrx_draft if layers and (self.ltrx_initialized or kind == 'ltrx') else None,
            animation=self.animation_draft if kind == 'animation' else None)
        self.saved_presets[key] = advanced_store.load_advanced_file(path)
        self.selected_mode_id = 'saved:' + key
        self.selected_kind = self.preview_kind = kind

    # -- standard draft editing ------------------------------------------
    def _replace_draft(self, **changes):
        self.draft = replace(self.draft, **changes)
        self.draft_dirty = True
        self.draft_initialized = True
        return self.draft

    def set_effect(self, effect):
        if effect not in EFFECT_LABELS:
            raise UserError('Неизвестный эффект подсветки.')
        changes = {'effect': effect}
        if effect == 'gradient' and len(self.draft.colors) < 2:
            changes['colors'] = tuple(self.draft.colors) + ('#5cdaed',)
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(**changes)

    def set_brightness(self, value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise UserError('Яркость должна быть числом 0–100.')
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(brightness=max(0, min(100, int(round(value)))))

    def set_period(self, value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise UserError('Скорость/период должна быть числом 0–255.')
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(period=max(0, min(255, int(round(value)))))

    def set_transition(self, transition):
        if transition not in TRANSITION_LABELS:
            raise UserError('Неизвестный тип перехода.')
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(transition=transition)

    def set_color(self, index, value):
        if not _valid_hex(value):
            raise UserError('Цвет должен быть в формате #rrggbb.')
        colors = list(self.draft.colors)
        if not 0 <= int(index) < len(colors):
            raise UserError('Нет такого цвета палитры.')
        colors[int(index)] = value.lower()
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(colors=tuple(colors))

    def add_color(self):
        if len(self.draft.colors) >= 8:
            raise UserError('Для LGHT v2 доступно не более 8 цветов.')
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(colors=tuple(self.draft.colors) + ('#f0ba68',))

    def remove_color(self):
        minimum = 2 if self.draft.effect == 'gradient' else 1
        if len(self.draft.colors) <= minimum:
            raise UserError('Достигнут минимум цветов для выбранного эффекта.')
        colors = list(self.draft.colors)
        colors.pop()
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(colors=tuple(colors))

    def rotate_colors(self, step):
        colors = list(self.draft.colors)
        if len(colors) > 1:
            step = int(step) % len(colors)
            colors = colors[step:] + colors[:step]
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(colors=tuple(colors))

    def set_frame_index(self, index):
        index = max(0, min(int(index), len(self.draft.frames) - 1))
        self.frame_index = index
        return index

    def set_frame_color(self, frame, channel, value):
        if not _valid_hex(value):
            raise UserError('Цвет должен быть в формате #rrggbb.')
        frames = [list(item) for item in self.draft.frames]
        frame, channel = int(frame), int(channel)
        if not 0 <= frame < len(frames) or not 0 <= channel < 10:
            raise UserError('Нет такого кадра или канала.')
        frames[frame][channel] = value.lower()
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(frames=tuple(tuple(item) for item in frames))

    def fill_frame(self, value):
        if not _valid_hex(value):
            raise UserError('Цвет должен быть в формате #rrggbb.')
        frames = [list(item) for item in self.draft.frames]
        frames[self.frame_index] = [value.lower()] * 10
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(frames=tuple(tuple(item) for item in frames))

    def add_frame_copy(self):
        maximum = 5 if self.draft.transition == 'breathing' else 10
        if len(self.draft.frames) >= maximum:
            raise UserError(f'Для перехода «{TRANSITION_LABELS[self.draft.transition]}» доступно до {maximum} кадров.')
        frames = [list(item) for item in self.draft.frames]
        current = self.frame_index
        frames.insert(current + 1, list(frames[current]))
        self.frame_index = current + 1
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(frames=tuple(tuple(item) for item in frames))

    def delete_frame(self):
        if len(self.draft.frames) <= 1:
            raise UserError('Нельзя удалить единственный кадр.')
        frames = [list(item) for item in self.draft.frames]
        frames.pop(self.frame_index)
        self.frame_index = min(self.frame_index, len(frames) - 1)
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(frames=tuple(tuple(item) for item in frames))

    def move_frame(self, step):
        frames = [list(item) for item in self.draft.frames]
        target = self.frame_index + int(step)
        if not 0 <= target < len(frames):
            return self.draft
        frames[self.frame_index], frames[target] = frames[target], frames[self.frame_index]
        self.frame_index = target
        self.selected_kind = 'standard'
        self.preview_kind = 'standard'
        return self._replace_draft(frames=tuple(tuple(item) for item in frames))

    # -- built-in / ready mode selection ---------------------------------
    def _reset_mix(self):
        # A regular preset owns the whole effect. Keep the hardware snapshot
        # and the original profile untouched for conflict checks and recovery.
        base = codec.default_config()
        self.ltc_draft = replace(base, background=((0, 0, 0),) * 10,
                                 mask=(255,) * 10, dot_brightness=0,
                                 charge=replace(base.charge, mode=codec.CHARGE_OFF))
        self.ltrx_draft = codec.default_reactions()
        self.ltc_dirty = self.ltrx_dirty = True
        self.ltc_initialized = self.ltrx_initialized = True
        self.ltc_source = self.ltrx_source = 'База пресета'

    def select_mode(self, mode_id):
        if isinstance(mode_id, str) and mode_id.startswith('saved:'):
            item = self.saved_presets.get(mode_id[6:])
            if not item:
                raise UserError('Пресет не найден.')
            if item.kind in ("ltc", "ltrx"):
                self._reset_mix()
            self._use_bundle(item, item.name)
            self.selected_kind = self.preview_kind = item.kind
            self.selected_mode_id = mode_id
            self.frame_index = self.animation_led_index = self.animation_frame_index = 0
            return
        if isinstance(mode_id, str) and mode_id.startswith('local:'):
            self.load_preset(mode_id[6:])
            return {'mode_id': mode_id, 'title': mode_id[6:], 'kind': 'standard'}
        meta = modes.builtin_mode(mode_id)
        if meta is None:
            raise UserError('Неизвестный режим подсветки.')
        kind = meta.get('kind', 'standard')
        if kind in ('ltc', 'ltrx'):
            self._reset_mix()
        if kind == 'standard':
            fields = modes.standard_mode_fields(mode_id)
            self.draft = LightingDraft(**fields)
            self.draft_source = f'Режим «{meta["title"]}»'
            self.draft_dirty = True
            self.draft_initialized = True
            self.frame_index = 0
            self.selected_kind = 'standard'
            self.preview_kind = 'standard'
        elif kind == 'ltc':
            self.ltc_draft = modes.ready_ltc_config(mode_id)
            self.ltc_source = f'Режим «{meta["title"]}»'
            self.ltc_dirty = True
            self.ltc_initialized = True
            self.selected_kind = 'ltc'
            self.preview_kind = 'ltc'
        elif kind == 'ltrx':
            self.ltrx_draft = modes.ready_ltrx_config(mode_id)
            self.ltrx_source = f'Режим «{meta["title"]}»'
            self.ltrx_dirty = True
            self.ltrx_initialized = True
            self.selected_kind = 'ltrx'
            self.preview_kind = 'ltrx'
        elif kind == 'animation':
            self.animation_draft = modes.ready_animation_config(mode_id)
            self.animation_source = f'Режим «{meta["title"]}»'
            self.animation_dirty = True
            self.animation_initialized = True
            self.selected_kind = 'animation'
            self.preview_kind = 'animation'
        self.selected_mode_id = mode_id
        return meta

    def set_preview_kind(self, kind):
        if kind not in ('standard', 'ltc', 'ltrx', 'animation'):
            raise UserError('Неизвестный источник предпросмотра.')
        self.preview_kind = kind

    def _quick_target(self):
        if self.selected_kind == 'ltrx' and self.paired_preset():
            return {'color': 'reaction', 'brightness': 'all', 'speed': 'duration'}
        meta = modes.builtin_mode(self.selected_mode_id)
        if meta is not None and 'quick' in meta:
            return meta['quick']
        if self.selected_kind == 'standard':
            if self.draft.effect in ('per_led', 'frames'):
                return {'color': 'frame', 'brightness': 'all', 'speed': 'standard'}
            return {'color': 'palette', 'brightness': 'all', 'speed': 'standard'}
        if self.selected_kind == 'ltc':
            if self.ltc_draft.charge.mode and not self.ltc_draft.dot_brightness:
                return {'color': 'charge', 'brightness': 'all', 'speed': 'refresh'}
            return {'color': 'dot', 'brightness': 'all', 'speed': 'refresh'}
        if self.selected_kind == 'ltrx':
            return {'color': 'reaction', 'brightness': 'reaction', 'speed': 'duration'}
        if self.selected_kind == 'animation':
            return {'color': 'frame', 'brightness': 'all', 'speed': 'standard'}
        return {'color': 'frame', 'brightness': 'standard', 'speed': 'standard'}

    def _active_reaction_slot(self):
        for index, slot in enumerate(self.ltrx_draft.slots):
            if slot.kind != codec.REACTION_OFF:
                return index, slot
        return 0, self.ltrx_draft.slots[0]

    def quick_map(self):
        target = self._quick_target()
        kind = self.selected_kind
        if kind == 'ltc':
            cfg = self.ltc_draft
            if target.get('color') == 'charge':
                color = _rgb_hex(cfg.charge.band_colors[cfg.charge.band_count - 1])
            else:
                color = _rgb_hex(cfg.dot_color)
            brightness = _mask_percent(cfg.mask)
            speed = max(0, min(100, 100 - min(100, cfg.refresh_ms)))
            speed_max = 100
        elif kind == 'ltrx':
            _index, slot = self._active_reaction_slot()
            if slot.kind == codec.REACTION_BATTERY_OVERLAY:
                color = _rgb_hex(self.ltc_draft.charge.band_colors[self.ltc_draft.charge.band_count - 1])
                brightness = self.ltc_draft.charge.brightness
            else:
                color = _rgb_hex(slot.color if any(slot.color) else (255, 48, 72))
                brightness = slot.brightness if slot.kind != codec.REACTION_OFF else 100
            if self.paired_preset():
                brightness = _mask_percent(self.ltc_draft.mask)
            duration = slot.duration_ms if slot.duration_ms else 500
            speed = max(0, min(100, round((duration - 100) / 19)))
            speed_max = 100
        elif kind == 'animation':
            cfg = self.animation_draft
            frame = cfg.frames[min(self.animation_frame_index, len(cfg.frames) - 1)]
            color = _rgb_hex(frame[min(self.animation_led_index, 9)])
            brightness = _mask_percent(cfg.mask)
            speed = max(0, min(100, (10 - cfg.interval) * 10))
            speed_max = 100
        else:
            draft = self.draft
            if self.draft.effect in ('per_led', 'frames'):
                frame = draft.current_frame(self.frame_index)
                color = frame[0]
            else:
                color = draft.colors[0] if draft.colors else '#9d83ff'
            brightness = draft.brightness
            speed = draft.period
            speed_max = 255
        return {'kind': kind, 'color': color, 'brightness': int(brightness),
                'speed': int(speed), 'speedMax': int(speed_max),
                'colorTarget': target.get('color', 'palette'),
                'brightnessTarget': target.get('brightness', 'standard'),
                'speedTarget': target.get('speed', 'standard')}

    def set_quick_color(self, value):
        if not _valid_hex(value):
            raise UserError('Цвет должен быть в формате #rrggbb.')
        target = self._quick_target().get('color', 'palette')
        if self.selected_kind == 'ltc':
            cfg = self.ltc_draft
            if target == 'charge':
                rgb = _hex_rgb(value)
                band_colors = ((tuple(rgb),) * cfg.charge.band_count +
                               cfg.charge.band_colors[cfg.charge.band_count:])
                charge = replace(cfg.charge, band_colors=band_colors)
                self._set_ltc(replace(cfg, charge=charge), preview=False)
            else:
                self._set_ltc(replace(cfg, dot_color=_hex_rgb(value)), preview=False)
            self.preview_kind = 'ltc'
            return self.ltc_draft
        if self.selected_kind == 'ltrx':
            index, slot = self._active_reaction_slot()
            if slot.kind == codec.REACTION_BATTERY_OVERLAY:
                cfg = self.ltc_draft
                rgb = _hex_rgb(value)
                band_colors = ((tuple(rgb),) * cfg.charge.band_count +
                               cfg.charge.band_colors[cfg.charge.band_count:])
                self._set_ltc(replace(cfg, charge=replace(
                    cfg.charge, band_colors=band_colors)), preview=False)
                self.preview_kind = 'ltrx'
                return self.ltrx_draft
            slots = list(self.ltrx_draft.slots)
            if slot.kind in codec.REACTION_ANALOG_KINDS:
                slots[index] = replace(slot, color=_hex_rgb(value),
                                       brightness=slot.brightness or 100)
            else:
                slots[index] = replace(slot, color=_hex_rgb(value),
                                       brightness=slot.brightness or 100,
                                       duration_ms=slot.duration_ms or 500)
            self._set_ltrx(codec.LightingReactionsConfig(slots=tuple(slots)), preview=False)
            self.preview_kind = 'ltrx'
            return self.ltrx_draft
        if self.selected_kind == 'animation':
            cfg = self.animation_draft
            frames = [list(frame) for frame in cfg.frames]
            frames[self.animation_frame_index][self.animation_led_index] = _hex_rgb(value)
            self._set_animation(replace(cfg, frames=tuple(tuple(f) for f in frames)), preview=False)
            self.preview_kind = 'animation'
            return self.animation_draft
        if self.draft.effect in ('per_led', 'frames'):
            self.preview_kind = 'standard'
            return self.set_frame_color(self.frame_index, 0, value)
        self.preview_kind = 'standard'
        return self.set_color(0, value)

    def set_quick_brightness(self, value):
        value = max(0, min(100, _int_value(value, 'Яркость')))
        if self.selected_kind == 'ltc' or (self.selected_kind == 'ltrx' and self.paired_preset()):
            # LTCF has no top-level brightness byte: its per-channel mask scales
            # the whole composed frame (background, dot, charge, reactions).
            mask = (_percent_to_mask(value),) * 10
            self._set_ltc(replace(self.ltc_draft, mask=mask), preview=False)
            self.preview_kind = self.selected_kind
            return self.ltc_draft
        if self.selected_kind == 'ltrx':
            index, slot = self._active_reaction_slot()
            if slot.kind == codec.REACTION_BATTERY_OVERLAY:
                cfg = self.ltc_draft
                self._set_ltc(replace(cfg, charge=replace(
                    cfg.charge, brightness=value)), preview=False)
                self.preview_kind = 'ltrx'
                return self.ltrx_draft
            slots = list(self.ltrx_draft.slots)
            if slot.kind == codec.REACTION_OFF:
                slots[index] = replace(slot, kind=codec.REACTION_SWITCH,
                                       button_mask=slot.button_mask or (1 << 4),
                                       color=slot.color if any(slot.color) else (255, 48, 72),
                                       brightness=value,
                                       duration_ms=slot.duration_ms or 500)
            elif slot.kind in codec.REACTION_ANALOG_KINDS:
                slots[index] = replace(slot, brightness=value, duration_ms=0)
            else:
                slots[index] = replace(slot, brightness=value)
            self._set_ltrx(codec.LightingReactionsConfig(slots=tuple(slots)), preview=False)
            self.preview_kind = 'ltrx'
            return self.ltrx_draft
        if self.selected_kind == 'animation':
            mask = (_percent_to_mask(value),) * 10
            self._set_animation(replace(self.animation_draft, mask=mask), preview=False)
            self.preview_kind = 'animation'
            return self.animation_draft
        self.preview_kind = 'standard'
        return self.set_brightness(value)

    def set_quick_speed(self, value):
        value = max(0, min(100, _int_value(value, 'Скорость')))
        target = self._quick_target().get('speed', 'standard')
        if self.selected_kind == 'ltc':
            cfg = self.ltc_draft
            refresh = max(1, 100 - value)
            self._set_ltc(replace(cfg, refresh_ms=refresh), preview=False)
            self.preview_kind = 'ltc'
            return self.ltc_draft
        if self.selected_kind == 'ltrx':
            index, slot = self._active_reaction_slot()
            if slot.kind in codec.REACTION_ANALOG_KINDS:
                self.preview_kind = 'ltrx'
                return self.ltrx_draft
            slots = list(self.ltrx_draft.slots)
            if slot.kind == codec.REACTION_OFF:
                slots[index] = replace(slot, kind=codec.REACTION_SWITCH,
                                       button_mask=slot.button_mask or (1 << 4),
                                       color=slot.color if any(slot.color) else (255, 48, 72),
                                       brightness=slot.brightness or 100,
                                       duration_ms=max(1, 100 + value * 19))
            else:
                slots[index] = replace(slot, duration_ms=max(1, 100 + value * 19))
            self._set_ltrx(codec.LightingReactionsConfig(slots=tuple(slots)), preview=False)
            self.preview_kind = 'ltrx'
            return self.ltrx_draft
        if self.selected_kind == 'animation':
            cfg = self.animation_draft
            interval = max(1, 10 - value // 10)
            self._set_animation(replace(cfg, interval=interval), preview=False)
            self.preview_kind = 'animation'
            return self.animation_draft
        self.preview_kind = 'standard'
        return self.set_period(value)

    # -- LTCF advanced editing -------------------------------------------
    def _set_ltc(self, config, *, source=None, preview=True):
        try:
            checked = config.validate()
        except codec.LightingCodecError as error:
            raise UserError(f'Параметры LTCF: {error}') from error
        self.ltc_draft = checked
        self.ltc_dirty = True
        self.ltc_initialized = True
        if source is not None:
            self.ltc_source = source
        if preview:
            self.preview_kind = 'ltc'
        return self.ltc_draft

    def set_ltc_background(self, index, value):
        cfg = self.ltc_draft
        background = list(cfg.background)
        if not 0 <= int(index) < 10:
            raise UserError('Нет такого канала фона (0–9).')
        background[int(index)] = _hex_rgb(value)
        return self._set_ltc(replace(cfg, background=tuple(background)))

    def set_ltc_dot_color(self, value):
        return self._set_ltc(replace(self.ltc_draft, dot_color=_hex_rgb(value)))

    def set_ltc_dot_brightness(self, value):
        value = _int_value(value, 'Яркость точки')
        return self._set_ltc(replace(self.ltc_draft, dot_brightness=value))

    def set_ltc_mask(self, index, value):
        value = _int_value(value, 'Маска')
        mask = list(self.ltc_draft.mask)
        if not 0 <= int(index) < 10:
            raise UserError('Нет такого канала маски (0–9).')
        mask[int(index)] = value
        return self._set_ltc(replace(self.ltc_draft, mask=tuple(mask)))

    def set_ltc_mask_all(self, value):
        value = _int_value(value, 'Маска')
        if not 0 <= value <= 255:
            raise UserError('Маска должна быть в диапазоне 0–255.')
        return self._set_ltc(replace(self.ltc_draft, mask=(value,) * 10))

    def set_ltc_brightness_all(self, value):
        return self.set_ltc_mask_all(_percent_to_mask(_int_value(value, 'Яркость')))

    def set_ltc_scalar(self, key, value):
        fields = {
            'axis': 'axis', 'direction': 'direction', 'center_counts': 'center_counts',
            'range_counts': 'range_counts', 'smoothing_ms': 'smoothing_ms',
            'width_q8': 'width_q8', 'tail_q8': 'tail_q8', 'refresh_ms': 'refresh_ms',
        }
        if key not in fields:
            raise UserError('Неизвестный параметр LTCF.')
        value = _int_value(value, key)
        return self._set_ltc(replace(self.ltc_draft, **{fields[key]: value}))

    def set_ltc_charge(self, key, value):
        fields = {
            'mode': 'mode', 'layout': 'layout', 'event_duration_ms': 'event_duration_ms',
            'brightness': 'brightness', 'empty_mv': 'empty_mv', 'full_mv': 'full_mv',
            'direction': 'direction', 'band_count': 'band_count',
        }
        if key not in fields:
            raise UserError('Неизвестный параметр заряда.')
        value = _int_value(value, key)
        old = self.ltc_draft.charge
        changes = {fields[key]: value}
        if key == 'band_count' and value > old.band_count:
            band_mv = list(old.band_mv)
            for index in range(old.band_count, value):
                previous = band_mv[index - 1]
                target = min(65535, max(previous + 1, min(old.full_mv, 65535)))
                band_mv[index] = target
            changes['band_mv'] = tuple(band_mv)
        charge = replace(old, **changes)
        return self._set_ltc(replace(self.ltc_draft, charge=charge))

    def set_ltc_band_mv(self, index, value):
        index = _int_value(index, 'Порог заряда')
        value = _int_value(value, 'Напряжение порога')
        if not 0 <= index < codec.CHARGE_BANDS:
            raise UserError('Нет такого порога заряда.')
        band_mv = list(self.ltc_draft.charge.band_mv)
        band_mv[index] = value
        charge = replace(self.ltc_draft.charge, band_mv=tuple(band_mv))
        return self._set_ltc(replace(self.ltc_draft, charge=charge))

    def set_charge_palette(self, color=None):
        charge = self.ltc_draft.charge
        n = charge.band_count
        active = modes.charge_palette(n) if color is None else (_hex_rgb(color),) * n
        updated = replace(charge, band_colors=active + charge.band_colors[n:])
        return self._set_ltc(replace(self.ltc_draft, charge=updated), preview=False)

    def set_ltc_band_color(self, index, value):
        if not 0 <= int(index) < codec.CHARGE_BANDS:
            raise UserError('Нет такого цвета заряда.')
        colors = list(self.ltc_draft.charge.band_colors)
        colors[int(index)] = _hex_rgb(value)
        charge = replace(self.ltc_draft.charge, band_colors=tuple(colors))
        return self._set_ltc(replace(self.ltc_draft, charge=charge))

    def set_ltc_charge_has_background(self, enabled):
        charge = replace(self.ltc_draft.charge, has_background=bool(enabled))
        return self._set_ltc(replace(self.ltc_draft, charge=charge))

    def set_ltc_charge_background(self, index, value):
        if not 0 <= int(index) < 10:
            raise UserError('Нет такого канала фона заряда (0–9).')
        background = list(self.ltc_draft.charge.background)
        background[int(index)] = _hex_rgb(value)
        charge = replace(self.ltc_draft.charge, background=tuple(background))
        return self._set_ltc(replace(self.ltc_draft, charge=charge))

    def ltc_static_only(self):
        cfg = self.ltc_draft
        charge = replace(cfg.charge, mode=codec.CHARGE_OFF)
        return self._set_ltc(replace(cfg, dot_brightness=0, charge=charge))

    def reset_ltc(self):
        return self._set_ltc(codec.default_config(), source='Сброс LTCF по умолчанию')

    def apply_ltc_mini_preset(self, name):
        cfg = self.ltc_draft
        if name == 'cyan_blue':
            updated = replace(
                cfg, background=((0, 255, 255),) * 10,
                dot_color=(0, 0, 255), dot_brightness=100,
                mask=(255,) * 10)
            return self._set_ltc(updated, source='Мини-пресет · фон 00ffff / точка 0000ff')
        if name == 'new_charge':
            charge = replace(
                cfg.charge, mode=codec.CHARGE_BACKGROUND,
                layout=codec.CHARGE_CENTER, direction=1)
            updated = replace(cfg, charge=charge)
            return self._set_ltc(updated, source='Мини-пресет · новый заряд mode 4 / layout 2')
        if name == 'new_charge_reverse':
            charge = replace(
                cfg.charge, mode=codec.CHARGE_BACKGROUND,
                layout=codec.CHARGE_CENTER, direction=-1)
            updated = replace(cfg, charge=charge)
            return self._set_ltc(updated, source='Мини-пресет · новый заряд края→центр')
        raise UserError('Неизвестный мини-пресет LTCF.')

    # -- LTRX advanced editing -------------------------------------------
    def _set_ltrx(self, config, *, source=None, preview=True):
        try:
            checked = config.validate()
        except codec.LightingCodecError as error:
            raise UserError(f'Параметры LTRX: {error}') from error
        self.ltrx_draft = checked
        self.ltrx_dirty = True
        self.ltrx_initialized = True
        if source is not None:
            self.ltrx_source = source
        if preview:
            self.preview_kind = 'ltrx'
        return self.ltrx_draft

    def _replace_slot(self, slot_index, slot, *, preview=True):
        slot_index = _int_value(slot_index, 'Слот')
        if not 0 <= slot_index < codec.REACTION_SLOTS:
            raise UserError('Нет такого слота реакции (1–8).')
        slots = list(self.ltrx_draft.slots)
        slots[slot_index] = slot
        return self._set_ltrx(codec.LightingReactionsConfig(slots=tuple(slots)),
                              preview=preview)

    def set_reaction_kind(self, slot_index, kind):
        kind = _int_value(kind, 'Тип реакции')
        if kind not in REACTION_KIND_LABELS:
            raise UserError('Неизвестный тип реакции.')
        _i, slot = int(slot_index), self.ltrx_draft.slots[int(slot_index)] if 0 <= int(slot_index) < codec.REACTION_SLOTS else None
        if slot is None:
            raise UserError('Нет такого слота реакции (1–8).')
        if kind == codec.REACTION_OFF:
            new_slot = codec.ReactionSlot()
        elif kind in codec.REACTION_ANALOG_KINDS:
            mask = slot.button_mask & codec.REACTION_ANALOG_MASK
            if not mask:
                mask = 1 << 12
            new_slot = replace(
                slot, kind=kind, button_mask=mask,
                color=slot.color if any(slot.color) else (0, 217, 255),
                brightness=slot.brightness if slot.brightness else 100,
                duration_ms=0)
        elif kind == codec.REACTION_BATTERY_OVERLAY:
            new_slot = replace(
                slot, kind=kind,
                button_mask=(slot.button_mask or
                             codec.REACTION_BATTERY_OVERLAY_DEFAULT_BUTTON),
                color=slot.color if any(slot.color) else (255, 255, 255),
                brightness=slot.brightness if slot.brightness else 100,
                duration_ms=(slot.duration_ms or
                             codec.REACTION_BATTERY_OVERLAY_DEFAULT_DURATION))
        else:
            new_slot = replace(
                slot, kind=kind,
                button_mask=slot.button_mask or (1 << 4),
                color=slot.color if any(slot.color) else (255, 48, 72),
                brightness=slot.brightness if slot.brightness else 100,
                duration_ms=slot.duration_ms if slot.duration_ms else 500)
        return self._replace_slot(slot_index, new_slot)

    def toggle_reaction_button(self, slot_index, bit):
        slot_index, bit = _int_value(slot_index, 'Слот'), _int_value(bit, 'Кнопка')
        if not 0 <= slot_index < codec.REACTION_SLOTS or not 0 <= bit < 32:
            raise UserError('Нет такой кнопки или слота реакции.')
        slot = self.ltrx_draft.slots[slot_index]
        if slot.kind in codec.REACTION_ANALOG_KINDS and bit not in (12, 13):
            raise UserError('Для аналоговых триггеров доступны только LT и RT.')
        mask = slot.button_mask ^ (1 << bit)
        if slot.kind != codec.REACTION_OFF and mask == 0:
            raise UserError('Активная реакция должна иметь хотя бы одну кнопку. Выберите «Выключена» или оставьте кнопку.')
        return self._replace_slot(slot_index, replace(slot, button_mask=mask))

    def set_reaction_color(self, slot_index, value):
        slot_index = _int_value(slot_index, 'Слот')
        if not 0 <= slot_index < codec.REACTION_SLOTS:
            raise UserError('Нет такого слота реакции (1–8).')
        return self._replace_slot(slot_index,
                                  replace(self.ltrx_draft.slots[slot_index],
                                          color=_hex_rgb(value)))

    def set_reaction_brightness(self, slot_index, value):
        slot_index = _int_value(slot_index, 'Слот')
        if not 0 <= slot_index < codec.REACTION_SLOTS:
            raise UserError('Нет такого слота реакции (1–8).')
        return self._replace_slot(slot_index,
                                  replace(self.ltrx_draft.slots[slot_index],
                                          brightness=_int_value(value, 'Яркость реакции')))

    def set_reaction_duration(self, slot_index, value):
        slot_index = _int_value(slot_index, 'Слот')
        if not 0 <= slot_index < codec.REACTION_SLOTS:
            raise UserError('Нет такого слота реакции (1–8).')
        return self._replace_slot(slot_index,
                                  replace(self.ltrx_draft.slots[slot_index],
                                          duration_ms=_int_value(value, 'Длительность реакции')))

    def clear_reaction_slot(self, slot_index):
        return self._replace_slot(slot_index, codec.ReactionSlot())

    def reaction_example(self, slot_index=0):
        return self._replace_slot(
            slot_index, codec.ReactionSlot(codec.REACTION_SWITCH, 1 << 4,
                                           (255, 48, 72), 100, 550))

    def reset_ltrx(self):
        return self._set_ltrx(codec.default_reactions(), source='Сброс LTRX по умолчанию')

    # -- LANT Animation advanced editing ---------------------------------
    def _set_animation(self, config, *, source=None, preview=True):
        try:
            checked = config.validate()
        except codec.LightingCodecError as error:
            raise UserError(f'Параметры LANT: {error}') from error
        self.animation_draft = checked
        self.animation_dirty = True
        self.animation_initialized = True
        self.animation_frame_index = min(self.animation_frame_index, len(checked.frames) - 1)
        if source is not None:
            self.animation_source = source
        if preview:
            self.preview_kind = 'animation'
        return self.animation_draft

    def select_animation_cell(self, frame, led):
        cfg = self.animation_draft
        self.animation_frame_index = max(0, min(int(frame), len(cfg.frames) - 1))
        self.animation_led_index = max(0, min(int(led), 9))

    def set_animation_color(self, frame, led, value):
        frame, led = _int_value(frame, 'Кадр'), _int_value(led, 'LED')
        frames = [list(item) for item in self.animation_draft.frames]
        if not 0 <= frame < len(frames) or not 0 <= led < 10:
            raise UserError('Нет такого кадра или LED в матрице LANT.')
        frames[frame][led] = _hex_rgb(value)
        return self._set_animation(replace(self.animation_draft,
                                           frames=tuple(tuple(f) for f in frames)))

    def set_animation_interval(self, value):
        return self._set_animation(replace(self.animation_draft,
                                           interval=_int_value(value, 'Интервал')))

    def set_animation_mask(self, index, value):
        index, value = _int_value(index, 'LED'), _int_value(value, 'Маска')
        if not 0 <= index < 10:
            raise UserError('Нет такого LED маски (0–9).')
        mask = list(self.animation_draft.mask)
        mask[index] = value
        return self._set_animation(replace(self.animation_draft, mask=tuple(mask)))

    def set_animation_mask_all(self, value):
        value = _int_value(value, 'Маска')
        if not 0 <= value <= 255:
            raise UserError('Маска должна быть в диапазоне 0–255.')
        return self._set_animation(replace(self.animation_draft, mask=(value,) * 10))

    def set_animation_brightness_all(self, value):
        return self.set_animation_mask_all(_percent_to_mask(_int_value(value, 'Яркость')))

    def add_animation_frame(self):
        cfg = self.animation_draft
        if len(cfg.frames) >= codec.ANIMATION_FRAMES:
            raise UserError('В записи LANT доступно не более 10 кадров.')
        frames = [list(frame) for frame in cfg.frames]
        current = min(self.animation_frame_index, len(frames) - 1)
        frames.insert(current + 1, list(frames[current]))
        self.animation_frame_index = current + 1
        return self._set_animation(replace(cfg, frames=tuple(tuple(f) for f in frames)))

    def delete_animation_frame(self):
        cfg = self.animation_draft
        if len(cfg.frames) <= 1:
            raise UserError('Нельзя удалить единственный кадр LANT.')
        frames = [list(frame) for frame in cfg.frames]
        current = min(self.animation_frame_index, len(frames) - 1)
        frames.pop(current)
        self.animation_frame_index = min(current, len(frames) - 1)
        return self._set_animation(replace(cfg, frames=tuple(tuple(f) for f in frames)))

    def fill_animation_frame(self, value):
        cfg = self.animation_draft
        rgb = _hex_rgb(value)
        frames = [list(frame) for frame in cfg.frames]
        current = min(self.animation_frame_index, len(frames) - 1)
        frames[current] = [rgb] * 10
        return self._set_animation(replace(cfg, frames=tuple(tuple(f) for f in frames)))

    def reset_animation(self):
        return self._set_animation(codec.default_animation(),
                                   source='Сброс LANT по умолчанию')

    # -- detailed setup bridge from Presets ------------------------------
    def detail_step_for_selection(self):
        """Resolve the editor section without converting or replacing drafts."""
        if self.selected_kind == 'ltc':
            if self._quick_target().get('color') == 'charge':
                return 3
            if self.ltc_draft.dot_brightness:
                return 2
            return 1
        if self.selected_kind == 'standard':
            return 6 if self.draft.effect in ('per_led', 'frames') else 1
        return {'ltrx': 4, 'animation': 5}[self.selected_kind]

    def prepare_advanced_for_selection(self):
        if self.selected_kind == 'ltc':
            self.preview_kind = 'ltc'
            return 1
        if self.selected_kind == 'ltrx':
            self.preview_kind = 'ltrx'
            return 4
        if self.selected_kind == 'animation':
            self.preview_kind = 'animation'
            return 5
        if self.draft.effect == 'per_led':
            frame = self.draft.current_frame(self.frame_index)
            background = tuple(_hex_rgb(color) for color in frame)
            base = self.ltc_draft
            new = replace(
                base, background=background, dot_brightness=0,
                mask=(_percent_to_mask(self.draft.brightness),) * 10,
                charge=replace(base.charge, mode=codec.CHARGE_OFF))
            self._set_ltc(new, source='Из черновика · статика по каналам')
            self.preview_kind = 'ltc'
            return 1
        if self.draft.effect == 'frames':
            speed = max(0, min(100, self.draft.period))
            interval = max(1, 10 - speed // 10)
            try:
                config = codec.animation_from_frames(
                    [list(frame) for frame in self.draft.frames],
                    100, interval, self.draft.transition)
                config = replace(
                    config,
                    mask=(_percent_to_mask(self.draft.brightness),) * 10).validate()
            except codec.LightingCodecError as error:
                raise UserError(f'Не удалось перенести кадры в LANT: {error}') from error
            self.animation_draft = config
            self.animation_source = 'Из черновика · 10 кадров'
            self.animation_dirty = True
            self.animation_initialized = True
            self.animation_frame_index = 0
            self.animation_led_index = 0
            self.preview_kind = 'animation'
            return 5
        self.preview_kind = 'standard'
        return 0

    # -- apply helpers ----------------------------------------------------
    def _capability_available(self, kind):
        if self.snapshot is None:
            return False
        cap_name = {'ltc': 'lighting', 'ltrx': 'reactions', 'animation': 'animation'}.get(kind)
        if not cap_name:
            return False
        cap = getattr(self.snapshot.capabilities, cap_name, None)
        return bool(cap is not None and cap.available and cap.record is not None)

    def can_apply_for(self, kind):
        if not self.snapshot_fresh or self.draft_key != snapshot_key(self.snapshot):
            return False
        if kind == 'standard':
            if self.snapshot is None or self.snapshot.config is None or not self.draft_dirty:
                return False
            if getattr(self.snapshot.config, 'format', None) == 'gpa6':
                if self.draft.effect == 'per_led':
                    return (self._capability_available('ltc') and
                            supports_layer(self.snapshot))
                if self.draft.effect == 'frames':
                    return (self._capability_available('animation') and
                            supports_layer(self.snapshot))
            return True
        if kind == 'ltc':
            return (self._capability_available('ltc') and self.ltc_dirty and
                    supports_layer(self.snapshot, self.ltc_draft))
        if kind == 'ltrx':
            return (self._capability_available('ltrx') and self.ltrx_dirty and
                    supports_layer(self.snapshot, self.ltrx_draft))
        if kind == 'animation':
            return (self._capability_available('animation') and self.animation_dirty and
                    supports_layer(self.snapshot))
        return False

    def paired_preset(self):
        if not self.selected_mode_id:
            return False
        return (self.selected_kind in ('ltc', 'ltrx') or
                (self.selected_kind == 'standard' and self.draft.effect == 'per_led'
                 and getattr(getattr(self.snapshot, 'config', None), 'format', '') == 'gpa6'))

    def can_apply_selected(self):
        if not self.snapshot_fresh:
            return False
        if self.paired_preset():
            if not (self._capability_available('ltc') and self._capability_available('ltrx')
                    and supports_layer(self.snapshot, self.ltc_draft)
                    and supports_layer(self.snapshot, self.ltrx_draft)):
                return False
            if self.selected_kind in ('ltc', 'ltrx'):
                return self.ltc_dirty or self.ltrx_dirty
        return self.can_apply_for(self.selected_kind)

    def paired_targets(self):
        if not self.paired_preset() or not self.can_apply_selected():
            raise UserError('Сначала считайте базовую подсветку и реакции.')
        if self.selected_kind == 'standard':
            base = self.build_target_for('standard')
            reactions = codec.default_reactions()
        else:
            base = build_ltc_target(self.snapshot, self.ltc_draft)
            reactions = self.ltrx_draft
        return base, build_ltrx_target(self.snapshot, reactions)

    def build_target_for(self, kind):
        if not self.snapshot_fresh or self.draft_key != snapshot_key(self.snapshot):
            raise UserError('Снимок устарел. Считайте устройство перед записью.')
        if kind == 'standard':
            return build_target(self.snapshot, self.draft, self.frame_index)
        if self.snapshot is None:
            raise UserError('Сначала выполните явное чтение подсветки с устройства.')
        if kind == 'ltc':
            return build_ltc_target(self.snapshot, self.ltc_draft)
        if kind == 'ltrx':
            return build_ltrx_target(self.snapshot, self.ltrx_draft)
        if kind == 'animation':
            return build_animation_target(self.snapshot, self.animation_draft)
        raise UserError('Неизвестная группа применения.')

    # -- derived helpers --------------------------------------------------
    def can_apply(self):
        return (self.snapshot_fresh and self.snapshot is not None and self.snapshot.config is not None
                and self.draft_dirty)

    def build_target(self):
        return self.build_target_for('standard')


# ---------------------------------------------------------------------------
# Snapshot capability view (A3 kind 4/5/8/9/10/11)
# ---------------------------------------------------------------------------

def _capability_for(snapshot, kind):
    caps = getattr(snapshot, 'capabilities', None)
    if caps is None:
        return None
    if kind == 8:
        return getattr(caps, 'lighting', None)
    if kind == 9:
        return getattr(caps, 'reactions', None)
    if kind == 10:
        return getattr(caps, 'animation', None)
    return None


def _capability_detail(kind, cap):
    if cap is None or not cap.available or cap.record is None:
        return ''
    try:
        if kind == 8:
            cfg = cap.record.config
            bg = sum(1 for color in cfg.background if any(color))
            return (f'LTCF v2: фон {bg}/10 каналов, точка {cfg.dot_brightness}%, '
                    f'заряд {cfg.charge.mode}')
        if kind == 9:
            active = sum(1 for slot in cap.record.config.slots if slot.kind != 0)
            return f'LTRX v1: активных слотов {active} из 8 (активирует LTCF)'
        if kind == 10:
            return f'LANT: кадров {len(cap.record.config.frames)} из 10 (отдельный режим)'
    except Exception:
        return ''
    return ''


def capability_rows(snapshot):
    rows = []
    for kind in A3_KINDS:
        meta = KIND_META[kind]
        row = {
            'kind': kind,
            'title': meta['title'],
            'expected': meta['expected'],
            'note': meta['note'],
            'state': 'unknown',
            'stateLabel': 'Не опрошено',
            'slot': '—',
            'length': '—',
            'crc': '—',
            'status': '—',
            'detail': '',
        }
        if snapshot is None:
            rows.append(row)
            continue
        if snapshot.dialect != 'gpa6':
            row['state'] = 'na'
            row['stateLabel'] = 'Только GPA6'
            row['detail'] = 'A3 применим к GPA6 7.2.2.8; для legacy используется другой путь.'
            rows.append(row)
            continue
        probe = snapshot.probes.get(kind)
        if probe is None:
            row['state'] = 'unknown'
            rows.append(row)
            continue
        if probe.disabled:
            row['state'] = 'disabled'
            row['stateLabel'] = 'Опрос отключён'
            row['detail'] = 'Включите опрос расширенных записей перед чтением.'
            rows.append(row)
            continue
        if probe.error:
            row['state'] = 'error'
            row['stateLabel'] = 'Ошибка'
            row['detail'] = probe.error
            rows.append(row)
            continue
        row['status'] = str(probe.status)
        row['slot'] = str(probe.slot) if probe.slot is not None else '—'
        row['length'] = str(probe.total) if probe.total is not None else '—'
        row['crc'] = f'{probe.crc:08x}' if probe.crc is not None else '—'
        if kind == 4:
            available = probe.status == 0 and bool(probe.total)
            row['state'] = 'available' if available else 'absent'
            row['stateLabel'] = 'Доступно' if available else 'Отсутствует'
            if available:
                row['detail'] = 'LGHT v2 прочитан; владелец по solid не определяется.'
            rows.append(row)
            continue
        if kind == 5:
            available = probe.status == 0
            row['state'] = 'available' if available else 'absent'
            row['stateLabel'] = 'Доступно' if available else 'Отсутствует'
            if available:
                row['detail'] = f'XMUL переменной длины: {probe.total} байт (без проверки фиксированного размера).'
            rows.append(row)
            continue
        expected_size = EXPECTED_CUSTOM_SIZES.get(kind)
        if probe.status == 0 and expected_size is not None and probe.total != expected_size:
            row['state'] = 'mismatch'
            row['stateLabel'] = 'Размер не совпадает'
            row['detail'] = f'Ожидается {expected_size} байт, A3 сообщает {probe.total}.'
            rows.append(row)
            continue
        if kind == 11:
            lsta = getattr(snapshot, 'lsta', None)
            if probe.status != 0:
                row['state'] = 'absent'
                row['stateLabel'] = 'Отсутствует'
                row['detail'] = 'LSTA (kind 11) отсутствует; владелец не угадывается на старых прошивках.'
            elif lsta is not None and lsta.available:
                row['state'] = 'available'
                row['stateLabel'] = 'Доступно'
                row['detail'] = (
                    f'Владелец: {lsta.owner_label} · version {lsta.version} · '
                    f'dirty: {"да" if lsta.dirty else "нет"} · '
                    f'ошибка сохранения: {"да" if lsta.save_error else "нет"} · '
                    f'расширения: {"да" if lsta.supports_extensions else "нет"} · '
                    f'flags 0x{lsta.flags:02x}')
            else:
                row['state'] = 'error'
                row['stateLabel'] = 'Формат LSTA'
                row['detail'] = (lsta.detail if lsta is not None and lsta.detail
                                 else 'LSTA недоступна или повреждена; владелец не определён.')
            rows.append(row)
            continue
        cap = _capability_for(snapshot, kind)
        if cap is not None and cap.available and cap.record is not None:
            row['state'] = 'available'
            row['stateLabel'] = 'Доступно'
            row['detail'] = _capability_detail(kind, cap)
        else:
            reason = getattr(cap, 'reason', '') if cap is not None else ''
            detail = CAPABILITY_REASONS.get(reason, reason)
            if probe.status == 0 and reason in ('format', ''):
                row['state'] = 'mismatch'
                row['stateLabel'] = 'Размер не совпадает'
                detail = detail or 'запись не декодирована'
            else:
                row['state'] = 'absent'
                row['stateLabel'] = 'Отсутствует'
            row['detail'] = detail or f'status={probe.status}'
        rows.append(row)
    return rows


def snapshot_summary(snapshot, state=None):
    if snapshot is None:
        summary = {
            'hasSnapshot': False,
            'hasConfig': False,
            'dialect': '—',
            'connection': '—',
            'firmware': '—',
            'receiverFirmware': '—',
            'battery': '—',
            'charging': False,
            'access': '—',
            'owner': '—',
            'profile': '—',
            'format': '—',
            'effect': '—',
            'effectLabel': '—',
            'brightness': '—',
            'period': '—',
            'readTime': '—',
            'ownershipNote': OWNERSHIP_NOTE,
            'lightingOwner': 'Не определён',
            'lightingOwnerKey': 'unknown',
            'lstaAvailable': False,
            'lstaDirty': False,
            'lstaSaveError': False,
            'lstaExtensions': False,
            'lstaNote': 'LSTA ещё не читалась; владелец не определяется.',
            'originalPreset1Saved': False,
        }
    else:
        info = snapshot.info or {}
        config = snapshot.config
        battery_level = info.get('battery_level')
        if info.get('charging'):
            battery = 'Заряжается'
        elif battery_level is not None:
            battery = (f'{battery_level * 10}%' if info.get('dialect') == 'gpa6'
                       else f'Уровень {battery_level} из 5')
        else:
            battery = '—'
        access = info.get('access')
        if access is not None:
            access_text = 'Доступ разрешён' if getattr(access, 'enabled', False) else 'Доступ выключен'
            owner_text = getattr(access, 'owner', '') or 'Свободен'
        else:
            access_text = owner_text = '—'
        effect = getattr(config, 'effect', None) if config is not None else None
        read_time = time.strftime('%H:%M:%S', time.localtime(snapshot.read_at)) if snapshot.read_at else '—'
        lsta = getattr(snapshot, 'lsta', None)
        if lsta is not None and lsta.available:
            owner_label = lsta.owner_label
            owner_key = lsta.owner_key
            lsta_available = True
            lsta_dirty = lsta.dirty
            lsta_save_error = lsta.save_error
            lsta_note = (f'LSTA v{lsta.version}: владелец {lsta.owner_label}; '
                         f'dirty {1 if lsta.dirty else 0}; flags 0x{lsta.flags:02x}'
                         + (' · ошибка сохранения (бит 0)' if lsta.save_error else '')
                         + (' · расширения (бит 1)' if lsta.supports_extensions
                            else ' · расширения не подтверждены (бит 1 = 0)'))
        else:
            owner_label = 'Не определён'
            owner_key = 'unknown'
            lsta_available = False
            lsta_dirty = False
            lsta_save_error = False
            if lsta is not None and lsta.detail:
                lsta_note = f'{lsta.detail}; владелец не угадывается.'
            else:
                lsta_note = ('LSTA (kind 11) отсутствует или не прочитана; '
                             'владелец не угадывается на старых прошивках.')
        summary = {
            'hasSnapshot': True,
            'hasConfig': config is not None,
            'dialect': 'GPA6' if snapshot.dialect == 'gpa6' else 'Legacy',
            'connection': info.get('connection') or '—',
            'firmware': info.get('firmware') or '—',
            'receiverFirmware': info.get('receiver_firmware') or '—',
            'battery': battery,
            'charging': bool(info.get('charging')),
            'access': access_text,
            'owner': owner_text,
            'profile': str(config.profile + 1) if config is not None else '—',
            'format': getattr(config, 'format', '—') if config is not None else '—',
            'effect': effect or '—',
            'effectLabel': EFFECT_LABELS.get(effect, effect or '—'),
            'brightness': getattr(config, 'brightness', '—') if config is not None else '—',
            'period': getattr(config, 'period', '—') if config is not None else '—',
            'readTime': read_time,
            'ownershipNote': OWNERSHIP_NOTE,
            'lightingOwner': owner_label,
            'lightingOwnerKey': owner_key,
            'lstaAvailable': lsta_available,
            'lstaDirty': lsta_dirty,
            'lstaSaveError': lsta_save_error,
            'lstaExtensions': bool(lsta_available and bool(
                getattr(lsta, 'flags', 0) & 2)),
            'lstaNote': lsta_note,
            'originalPreset1Saved': bool(state is not None and state.original_preset1_snapshot() is not None),
        }
    if state is not None:
        summary['originalPreset1Saved'] = bool(state.original_preset1_snapshot() is not None)
        summary['standardDirty'] = bool(state.draft_dirty)
        summary['standardSource'] = state.draft_source
        summary['ltcDirty'] = bool(state.ltc_dirty)
        summary['ltcSource'] = state.ltc_source
        summary['ltrxDirty'] = bool(state.ltrx_dirty)
        summary['ltrxSource'] = state.ltrx_source
        summary['animationDirty'] = bool(state.animation_dirty)
        summary['animationSource'] = state.animation_source
    return summary


def draft_map(state):
    draft = state.draft
    label = EFFECT_LABELS.get(draft.effect, draft.effect)
    source, dirty = state.draft_source, state.draft_dirty
    if state.selected_kind == 'ltc':
        label, source, dirty = 'Расширенная подсветка', state.ltc_source, state.ltc_dirty
    elif state.selected_kind == 'ltrx':
        label, source, dirty = 'Реакции на кнопки', state.ltrx_source, state.ltrx_dirty
    elif state.selected_kind == 'animation':
        label, source, dirty = 'Поканальная анимация', state.animation_source, state.animation_dirty
    if dirty and state.selected_mode_id:
        meta = modes.builtin_mode(state.selected_mode_id)
        if meta:
            label = meta['title']
    return {
        'effect': draft.effect,
        'effectLabel': label,
        'brightness': draft.brightness,
        'period': draft.period,
        'colors': list(draft.colors),
        'frames': [list(frame) for frame in draft.frames],
        'transition': draft.transition,
        'transitionLabel': TRANSITION_LABELS.get(draft.transition, draft.transition),
        'frameIndex': state.frame_index,
        'source': source,
        'dirty': dirty,
        'initialized': state.draft_initialized,
        'selectedModeId': state.selected_mode_id,
        'selectedKind': state.selected_kind,
        'previewKind': state.preview_kind,
    }


def preset_file_map(catalog):
    if catalog is None:
        return {'loaded': False, 'path': '', 'names': [], 'warnings': [],
                'selected': ''}
    return {
        'loaded': True,
        'path': str(catalog.path),
        'names': list(catalog.names),
        'warnings': list(catalog.warnings),
        'selected': catalog.names[0] if catalog.names else '',
    }


def _standard_swatch(draft):
    return preview_channels(draft, 0, False, 0.3)


def preset_tiles(state):
    """Unified Presets-grid tiles: stock, local JSON presets and our modes."""
    tiles = []
    for meta in modes.STOCK_MODES:
        fields = modes.standard_mode_fields(meta['mode_id'])
        swatch = _standard_swatch(LightingDraft(**fields))
        tiles.append(dict(meta, swatch=swatch,
                          selected=state.selected_mode_id == meta['mode_id']))
    if state.preset_file is not None:
        for name, preset in state.preset_file.presets.items():
            draft = draft_from_preset(preset)
            swatch = _standard_swatch(draft)
            mode_id = f'local:{name}'
            tiles.append({
                'mode_id': mode_id, 'title': name,
                'subtitle': f'Локальный JSON · {EFFECT_LABELS.get(preset.effect, preset.effect)}'
                            f' · скорость {preset.period}',
                'category': 'local', 'kind': 'standard', 'group': 'Локальные',
                'badge': 'Локальный', 'swatch': swatch,
                'selected': state.selected_mode_id == mode_id,
            })
    for key, item in sorted(state.saved_presets.items(), key=lambda pair: pair[1].name.casefold()):
        if item.kind == 'standard':
            swatch = _standard_swatch(draft_from_preset(item.standard))
        elif item.kind == 'animation':
            swatch = modes.preview_animation(item.animation, 0)
        elif item.kind == 'ltc':
            swatch = modes.preview_ltc(item.ltc, 0.35, charging=True, charge_event=True)
        else:
            swatch = modes.demo_reactions(item.ltrx, item.ltc, 0.35)
        mode_id = 'saved:' + key
        tiles.append({'mode_id': mode_id, 'title': item.name, 'kind': item.kind,
                      'category': 'local', 'group': 'Локальные', 'badge': '',
                      'subtitle': {'standard': 'Штатная подсветка', 'ltc': 'Расширенная подсветка',
                                   'ltrx': 'Реакции на кнопки', 'animation': 'Поканальная анимация'}[item.kind],
                      'swatch': swatch, 'selected': state.selected_mode_id == mode_id})
    for meta in modes.READY_MODES:
        kind = meta.get('kind')
        if kind == 'ltc':
            swatch = modes.preview_ltc(modes.ready_ltc_config(meta['mode_id']), 0.35, charging=True, charge_event=True)
        elif kind == 'ltrx':
            swatch = modes.demo_reactions(modes.ready_ltrx_config(meta['mode_id']), replace(codec.default_config(), background=((0, 0, 0),) * 10, mask=(255,) * 10, dot_brightness=0), 0.35)
        else:
            fields = modes.standard_mode_fields(meta['mode_id'])
            swatch = _standard_swatch(LightingDraft(**fields))
        tiles.append(dict(meta, swatch=swatch,
                          selected=state.selected_mode_id == meta['mode_id']))
    return tiles


def ltc_map(state):
    cfg = state.ltc_draft
    charge = cfg.charge
    return {
        'background': [_rgb_hex(c) for c in cfg.background],
        'axis': cfg.axis,
        'direction': cfg.direction,
        'centerCounts': cfg.center_counts,
        'rangeCounts': cfg.range_counts,
        'smoothingMs': cfg.smoothing_ms,
        'widthQ8': cfg.width_q8,
        'tailQ8': cfg.tail_q8,
        'dotColor': _rgb_hex(cfg.dot_color),
        'dotBrightness': cfg.dot_brightness,
        'mask': list(cfg.mask),
        'maskPercent': _mask_percent(cfg.mask),
        'refreshMs': cfg.refresh_ms,
        'chargeMode': charge.mode,
        'chargeLayout': charge.layout,
        'chargeEventDurationMs': charge.event_duration_ms,
        'chargeBrightness': charge.brightness,
        'chargeEmptyMv': charge.empty_mv,
        'chargeFullMv': charge.full_mv,
        'chargeDirection': charge.direction,
        'chargeBandCount': charge.band_count,
        'chargeBandMv': list(charge.band_mv),
        'chargeBandColors': [_rgb_hex(c) for c in charge.band_colors],
        'chargeHasBackground': bool(charge.has_background),
        'chargeBackground': [_rgb_hex(c) for c in charge.background],
        'source': state.ltc_source,
        'dirty': state.ltc_dirty,
    }


def ltrx_map(state):
    cfg = state.ltrx_draft
    slots = []
    for index, slot in enumerate(cfg.slots):
        slots.append({
            'index': index,
            'kind': slot.kind,
            'kindLabel': REACTION_KIND_LABELS.get(slot.kind, str(slot.kind)),
            'buttonMask': slot.button_mask,
            'color': _rgb_hex(slot.color),
            'brightness': slot.brightness,
            'durationMs': slot.duration_ms,
            'active': slot.kind != codec.REACTION_OFF,
            'analog': slot.kind in codec.REACTION_ANALOG_KINDS,
            'batteryOverlay': slot.kind == codec.REACTION_BATTERY_OVERLAY,
            'durationIgnored': slot.kind in codec.REACTION_ANALOG_KINDS,
            'usesLtc': slot.kind == codec.REACTION_BATTERY_OVERLAY,
        })
    return {'slots': slots, 'source': state.ltrx_source,
            'dirty': state.ltrx_dirty}


def animation_map(state):
    cfg = state.animation_draft
    frame_index = min(state.animation_frame_index, len(cfg.frames) - 1)
    led_index = min(state.animation_led_index, 9)
    return {
        'frames': [[_rgb_hex(c) for c in frame] for frame in cfg.frames],
        'frameCount': len(cfg.frames),
        'interval': cfg.interval,
        'mask': list(cfg.mask),
        'maskPercent': _mask_percent(cfg.mask),
        'frameIndex': frame_index,
        'ledIndex': led_index,
        'selectedColor': _rgb_hex(cfg.frames[frame_index][led_index]),
        'source': state.animation_source,
        'dirty': state.animation_dirty,
    }


# ---------------------------------------------------------------------------
# Target construction (uses only existing gui/lighting.py + dynamic_lighting)
# ---------------------------------------------------------------------------

def build_target(snapshot, draft, frame_index=0):
    if snapshot is None or snapshot.config is None:
        raise UserError('Сначала выполните явное чтение подсветки с устройства.')
    config = snapshot.config
    if draft.effect in ('per_led', 'frames'):
        if getattr(config, 'format', None) == 'gpa6':
            if not supports_layer(snapshot):
                raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
            if draft.effect == 'per_led':
                cap = getattr(snapshot.capabilities, 'lighting', None) if snapshot.capabilities is not None else None
                if cap is None or not cap.available or cap.record is None:
                    raise lighting.LightingError(
                        'rgb_unsupported',
                        'Запись LTCF v2 (A3 kind 8) недоступна: поканальная статика не может быть применена.')
                frame = draft.current_frame(frame_index)
                return lighting.per_channel_lighting_record(cap.record, list(frame), draft.brightness)
            cap = getattr(snapshot.capabilities, 'animation', None) if snapshot.capabilities is not None else None
            if cap is None or not cap.available or cap.record is None:
                raise lighting.LightingError(
                    'rgb_unsupported',
                    'Запись Animation (A3 kind 10 / LANT 329 байт) отсутствует в этой прошивке; покадровая анимация не применена.')
            return lighting.custom_animation_record(
                cap.record, [list(frame) for frame in draft.frames],
                draft.brightness, draft.period, draft.transition)
        frames = ([list(draft.current_frame(frame_index))]
                  if draft.effect == 'per_led'
                  else [list(frame) for frame in draft.frames])
        transition = 'smooth' if draft.effect == 'per_led' else draft.transition
        return config.custom(frames, draft.brightness, draft.period, transition)
    return config.changed(draft.effect, draft.brightness, draft.period,
                          list(draft.colors))


def apply_message(kind, result=None):
    """User-facing result text, including kind 9 / kind 10 activation rules."""
    if kind == 'standard':
        if isinstance(result, lighting.DynamicLightingRecord):
            return 'LTCF (kind 8, статика по каналам) применён и проверен обратным чтением; активен LTCF.'
        if isinstance(result, lighting.CustomAnimationRecord):
            return 'LANT (kind 10, кадры) применён и проверен обратным чтением; LANT — отдельный режим.'
        return 'Штатная подсветка LGHT v2 применена и проверена обратным чтением.'
    if kind == 'ltc':
        return 'LTCF (kind 8) применён и проверен обратным чтением; активен режим LTCF.'
    if kind == 'ltrx':
        return 'LTRX (kind 9) применён и проверен обратным чтением; применение kind9 активирует LTCF.'
    if kind == 'animation':
        return 'LANT (kind 10) применён и проверен обратным чтением; LANT — отдельный режим.'
    return 'Применено и проверено обратным чтением.'


def _custom_target(snapshot, kind, config):
    if snapshot is None:
        raise UserError('Сначала выполните явное чтение подсветки с устройства.')
    if not supports_layer(snapshot, config):
        raise lighting.LightingError('rgb_unsupported', EXTENSIONS_REQUIRED)
    cap_name, record_type, label, detail = {
        'ltc': ('lighting', lighting.DynamicLightingRecord, 'LTCF v2 (A3 kind 8)',
                'Запись LTCF v2 (A3 kind 8) недоступна: расширенная подсветка не применена.'),
        'ltrx': ('reactions', lighting.DynamicReactionsRecord, 'LTRX v1 (A3 kind 9)',
                 'Запись LTRX v1 (A3 kind 9) недоступна: реакции не применены.'),
        'animation': ('animation', lighting.CustomAnimationRecord, 'LANT (A3 kind 10)',
                      'Запись Animation (A3 kind 10 / LANT 329 байт) отсутствует в этой прошивке; кадры не применены.'),
    }[kind]
    cap = getattr(snapshot.capabilities, cap_name, None) if snapshot.capabilities is not None else None
    if cap is None or not cap.available or cap.record is None:
        raise lighting.LightingError('rgb_unsupported', detail)
    try:
        return cap.record.changed(config)
    except codec.LightingCodecError as error:
        raise lighting.LightingError('rgb_format', str(error)) from error


def build_ltc_target(snapshot, config):
    return _custom_target(snapshot, 'ltc', config)


def build_ltrx_target(snapshot, config):
    return _custom_target(snapshot, 'ltrx', config)


def build_animation_target(snapshot, config):
    return _custom_target(snapshot, 'animation', config)


# ---------------------------------------------------------------------------
# Preview (pure functions, 10 channel hex colors)
# ---------------------------------------------------------------------------

def _scale_hex(color, factor):
    text = _normalized_hex(color)
    r, g, b = (int(text[i:i + 2], 16) for i in (1, 3, 5))
    factor = max(0.0, min(1.0, float(factor)))
    return '#%02x%02x%02x' % (round(r * factor), round(g * factor), round(b * factor))


def _mix_hex(first, second, fraction):
    first, second = _normalized_hex(first), _normalized_hex(second)
    fraction = max(0.0, min(1.0, float(fraction)))
    values = []
    for i in (1, 3, 5):
        a = int(first[i:i + 2], 16)
        b = int(second[i:i + 2], 16)
        values.append(round(a * (1 - fraction) + b * fraction))
    return '#%02x%02x%02x' % tuple(values)


def preview_channels(draft, frame_index=0, playing=False, cycle=0.0):
    """Return ten RGB hex strings for the draft preview at a given cycle."""
    level = max(0, min(100, int(draft.brightness))) / 100.0
    frames = draft.frames if draft.frames else _default_frames()
    frame_index = max(0, min(int(frame_index), len(frames) - 1))
    colors = draft.colors or default_draft().colors
    cycle = float(cycle) % 1.0
    effect = draft.effect
    if effect == 'per_led':
        return [_scale_hex(color, level) for color in frames[frame_index]]
    if effect == 'frames':
        if not playing or len(frames) == 1:
            return [_scale_hex(color, level) for color in frames[frame_index]]
        pos = cycle * len(frames)
        index = int(pos) % len(frames)
        fraction = pos - int(pos)
        if draft.transition == 'breathing':
            factor = level * math.sin(fraction * math.pi) ** 2
            return [_scale_hex(color, factor) for color in frames[index]]
        next_index = (index + 1) % len(frames)
        return [_scale_hex(_mix_hex(a, b, fraction), level) for a, b in zip(frames[index], frames[next_index])]
    if effect == 'off':
        return ['#000000'] * 10
    if effect == 'default':
        return [_scale_hex('#829def', level)] * 10
    if effect == 'solid':
        return [_scale_hex(colors[0], level)] * 10
    if effect == 'flow':
        result = []
        for i in range(10):
            r, g, b = colorsys.hsv_to_rgb((i / 10.0 - cycle) % 1.0, 0.75, 1.0)
            base = '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))
            result.append(_scale_hex(base, level))
        return result
    if effect == 'breathing':
        count = len(colors)
        index = int(cycle * count) % count
        fraction = (cycle * count) % 1.0
        factor = level * math.sin(fraction * math.pi) ** 2
        return [_scale_hex(colors[index], factor)] * 10
    result = []
    count = len(colors)
    for i in range(10):
        position = (cycle + i / 10.0) * (count - 1 if count > 1 else 1)
        position %= max(1, count)
        index = int(position) % count
        next_index = (index + 1) % count
        fraction = position - int(position) if count > 1 else 0.0
        color = _mix_hex(colors[index], colors[next_index], fraction)
        result.append(_scale_hex(color, level))
    return result


def snapshot_battery(state):
    info = state.snapshot.info if state.snapshot else None
    if info and info.get('dialect') == 'gpa6':
        level = info.get('battery_level')
        if isinstance(level, int) and 0 <= level <= 10:
            return level / 10.0
    return None


def preview_for(state, playing=False, cycle=0.0, *, battery=None, slot=None):
    """Idle is the base with controls released; Play is an explicit simulation.

    We do not stream IMU/inputs here. The idle tilt uses the firmware's
    no-IMU midpoint. Battery colour uses the estimated reported level, and an
    event/trigger is shown only in a user-started demo (not at an arbitrary
    static animation phase).
    """
    if battery is None:
        battery = snapshot_battery(state)
    battery_valid = battery is not None or playing
    if battery is None:
        battery = 0.65
    kind = state.preview_kind
    pose = cycle if playing else 0.5
    info = state.snapshot.info if state.snapshot else {}
    charging = bool(info.get('charging'))
    demo_event = playing and cycle < 0.8
    charge_demo = playing and kind == 'ltc'
    if charge_demo:
        # Base/charge demo explicitly simulates cable charging and a request.
        # Reaction demos do not manufacture a separate charge event.
        charging = True
    if kind in ('ltc', 'ltrx'):
        if kind == 'ltc' or not playing:
            return modes.preview_ltc(state.ltc_draft, pose, battery,
                                     charging=charging, charge_event=charge_demo and demo_event,
                                     battery_valid=battery_valid)
        base = modes.preview_ltc(state.ltc_draft, pose, battery, masked=False,
                                 charging=charging, charge_event=charge_demo and demo_event,
                                 battery_valid=battery_valid)
        progress = cycle / 0.8 if demo_event else 1.0
        return modes.demo_reactions(state.ltrx_draft, state.ltc_draft,
                                    progress, battery=battery, slot=slot,
                                    base=base, active=demo_event)
    if kind == 'animation':
        if not playing:
            frame = state.animation_draft.frames[state.animation_frame_index % len(state.animation_draft.frames)]
            return [modes.rgb_hex(modes.scale_color(color, state.animation_draft.mask[i] / 255.0))
                    for i, color in enumerate(frame)]
        return modes.preview_animation(state.animation_draft, cycle)
    return preview_channels(state.draft, state.frame_index,
                            playing and state.draft.effect == 'frames', cycle)


def preview_frame_number(draft, cycle=0.0):
    if not draft.frames:
        return 0
    return int((float(cycle) % 1.0) * len(draft.frames)) % len(draft.frames)
