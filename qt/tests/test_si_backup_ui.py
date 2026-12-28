"""Read-only GUI orchestration tests: no USB, no child or sudo launched."""
import tempfile,time,hashlib,json
from pathlib import Path
from unittest import TestCase,mock
from PySide6.QtCore import QCoreApplication
from vader5qt import native_flasher as native,firmware

class SIBackupTests(TestCase):
    def setUp(self):
        self.app=QCoreApplication.instance() or QCoreApplication([])
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fw=firmware.FirmwareController(terminal_state_dir=self.root/'active')
        self.addCleanup(self.fw._external_timer.stop)
        self.loader=self.root/'loader.bin';self.loader.write_bytes(b'fake-pinned-loader')
        self.digest=hashlib.sha256(self.loader.read_bytes()).hexdigest()
        self.bin=self.root/'fake';self.bin.write_bytes(b'fake-cli');self.bin.chmod(0o700)
        self.bin_hash=hashlib.sha256(self.bin.read_bytes()).hexdigest()
        self.fw._binary={'path':str(self.bin),'sha256':self.bin_hash,'size':self.bin.stat().st_size}
        known=mock.patch.dict(native.KNOWN,{self.digest:('loader','BR23',len(self.loader.read_bytes()),'', 'loader')});known.start();self.addCleanup(known.stop)
        self.fw._backup_loader=native.classify_file(str(self.loader))
        patch=mock.patch.dict(native.PINNED_BINARY,{'linux':self.bin_hash,'win32':self.bin_hash});patch.start();self.addCleanup(patch.stop)
        self.identity('7.1.5.4','3.5.1.8')
    def identity(self,main,si,rf='1.0.4.8',kind='rf'):
        self.fw._native_identity=native.Identity('port',kind,main,si,rf,'crc')
        self.fw._native_inspected_at=time.monotonic()
    def test_identity_gates_and_legacy_mismatch(self):
        self.assertTrue(self.fw.siBackup['ready'])
        self.identity('7.1.5.4','3.5.1.7');self.assertTrue(self.fw.siBackup['ready'])
        self.identity('7.2.2.8','3.5.1.7');self.assertFalse(self.fw.siBackup['ready'])
        self.identity('7.1.5.4','3.5.1.7',rf='1.0.2.4');self.assertFalse(self.fw.siBackup['ready'])
        self.identity('7.2.2.8','3.5.1.8');self.assertFalse(self.fw.siBackup['ready'])
        f=native.FirmwareFile('si-target','/tmp/si','si','a'*64,10,'3.5.1.8','crc','legacy')
        stages,_,_=native.make_plan({'si-target':f},self.fw._native_identity)
        self.assertEqual(stages[0]['status'],'blocked')
        rf=native.FirmwareFile('rf','/tmp/rf','rf','b'*64,10,'1.0.4.8','crc','current')
        stages,_,_=native.make_plan({'rf':rf},self.fw._native_identity)
        self.assertEqual(stages[0]['status'],'blocked');self.assertEqual(stages[0]['chip'],'si')
        self.identity('7.1.5.4','3.5.1.8');stages,_,_=native.make_plan({'si-target':f},self.fw._native_identity)
        self.assertEqual(stages[0]['status'],'matched')
        self.identity('7.1.5.4','3.5.1.8',rf='1.0.2.4');self.assertFalse(self.fw.siBackup['ready'])
        self.identity('7.1.5.4','3.5.1.8',kind='dongle');self.assertFalse(self.fw.siBackup['ready'])
    def test_nonadmin_no_mode_entry_or_launch(self):
        with mock.patch.object(firmware,'_platform_name',return_value='win32'), mock.patch.object(self.fw,'_windows_si_admin',return_value=False),mock.patch.object(self.fw,'_launch_external') as launch:
            self.fw.startSIBackup('test.bin',False)
            launch.assert_not_called();self.assertIn('не переключено',self.fw.siBackup['status']);self.assertFalse(self.fw.externalPending)
    def test_current_requires_optin_and_path_guards(self):
        self.identity('7.2.2.8','3.6.0.5')
        with mock.patch.object(self.fw,'_launch_external') as launch:
            self.fw.startSIBackup('yes.bin',False);self.fw.startSIBackup('../bad.bin',True)
            launch.assert_not_called()
    def test_mock_terminal_success_and_failure(self):
        with mock.patch.object(firmware,'_platform_name',return_value='linux'),mock.patch.object(firmware,'_which',return_value='/usr/bin/sudo'),mock.patch.object(firmware,'find_linux_terminal',return_value=['terminal']),mock.patch.object(firmware,'_spawn_detached') as spawn,mock.patch.object(self.fw,'_native_check_artifacts'):
            self.fw.startSIBackup('good.bin',False)
            self.assertTrue(self.fw.externalPending);argv=spawn.call_args.args[0];self.assertIn('backup-si',argv);self.assertNotIn('flash',argv);self.assertNotIn('--current-main',argv)
            marker=self.fw._active_marker();output=Path(marker['si_backup']);output.write_bytes(b'a'*524288)
            (self.root/'active'/'output.log').write_text(f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {hashlib.sha256(output.read_bytes()).hexdigest()}.\nOriginal controller returned at port')
            (self.root/'active'/'done.json').write_text(json.dumps({'token':marker['token'],'exit_code':0}))
            self.fw._poll_external();self.assertFalse(self.fw.externalPending);self.assertIn('сохранена и проверена',self.fw.siBackup['status']);self.assertTrue(output.exists())
            self.identity('7.1.5.4','3.5.1.8');self.fw.startSIBackup('bad.bin',False);marker=self.fw._active_marker()
            (self.root/'active'/'output.log').write_text('Access denied')
            (self.root/'active'/'done.json').write_text(json.dumps({'token':marker['token'],'exit_code':1}));self.fw._poll_external();self.assertFalse(self.fw.siBackup['ready']);self.assertIn('не подтверждено',self.fw.siBackup['status']);self.assertFalse(Path(marker['si_backup']).exists())
    def test_existing_file_refused_before_launch(self):
        output=Path(self.fw.siBackup['directory'])/'existing.bin'
        output.parent.mkdir(mode=0o700)
        output.write_bytes(b'keep')
        with mock.patch.object(self.fw,'_windows_si_admin',return_value=True),mock.patch.object(self.fw,'_native_check_artifacts'),mock.patch.object(self.fw,'_launch_external') as launch:
            self.fw.startSIBackup(output.name,False)
            launch.assert_not_called()
        self.assertIn('Выберите другое имя',self.fw.siBackup['status'])
        self.assertEqual(output.read_bytes(),b'keep')
        self.assertFalse(self.fw.siBackup['output'])
        self.assertTrue(self.fw.siBackup['ready'])

    def test_backup_destination_failures_are_before_entry(self):
        for error,reason in (
            ('backup destination already exists or could not be checked','новое имя'),
            ('backup directory must support exclusive atomic publication: not supported','жёстких ссылок'),
            ('remove backup preflight link: Sharing violation','удалить тестовую ссылку'),
        ):
            with self.subTest(error=error):
                self.fw._si_backup_pending=str(self.root/'new.bin')
                self.fw._terminal_dir.mkdir()
                self.fw._external_output=error
                self.fw._finish_external(1)
                self.assertIn(reason,self.fw.siBackup['status'])
                self.assertFalse(self.fw.siBackup['output'])
                self.assertEqual(self.fw.siBackup['log'],error)
                self.assertFalse(self.fw.nativePlan['uncertain'])
                self.assertFalse(self.fw.siBackup['ready'])
                self.assertIn(reason,self.fw._si_initial_prewrite_failure_hint(error))
                for evidence in ('Switching to BR23','entering BR23','Starting native Go SI update','SI_PREWRITE_RETURN_UNVERIFIED backup_saved=false'):
                    self.assertFalse(self.fw._si_backup_preflight_hint(evidence+'\n'+error))

    def test_saved_backup_is_distinct_from_confirmed_return(self):
        output=self.root/'good.bin'
        output.write_bytes(bytes(524288))
        digest=hashlib.sha256(output.read_bytes()).hexdigest()
        self.fw._si_backup_pending=str(output)
        self.fw._terminal_dir.mkdir()
        self.fw._external_output=f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {digest}.\nbackup saved, but normal controller return not verified'
        self.fw._finish_external(1)
        self.assertEqual(self.fw.siBackup['output'],str(output))
        self.assertIn('Возврат геймпада не подтверждён',self.fw.siBackup['status'])
        self.assertTrue(self.fw.nativePlan['uncertain'])
        self.assertFalse(self.fw.siBackup['ready'])

    def test_launch_error_no_retry(self):
        with mock.patch.object(firmware,'_platform_name',return_value='linux'),mock.patch.object(firmware,'_which',return_value='/usr/bin/sudo'),mock.patch.object(firmware,'find_linux_terminal',return_value=['terminal']),mock.patch.object(firmware,'_spawn_detached',side_effect=OSError('cancelled')) as spawn,mock.patch.object(self.fw,'_native_check_artifacts'):
            self.fw.startSIBackup('cancel.bin',False)
            spawn.assert_called_once();self.assertFalse(self.fw.externalPending);self.assertFalse((self.root/'active').exists());self.assertEqual(self.fw.siBackup['status'],'cancelled')
