"""Static/QML smoke checks that do not require a device or PySide6."""
import os
from pathlib import Path
import re
import sys
import unittest

QT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QT_DIR))


class QmlStaticTests(unittest.TestCase):
    def test_compat_import_does_not_load_gtk(self):
        from vader5qt import compat
        self.assertNotIn('gi', sys.modules)
        self.assertIsNotNone(compat.lighting)
        self.assertIsNotNone(compat.protocol)

    def test_qml_has_no_automatic_device_read(self):
        text = '\n'.join(path.read_text(encoding='utf-8')
                         for path in (QT_DIR / 'qml').glob('*.qml'))
        passive_catalog_loader = 'Component.onCompleted: if (active) setSource("FirmwareCatalogPanel.qml", {catalog: firmwareCatalogController, firmware: firmwarePage.firmware, theme: firmwarePage.theme, translator: firmwarePage.tr})'
        self.assertLessEqual(text.count(passive_catalog_loader), 1)
        self.assertNotIn('Component.onCompleted', text.replace(passive_catalog_loader, ''))
        # Automatic firmware preparation is a user-started, read-only state machine.
        # It never starts on page creation, stops when hidden, and cannot flash.
        catalog = (QT_DIR / 'qml' / 'FirmwareCatalogPanel.qml').read_text(encoding='utf-8')
        prep_timer = 'Timer { running: panel.visible && panel.phase!==""; repeat:true; interval:150; onTriggered:panel.advance() }'
        self.assertEqual(catalog.count(prep_timer), 1)
        self.assertNotIn('Timer {', text.replace(prep_timer, ''))
        self.assertIn('property string phase: ""', catalog)
        self.assertIn('if (!visible || operationBusy || !haveFiles || phase!=="") return', catalog)
        self.assertIn('if (!visible && !pendingKit) phase=""', catalog)
        self.assertIn('onClicked:{panel.pendingKit=true;', catalog)
        for forbidden in ('flashFirmwareComponent(', 'startFlash(', 'applyKind('):
            self.assertNotIn(forbidden, catalog)
        for needle in (
                'bridge.readDevice()', 'Считать с устройства',
                'kind 4 / 5 / 8 / 9 / 10 / 11', 'Пресеты', 'Продвинутые',
                'Библиотека пресетов', 'Предпросмотр',
                'LTCF', 'LTRX', 'LANT', 'LSTA', 'bridge.applyKind'):
            self.assertTrue(needle in text, needle)

    def test_qml_compiles_when_pyside6_is_available_for_syntax_check(self):
        try:
            os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
        except ImportError:
            try:
                from PyQt6.QtCore import QUrl
                from PyQt6.QtGui import QGuiApplication
                from PyQt6.QtQml import QQmlApplicationEngine, QQmlComponent
            except ImportError:
                self.skipTest('PySide6/PyQt6 not installed; QML syntax test is optional')
        app = QGuiApplication.instance() or QGuiApplication([])
        engine = QQmlApplicationEngine()
        for path in sorted((QT_DIR / 'qml').glob('*.qml')):
            component = QQmlComponent(engine, QUrl.fromLocalFile(str(path)))
            errors = [error.toString() for error in component.errors()]
            self.assertEqual(errors, [], f'{path.name}: {errors}')


if __name__ == '__main__':
    unittest.main()
