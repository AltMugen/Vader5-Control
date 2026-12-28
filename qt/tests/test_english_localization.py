"""Offline English presentation coverage for direct QML labels and errors."""
import ast
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5qt.i18n import translate
from vader5qt.model import ERROR_MESSAGES
from vader5qt.firmware import FirmwareController

CYRILLIC = re.compile(r'[А-Яа-яЁё]')
QML = Path(__file__).resolve().parents[1] / 'qml'
LITERAL = re.compile(r'''\b(?:tr|translator)\s*\(\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')''')


class EnglishLocalizationTests(unittest.TestCase):
    def test_literal_qml_labels(self):
        missing = []
        for path in QML.glob('*.qml'):
            source = path.read_text(encoding='utf-8')
            for match in LITERAL.finditer(source):
                value = ast.literal_eval(match[1])
                if CYRILLIC.search(value) and CYRILLIC.search(translate(value, 'en')):
                    missing.append(f'{path.name}:{source.count(chr(10), 0, match.start()) + 1}: {value}')
        self.assertEqual(missing, [], '\n'.join(missing))

    def test_device_errors_and_dynamic_prefixes(self):
        for key, message in ERROR_MESSAGES.items():
            with self.subTest(key=key):
                self.assertNotRegex(translate(message, 'en'), CYRILLIC)
                self.assertNotRegex(translate('Ошибка: ' + message, 'en'), CYRILLIC)
                self.assertEqual(translate(message, 'ru'), message)
        detailed = ERROR_MESSAGES['rgb_verify'] + ' stick option save/readback failed'
        self.assertNotRegex(translate(detailed, 'en'), CYRILLIC)
        # Preserve user-provided filenames and raw diagnostics.
        self.assertEqual(translate('Файл недоступен: /tmp/да нет.bin', 'en'),
                         'File unavailable: /tmp/да нет.bin')

    def test_firmware_failure_hints(self):
        for chip, output in (
            ('si', 'br23 disk interface did not appear at the original usb location'),
            ('si', 'pre-write SI storage not ready; public RAM loader not established; no flash erase/program, automatic reset not attempted'),
            ('si', 'si br23 did not appear at the verified port'),
            ('si', 'physical flash does not match pinned'),
            ('si', 'cancelled before update mode'),
            ('main', 'cancelled before update mode'),
            ('main', 'close steam before flashing'),
            ('si', 'program finished but postflight verification failed; keep power connected, do not retry writes or reset'),
        ):
            with self.subTest(chip=chip, output=output):
                msg = FirmwareController._terminal_failure_hint(chip, output)
                self.assertNotRegex(translate(msg, 'en'), CYRILLIC)


if __name__ == '__main__':
    unittest.main()
