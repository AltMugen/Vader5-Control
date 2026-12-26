"""Read-only restart handoff and mocked OS UAC, no actual elevation."""
from pathlib import Path
import tempfile
import os
import sys
import subprocess
import time
import unittest
from unittest.mock import PropertyMock, patch,Mock
from vader5qt import elevation, firmware, native_flasher as native
from test_native_flasher import current_files,wired
from test_firmware import FirmwareTestBase


class TicketTests(unittest.TestCase):
    def test_cancel_and_failure_leaves_no_ticket(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);launcher=root/'Vader5-Control.exe';path=str(root/'Main.bin')
            def cancel(exe,pid,token):
                self.assertEqual(exe,launcher)
                obj=elevation.read_ticket(root,pid,token)
                self.assertEqual(obj['files'],[path])
                self.assertNotIn('identity',obj);self.assertNotIn('dryRun',obj)
                return False
            self.assertFalse(elevation.request_restart(root,launcher,'automatic',[path],launch=cancel))
            self.assertFalse(list(root.iterdir()))
            with self.assertRaises(OSError):
                elevation.request_restart(root,launcher,'manual',[path],launch=Mock(side_effect=OSError('failure')))
            self.assertFalse(list(root.iterdir()))

    def test_success_and_strict_ticket_validation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);launcher=root/'Vader5-Control.exe';captured=[]
            self.assertTrue(elevation.request_restart(root,launcher,'backup',[],str(root/'loader'),launch=lambda exe,pid,token:captured.append((pid,token)) or True))
            pid,token=captured[0]
            self.assertEqual(elevation.parse_args(['--elevated-restart',str(pid),token]),(pid,token))
            ticket=elevation.read_ticket(root,pid,token)
            self.assertEqual(ticket['mode'],'backup')
            self.assertEqual(ticket['backupLoader'],str(root/'loader'))
            for args in (['--elevated-restart','0',token],['--elevated-restart',str(pid),token+'x'],['--elevated-restart',str(pid),'../../evil'],['--elevated-restart',str(pid),token,'--self-test']):
                with self.assertRaises(ValueError):elevation.parse_args(args)
            with self.assertRaises(ValueError):elevation.read_ticket(root,pid+1,token)
            with patch.object(elevation.time,'time',return_value=time.time()+elevation.MAX_AGE+1):
                with self.assertRaises(ValueError):elevation.read_ticket(root,pid,token)

    @unittest.skipUnless(os.name=='nt','Windows process wait integration')
    def test_wait_for_old_python_pid_is_bounded(self):
        child=subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(.5)'])
        try:
            self.assertFalse(elevation.wait_for_pid(child.pid,20))
            self.assertTrue(elevation.wait_for_pid(child.pid,5000))
            child.wait(timeout=5)
        finally:
            if child.poll() is None:child.terminate();child.wait(timeout=5)

    def test_trusted_launcher_only_exact_packaged_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'runtime').mkdir();exe=root/'runtime/python.exe';exe.touch();launcher=root/'Vader5-Control.exe';launcher.touch()
            self.assertIsNone(elevation.trusted_launcher(root,exe))
            (root/'BUILD-COMMIT').write_text('0'*40)
            self.assertEqual(elevation.trusted_launcher(root,exe).resolve(),launcher.resolve())
            self.assertIsNone(elevation.trusted_launcher(root,root/'other.exe'))


class ControllerRestartTests(FirmwareTestBase):
    def test_linux_si_notice_is_contextual_and_not_usb2_requirement(self):
        with tempfile.TemporaryDirectory() as d,patch.object(firmware,'_platform_name',return_value='linux'),patch.object(native,'platform_supported',return_value=True):
            c=firmware.FirmwareController(terminal_state_dir=Path(d)/'state')
            self.assertFalse(c.nativePlan['siNotice'])
            c._native_files=current_files();c._native_identity=wired(rf='1.0.4.8',crc='24040e04');c._native_inspected_at=time.monotonic()
            self.assertIn('другой USB-порт',c.nativePlan['siNotice'])
            self.assertNotIn('2.0',c.nativePlan['siNotice'])
            self.assertIn('sudo',c.nativePlan['siConfirmationNotice'])
            self.assertIn('свободная USB-шина',c.nativePlan['siConfirmationNotice'])

    def test_native_initial_prewrite_failures_remain_distinct(self):
        messages=(
            'pre-write SI storage not ready; public RAM loader not established; no flash erase/program, automatic reset not attempted: error31',
            'pre-write SI loader preparation failed; no flash erase/program, automatic reset not attempted: xfer',
            'pre-write SI read failed; no erase/program, automatic reset not attempted: mismatch',
            'post-confirmation SI recheck failed; no flash erase/program, automatic reset not attempted: transport error',
        )
        hint=firmware.FirmwareController._si_initial_prewrite_failure_hint
        for output in messages:
            msg=hint(output)
            self.assertIn('Запись не началась',msg)
            self.assertIn('BR23 мог остаться активен',msg)
            self.assertIn('Start 8 секунд',msg)
            self.assertNotIn('Геймпад вернулся',msg)
            self.assertEqual(firmware.FirmwareController._terminal_failure_hint('si',output),msg)
            self.assertFalse(hint('Starting native Go SI update\n'+output))
            self.assertFalse(hint('SI state uncertain\n'+output))
            self.assertFalse(hint(output+'\nSI_PREWRITE_RETURN_VERIFIED backup_saved=true'))
        self.assertFalse(hint('error31'))
        self.assertFalse(hint('no flash erase/program'))
        self.assertFalse(hint('SI changed or readback failed after confirmation; no writes; automatic reset not attempted'))

    def test_isolation_refusal_preserves_kit_on_fresh_alternate_port(self):
        import json
        from dataclasses import replace
        output='Verified original wired F5 and source versions. Switching to BR23 for backup and review; no flash write yet.\nSI entry requires a USB bus with only the controller and its upstream hubs: disconnect the other devices of this bus or use a port of another USB host controller (an extra hub does not help)'
        hint=firmware.FirmwareController._si_initial_prewrite_failure_hint
        self.assertIn('режим загрузчика не включался',hint(output))
        self.assertIn('другой USB-порт',hint(output))
        self.assertNotIn('Start 8',hint(output))
        self.assertFalse(hint('Starting native Go SI update\n'+output))
        self.assertFalse(hint(output+'\nprogram finished'))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=firmware.FirmwareController(terminal_state_dir=root/'external')
            c._native_files=current_files();identity=wired(rf='1.0.4.8',crc='24040e04')
            c._native_completed={'fixture':('digest',identity.location,'done')}
            c._native_pending_flash=('si',c._native_files['si-target'].sha256,identity)
            files=dict(c._native_files)
            c._external_output=output
            c._terminal_dir.mkdir();(c._terminal_dir/'active.json').write_text(json.dumps({'token':'fixture'}))
            c._external=c._busy=True;c._native_dry='obsolete'
            c._finish_external(1)
            self.assertTrue(c.nativePlan['retryStep']);self.assertFalse(c.nativePlan['canFlash'])
            self.assertEqual(c._native_files,files);self.assertIsNone(c._native_dry)
            with patch.object(firmware.FirmwareController,'nativePlan',new_callable=PropertyMock,return_value={'canInspect':True}),patch.object(c,'_native_process') as process:
                c.retryFirmwareStep();process.assert_called_once_with('native-inspect',['inspect'])
            c._native_verified_identity(replace(identity,location='other-port',crc='00000000'))
            self.assertTrue(c._native_uncertain);self.assertTrue(c.nativePlan['retryStep'])
            self.assertIsNone(c._native_identity);self.assertFalse(c.nativePlan['canFlash'])
            with patch.object(firmware.FirmwareController,'nativePlan',new_callable=PropertyMock,return_value={'canInspect':True}),patch.object(c,'_native_process') as process:
                c.retryFirmwareStep();process.assert_called_once_with('native-inspect',['inspect'])
            c._native_verified_identity(replace(identity,location='other-port'))
            self.assertFalse(c._native_uncertain);self.assertFalse(c.nativePlan['retryStep'])
            self.assertNotIn('fixture',c._native_completed)
            self.assertFalse(c.nativePlan['canFlash']);self.assertIsNone(c._native_dry)
            self.assertEqual(c._native_files,files)

    def test_initial_prewrite_terminal_requires_explicit_same_identity_retry(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=firmware.FirmwareController(terminal_state_dir=root/'external')
            c._native_files=current_files();identity=wired(rf='1.0.4.8',crc='24040e04')
            c._native_pending_flash=('si',c._native_files['si-target'].sha256,identity)
            c._external_output='pre-write SI storage not ready; public RAM loader not established; no flash erase/program, automatic reset not attempted: error31'
            c._terminal_dir.mkdir();(c._terminal_dir/'active.json').write_text(json.dumps({'token':'fixture'}))
            c._external=c._busy=True
            completed=[];c.nativeTerminalFinished.connect(lambda chip,code:completed.append((chip,code)))
            c._finish_external(1)
            self.assertEqual(completed,[('si',1)])
            self.assertFalse(c.nativePlan['canFlash']);self.assertTrue(c._native_uncertain)
            self.assertIn('Запись не началась',c.nativePlan['siPrewriteResult'])
            self.assertNotIn('Геймпад вернулся',c.nativePlan['siPrewriteResult'])
            self.assertFalse(c.nativePlan['warnings'])
            self.assertTrue(c.nativePlan['retryStep'])
            c.clearFirmwareFiles();self.assertFalse(c.nativePlan['siPrewriteResult'])

    def test_postwrite_failure_advice_never_suggests_reset_or_repeat(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=firmware.FirmwareController(terminal_state_dir=root/'external')
            c._native_files=current_files();identity=wired(rf='1.0.4.8',crc='24040e04')
            c._native_pending_flash=('si',c._native_files['si-target'].sha256,identity)
            output='Starting native Go SI update\nprogram finished but postflight verification failed; keep power connected, do not retry writes or reset: error31'
            c._external_output=output
            c._terminal_dir.mkdir();(c._terminal_dir/'active.json').write_text(json.dumps({'token':'fixture'}))
            c._external=c._busy=True
            completed=[];c.nativeTerminalFinished.connect(lambda chip,code:completed.append((chip,code)))
            c._finish_external(1)
            msg=c.nativePlan['siPostwriteResult'];self.assertIn('итоговая сверка не подтверждена',msg);self.assertIn('Не отключайте',msg)
            self.assertNotIn('Start 8',msg);self.assertFalse(c.nativePlan['siPrewriteResult'])
            self.assertFalse(c.nativePlan['canFlash']);self.assertEqual(completed,[('si',1)])
            self.assertTrue(c._native_uncertain);self.assertFalse(c.nativePlan['warnings']);self.assertFalse(c.nativePlan['retryStep'])
            self.assertEqual(firmware.FirmwareController._terminal_failure_hint('si',output),msg)
            c.clearFirmwareFiles();self.assertFalse(c.nativePlan['siPostwriteResult'])

    def test_exact_prewrite_return_requires_marker_and_backup_evidence(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            backup=Path(d)/'backup.bin';backup.write_bytes(b'\x00'*524288)
            digest=hashlib.sha256(backup.read_bytes()).hexdigest()
            evidence=f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {digest}.\nOriginal controller returned at fixture: versions unchanged.\nSI_PREWRITE_RETURN_VERIFIED backup_saved=true\nphysical flash does not match pinned SHA-256; no writes'
            hint=firmware.FirmwareController._si_prewrite_hint
            self.assertIn('Исходная SI не распознана',hint(evidence,str(backup)))
            self.assertIn('бэкап сохранён',hint(evidence,str(backup)))
            self.assertIn('Возврат геймпада не подтверждён',hint(evidence.replace('RETURN_VERIFIED','RETURN_UNVERIFIED'),str(backup)))
            self.assertIn('отменена',hint(evidence.replace('physical flash does not match pinned SHA-256; no writes','cancelled confirmation'),str(backup)))
            self.assertIn('бэкап не подтверждён',hint(evidence,str(backup)+'-missing'))
            self.assertEqual(hint('physical flash does not match pinned SHA-256',str(backup)),'')
            self.assertEqual(hint(evidence+'\nStarting native Go SI update',str(backup)),'')
            self.assertEqual(hint(evidence+'\nSI_PREWRITE_RETURN_UNVERIFIED backup_saved=true',str(backup)),'')
            backup.write_bytes(b'changed')
            self.assertIn('бэкап не подтверждён',hint(evidence,str(backup)))

    def test_verified_refusal_terminal_nonzero_requires_regroup(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=firmware.FirmwareController(terminal_state_dir=root/'active')
            c._native_files=current_files()
            identity=wired(rf='1.0.4.8',crc='24040e04')
            c._native_pending_flash=('si',c._native_files['si-target'].sha256,identity)
            backup=root/'backup.bin';backup.write_bytes(b'\x00'*524288);digest=hashlib.sha256(backup.read_bytes()).hexdigest()
            c._native_pending_backup=str(backup)
            c._external_output=f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {digest}.\nOriginal controller returned at fixture: unchanged.\nSI_PREWRITE_RETURN_VERIFIED backup_saved=true\nphysical flash does not match pinned SHA-256; no writes'
            c._terminal_dir.mkdir();(c._terminal_dir/'active.json').write_text(json.dumps({'token':'fixture'}))
            c._external=c._busy=True
            completed=[];c.nativeTerminalFinished.connect(lambda chip,code:completed.append((chip,code)))
            c._finish_external(1)
            self.assertEqual(completed,[('si',1)])
            self.assertFalse(c.externalPending);self.assertFalse(c.nativePlan['canFlash'])
            self.assertTrue(c._native_uncertain);self.assertIsNone(c._native_postflight)
            self.assertIn('Геймпад вернулся',c.nativePlan['siPrewriteResult'])
            self.assertEqual(c.nativePlan['message'],c.nativePlan['siPrewriteResult']);self.assertFalse(c.nativePlan['retryStep'])
            c.clearFirmwareFiles()
            self.assertFalse(c.nativePlan['siPrewriteResult'])

    def test_cancelled_si_retry_preserves_kit_and_requires_same_identity(self):
        import hashlib,json
        from dataclasses import replace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=firmware.FirmwareController(terminal_state_dir=root/'external')
            c._native_files=current_files()
            identity=wired(rf='1.0.4.8',crc='24040e04')
            c._native_pending_flash=('si',c._native_files['si-target'].sha256,identity)
            files=dict(c._native_files)
            backup=root/'backup.bin';backup.write_bytes(b'\x00'*524288)
            digest=hashlib.sha256(backup.read_bytes()).hexdigest()
            c._native_pending_backup=str(backup)
            c._external_output=f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {digest}.\nOriginal controller returned at fixture: unchanged.\nSI_PREWRITE_RETURN_VERIFIED backup_saved=true\ncancelled confirmation; no flash erase/program'
            c._terminal_dir.mkdir();(c._terminal_dir/'active.json').write_text(json.dumps({'token':'fixture'}))
            c._external=c._busy=True;c._native_dry='obsolete'
            c._finish_external(1)
            self.assertTrue(c.nativePlan['retryStep']);self.assertFalse(c.nativePlan['canFlash'])
            self.assertEqual(c._native_files,files);self.assertIsNone(c._native_dry)
            with patch.object(firmware.FirmwareController,'nativePlan',new_callable=PropertyMock,return_value={'canInspect':True}),patch.object(c,'_native_process') as process:
                c.retryFirmwareStep();process.assert_called_once_with('native-inspect',['inspect'])
            c._native_verified_identity(replace(identity,location='other-port'))
            self.assertTrue(c._native_uncertain);self.assertTrue(c.nativePlan['retryStep'])
            self.assertIsNone(c._native_identity);self.assertFalse(c.nativePlan['canFlash'])
            with patch.object(firmware.FirmwareController,'nativePlan',new_callable=PropertyMock,return_value={'canInspect':True}),patch.object(c,'_native_process') as process:
                c.retryFirmwareStep();process.assert_called_once_with('native-inspect',['inspect'])
            c._native_verified_identity(identity)
            self.assertFalse(c._native_uncertain);self.assertFalse(c.nativePlan['retryStep'])
            self.assertFalse(c.nativePlan['canFlash']);self.assertIsNone(c._native_dry)
            self.assertEqual(c._native_files,files)

    def test_cancel_and_busy_guard_preserve_selection(self):
        with tempfile.TemporaryDirectory() as d,patch.object(firmware,'_platform_name',return_value='win32'),patch.object(native,'platform_supported',return_value=True),patch.object(firmware.FirmwareController,'_windows_si_admin',return_value=False):
            c=firmware.FirmwareController(terminal_state_dir=Path(d)/'state')
            c._native_files=current_files();c._native_identity=wired(rf='1.0.4.8',crc='24040e04');c._native_inspected_at=time.monotonic()
            c._admin_restart_callback=Mock(return_value=False)
            orig=dict(c._native_files);identity=c._native_identity
            self.assertTrue(c.nativePlan['siAdminNeeded']);self.assertFalse(c.nativePlan['canFlash'])
            with patch.object(c,'_native_process') as process,patch.object(c,'_native_launch_flash') as flash:
                c.restartAsAdministrator('automatic')
                c._admin_restart_callback.assert_called_once_with('automatic')
                self.assertEqual(c._native_files,orig);self.assertEqual(c._native_identity,identity);self.assertIn('отменён',c.nativePlan['adminRestartStatus'])
                c._busy=True;c.restartAsAdministrator('automatic');c._busy=False
                c._external=True;c.restartAsAdministrator('automatic');c._external=False
                c._native_uncertain=True;c.restartAsAdministrator('automatic');c._native_uncertain=False
                self.assertEqual(c._admin_restart_callback.call_count,1)
                c.restartAsAdministrator('backup');self.assertEqual(c._admin_restart_callback.call_count,2)
                process.assert_not_called();flash.assert_not_called()
