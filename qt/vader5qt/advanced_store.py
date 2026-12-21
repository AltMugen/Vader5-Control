"""Local JSON storage for the Qt advanced draft (LTCF/LTRX/LANT + standard).

Raw blobs are encoded/decoded exclusively through the real
``gui/dynamic_lighting.py`` and ``gui/lighting.py`` codecs; this module only
adds a small JSON envelope and atomic file write for local saving/loading.
"""
from dataclasses import dataclass
import os
import hashlib
import json
import unicodedata
from pathlib import Path
import tempfile

from . import compat
from .presets import LightingPreset, PresetError

codec = compat.dynamic_lighting
lighting = compat.lighting

FORMAT = 'vader5-qt-advanced'
VERSION = 1


class AdvancedStoreError(ValueError):
    pass


@dataclass(frozen=True)
class AdvancedBundle:
    standard: object | None
    ltc: object | None
    ltrx: object | None
    animation: object | None
    name: str = ""
    kind: str = ""


def build_advanced_payload(*, standard, ltc, ltrx, animation):
    standard_value = standard.to_preset('draft').to_dict() if standard is not None else None
    return {
        'format': FORMAT,
        'version': VERSION,
        'standard': standard_value,
        'ltc': ltc.encode().hex() if ltc is not None else None,
        'ltrx': ltrx.encode().hex() if ltrx is not None else None,
        'animation': animation.encode().hex() if animation is not None else None,
    }


def preset_key(name):
    name = unicodedata.normalize("NFC", name.strip())
    if not 1 <= len(name) <= 64 or not name.isprintable():
        raise AdvancedStoreError("Введите название от 1 до 64 символов.")
    return hashlib.sha256(name.casefold().encode("utf-8")).hexdigest()


def save_advanced_file(path, *, standard, ltc, ltrx, animation, name="", kind="", overwrite=True):
    path = Path(path).expanduser()
    try:
        payload = build_advanced_payload(standard=standard, ltc=ltc,
                                         ltrx=ltrx, animation=animation)
    except codec.LightingCodecError as error:
        raise AdvancedStoreError(f'Некорректные данные черновика: {error}') from error
    if name:
        payload.update(name=name, kind=kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp',
                                              dir=str(path.parent))
    temp = Path(temp_name)
    try:
        with open(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        if overwrite:
            temp.replace(path)
        elif os.name == "nt":
            temp.rename(path)
        else:
            try:
                path.hardlink_to(temp)
            finally:
                temp.unlink(missing_ok=True)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return path


def load_advanced_file(path):
    path = Path(path).expanduser()
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as error:
        raise AdvancedStoreError(f'Не удалось открыть файл: {error}') from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise AdvancedStoreError(f'Некорректный JSON: {error}') from error
    if not isinstance(data, dict) or data.get('format') != FORMAT:
        raise AdvancedStoreError('Ожидается файл расширенного черновика Vader5 Qt')
    if data.get('version') != VERSION:
        raise AdvancedStoreError('Неподдерживаемая версия файла черновика')
    standard = None
    if isinstance(data.get('standard'), dict):
        try:
            preset = LightingPreset.from_raw('draft', data['standard'])
        except PresetError as error:
            raise AdvancedStoreError(f'Стандартный черновик: {error}') from error
        standard = preset

    def decode_field(key, decoder, label):
        raw_hex = data.get(key)
        if raw_hex is None:
            return None
        if not isinstance(raw_hex, str):
            raise AdvancedStoreError(f'{label}: ожидается hex-строка')
        try:
            raw = bytes.fromhex(raw_hex)
        except ValueError as error:
            raise AdvancedStoreError(f'{label}: некорректный hex') from error
        try:
            return decoder(raw)
        except codec.LightingCodecError as error:
            raise AdvancedStoreError(f'{label}: {error}') from error

    ltc = decode_field('ltc', codec.DynamicLightingConfig.decode, 'LTCF')
    ltrx = decode_field('ltrx', codec.LightingReactionsConfig.decode, 'LTRX')
    animation = decode_field('animation', codec.AnimationConfig.decode, 'LANT')
    return AdvancedBundle(standard, ltc, ltrx, animation, data.get("name", ""), data.get("kind", ""))


def read_library(directory):
    entries, invalid = {}, []
    for path in directory.glob("*.json"):
        try:
            if path.stat().st_size > 1024 * 1024:
                raise ValueError("Oversized preset")
            item = load_advanced_file(path)
            if (not isinstance(item.name, str) or preset_key(item.name) != path.stem
                    or item.kind not in ("standard", "ltc", "ltrx", "animation")
                    or getattr(item, item.kind) is None):
                raise ValueError("Invalid preset")
            entries[path.stem] = item
        except (ValueError, TypeError, OSError, OverflowError, RecursionError):
            invalid.append(path.name)
    return entries, invalid
