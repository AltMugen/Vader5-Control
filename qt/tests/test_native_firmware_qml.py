"""Keep the graphical native flasher passive until an explicit action."""
from pathlib import Path
import unittest

QML=Path(__file__).resolve().parents[1]/'qml'

class NativeFirmwareQmlTests(unittest.TestCase):
    def test_file_drop_and_select_share_passive_classifier(self):
        ui=(QML/'NativeFirmwarePlan.qml').read_text()
        self.assertIn('FileDialog.OpenFiles',ui)
        self.assertIn('DropArea',ui)
        self.assertIn('onAccepted: planView.addUrls(selectedFiles)',ui)
        self.assertIn('planView.addUrls(d.urls)',ui)
        body=ui[ui.index('function addUrls'):ui.index('    FileDialog')]
        self.assertIn('firmware.addFirmwareFiles(',body)
        for forbidden in ('flashFirmwareComponent','dryRunFirmwarePlan','inspectFirmwarePlan','startFlash'):
            self.assertNotIn(forbidden,body)
        self.assertNotIn('Component.onCompleted',ui)
        self.assertNotIn('Timer {',ui)

    def test_native_launch_requires_backend_gate_and_explicit_confirmation(self):
        ui=(QML/'NativeFirmwarePlan.qml').read_text()
        self.assertEqual(ui.count('flashFirmwareComponent('),1)
        self.assertIn('enabled:ack.checked && !planView.locked && !!planView.plan.canFlash',ui)
        self.assertIn('nativeFlashDialog.requestedChip===planView.plan.nextChip',ui)
        self.assertIn('enabled:!planView.locked&&!!planView.plan.canDryRun',ui)
        self.assertIn('enabled:!planView.locked&&!!planView.plan.canInspect',ui)
        original=(QML/'FirmwarePage.qml').read_text()
        self.assertIn('NativeFirmwarePlan {',original)
        self.assertIn('property bool manualExpanded: false',original)
        self.assertIn('visible: firmware.externalPending',original)
        self.assertIn('firmware.recoverAfterRestart()',original)
