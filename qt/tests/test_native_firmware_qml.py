"""Keep the graphical native flasher passive until an explicit action."""
from pathlib import Path
import unittest

QML=Path(__file__).resolve().parents[1]/'qml'

class NativeFirmwareQmlTests(unittest.TestCase):
    def test_file_drop_and_select_share_passive_classifier(self):
        ui=(QML/'NativeFirmwarePlan.qml').read_text(encoding='utf-8')
        section=(QML/'FirmwareFilesSection.qml').read_text(encoding='utf-8')
        self.assertIn('FileDialog.OpenFiles',section)
        self.assertIn('DropArea',section)
        self.assertIn('onAccepted: owner.addUrls(selectedFiles)',section)
        self.assertIn('owner.addUrls(event.urls)',section)
        self.assertEqual(section.count('owner.addUrls('),2)
        for roles in ('["main"]','["rf"]','["si-target"]','["dongle"]'):
            self.assertIn('roles:'+roles,ui)
        self.assertEqual(ui.count('FirmwareFilesSection {'),4)
        body=ui[ui.index('function addUrls'):ui.index('    Dialog {')]
        self.assertEqual(ui.count('firmware.addFirmwareFiles('),1)
        self.assertIn('firmware.addFirmwareFiles(',body)
        for forbidden in ('flashFirmwareComponent','dryRunFirmwarePlan','inspectFirmwarePlan','startFlash'):
            self.assertNotIn(forbidden,body)
            self.assertNotIn(forbidden,section)
        for source in (ui,section):
            self.assertNotIn('Component.onCompleted',source)
            self.assertNotIn('Timer {',source)

    def test_native_launch_requires_backend_gate_and_explicit_confirmation(self):
        ui=(QML/'NativeFirmwarePlan.qml').read_text(encoding='utf-8')
        self.assertEqual(ui.count('flashFirmwareComponent('),1)
        self.assertIn('enabled:ack.checked && !planView.locked && !!planView.plan.canFlash',ui)
        self.assertIn('nativeFlashDialog.requestedChip===planView.plan.nextChip',ui)
        self.assertIn('enabled:!planView.locked&&!!planView.plan.canDryRun',ui)
        self.assertIn('enabled:!planView.locked&&!!planView.plan.canInspect',ui)
        self.assertIn('objectName:"dongleFirmwareDialog"',ui)
        self.assertIn('!!planView.plan.canFlash&&planView.plan.nextChip==="dongle"',ui)
        self.assertIn('!!planView.plan.canFlash&&(planView.automatic||planView.plan.nextChip!=="dongle")',ui)
        self.assertIn('!!planView.plan.canDryRun&&planView.plan.nextChip==="dongle"',ui)
        self.assertIn('!!planView.plan.canDryRun&&planView.plan.nextChip!=="dongle"',ui)
        auto=(QML/'FirmwareCatalogPanel.qml').read_text(encoding='utf-8')
        self.assertIn('onNativeTerminalFinished(chip,exitCode)',auto)
        self.assertIn('if(exitCode!==0)',auto)
        self.assertIn('Qt.callLater(panel.prepareChecks)',auto)
        self.assertNotIn('flashFirmwareComponent(',auto)
        original=(QML/'FirmwarePage.qml').read_text(encoding='utf-8')
        self.assertIn('NativeFirmwarePlan {',original)
        self.assertIn('readonly property bool manualExpanded: firmwareTab === 2',original)
        self.assertIn('automaticFirmwareTab',original)
        self.assertIn('legacyFirmwareTab',original)
        self.assertIn('visible: firmware.externalPending',original)
        self.assertIn('firmware.recoverAfterRestart()',original)
