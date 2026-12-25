"""Explicit palette-only SI source workflow; synthetic fixtures, no device."""
from pathlib import Path
import tempfile
import hashlib
import time
from unittest.mock import patch, Mock
from vader5qt import native_flasher as native, firmware, firmware_catalog as catalog
from test_firmware import FirmwareTestBase
from test_native_flasher import artifact, wired


class CompatibleSourceTests(FirmwareTestBase):
    def fixtures(self,root):
        a=root/'stock3605.ufw';b=root/'stock3518.ufw'
        a.write_bytes(b'factory3605 fixture');b.write_bytes(b'factory3518 fixture')
        ha=hashlib.sha256(a.read_bytes()).hexdigest();hb=hashlib.sha256(b.read_bytes()).hexdigest()
        pins={ha:('si-target','3.6.0.5',a.stat().st_size,'fake','current'),hb:('si-target','3.5.1.8',b.stat().st_size,'fake','legacy')}
        return a,b,ha,hb,pins

    def test_explicit_same_version_restore_and_standard_dry_run(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a,b,ha,hb,pins=self.fixtures(root)
            with patch.dict(native.KNOWN,pins),patch.object(native,'FACTORY_SI3605_HASH',ha),patch.object(native,'FACTORY_SI3518_HASH',hb):
                f=native.classify_file(str(a));loader=artifact('loader','BR23','loader')
                current=wired('7.1.5.4','3.6.0.5','1.0.4.8','24040e04')
                files={'si-target':f,'loader':loader}
                self.assertEqual(native.make_plan(files,current)[0][0]['status'],'matched')
                self.assertEqual(native.make_plan(files,current,compatible_restore=True)[0][0]['status'],'ready')
                self.assertEqual(native.make_plan({'si-target':f},current,compatible_restore=True)[1],['loader'])
                self.assertEqual(native.make_plan(files,wired('7.2.2.8','3.6.0.5','1.0.4.8','24040e04'),compatible_restore=True)[0][0]['status'],'matched')
                c=firmware.FirmwareController(terminal_state_dir=root/'external');c._native_files=files;c._native_identity=current;c._native_inspected_at=time.monotonic();c._binary={'sha256':'pin'}
                c._native_dry=('old',)
                self.assertFalse(c.nativePlan['compatibleEnabled']);self.assertTrue(c.nativePlan['compatibleEligible'])
                c.setCompatibleSI(True);self.assertEqual(c._compatible_source,f);self.assertIsNone(c._native_dry)
                self.assertEqual(c.nativePlan['nextChip'],'si');self.assertTrue(c.nativePlan['compatibleReady'])
                self.assertIn('--compatible-lighting-source',native.dry_args('si',f,c._compatible_source))
                self.assertNotIn('--compatible-lighting-source',native.dry_args('si',f))
                args=native.flash_args('si',f,files,root/'new.bin',c._compatible_source)
                self.assertEqual(Path(args[args.index('--source')+1]).resolve(),a.resolve())
                self.assertNotIn('--compatible-lighting-source',native.flash_args('si',f,files,root/'new.bin'))
                with self.assertRaises(native.PlanError):native.classify_compatible_reference(str(b))
                c.setCompatibleSI(False);self.assertIsNone(c._compatible_source);self.assertFalse(c.nativePlan['compatibleEnabled'])
                self.assertEqual(c.nativePlan['stages'][0]['status'],'matched')
                c._native_identity=wired('7.2.2.8','3.6.0.5','1.0.4.8','24040e04')
                c.setCompatibleSI(True);self.assertFalse(c.nativePlan['compatibleEnabled'])

    def test_reference_is_staged_and_reverified_not_mutable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a,b,ha,hb,pins=self.fixtures(root)
            loader=root/'loader.bin';loader.write_bytes(b'loader fixture');lh=hashlib.sha256(loader.read_bytes()).hexdigest()
            pins[lh]=('loader','BR23',loader.stat().st_size,'','loader')
            binary=root/'native.exe';binary.write_bytes(b'fake exe')
            binrow={'path':str(binary),'sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'size':binary.stat().st_size}
            with patch.dict(native.KNOWN,pins),patch.object(native,'FACTORY_SI3605_HASH',ha),patch.object(native,'FACTORY_SI3518_HASH',hb):
                ref=native.classify_compatible_reference(str(a));target=native.classify_file(str(b));lf=native.classify_file(str(loader))
                dir1=root/'stage1';dir1.mkdir()
                _,staged=native.stage_command_files(binrow,'si',{'si-target':target,'loader':lf},dir1,compatible_source=ref)
                copied=staged['si-factory-reference']
                self.assertEqual(Path(copied.path).read_bytes(),a.read_bytes())
                self.assertNotEqual(copied.path,ref.path)
                self.assertIn(copied.path,native.flash_args('si',staged['si-target'],staged,root/'backup',copied))
                a.write_bytes(b'changed source')
                dir2=root/'stage2';dir2.mkdir()
                with self.assertRaises(native.PlanError):
                    native.stage_command_files(binrow,'si',{'si-target':target,'loader':lf},dir2,compatible_source=ref)

    def test_legacy_opt_in_pulls_exact_source_and_cancel_does_not_arm(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a,b,ha,hb,pins=self.fixtures(root)
            with patch.dict(native.KNOWN,pins),patch.object(native,'FACTORY_SI3605_HASH',ha),patch.object(native,'FACTORY_SI3518_HASH',hb):
                f=native.classify_file(str(b));c=firmware.FirmwareController(terminal_state_dir=root/'external')
                c._native_files={'si-target':f,'loader':artifact('loader','BR23','loader')};c._native_identity=wired('7.1.5.4','3.6.0.5','1.0.4.8','24040e04');c._native_inspected_at=time.monotonic()
                with patch.object(catalog,'download',return_value={'path':str(a)}) as download:
                    c.setCompatibleSI(True)
                    end=time.monotonic()+3
                    while c._compatible_loading and time.monotonic()<end:self.app.processEvents();time.sleep(.02)
                    self.assertFalse(c._compatible_loading);self.assertTrue(c.nativePlan['compatibleReady'])
                    self.assertEqual(c._compatible_source.sha256,ha)
                    self.assertEqual(download.call_args.args[0].sha256,catalog.FACTORY_SI_HASH)
                c.clearFirmwareFiles();self.assertFalse(c.nativePlan['compatibleEnabled'])
                c._native_files={'si-target':f};c._native_identity=wired('7.1.5.4','3.6.0.5','1.0.4.8','24040e04');c._native_inspected_at=time.monotonic()
                import threading
                gate=threading.Event()
                with patch.object(catalog,'download',side_effect=lambda *_:(gate.wait(2),{'path':str(a)})[1]):
                    c.setCompatibleSI(True);c.cancelSILoader();gate.set()
                    end=time.monotonic()+3
                    while c._compatible_loading and time.monotonic()<end:self.app.processEvents();time.sleep(.02)
                    self.assertFalse(c.nativePlan['compatibleEnabled']);self.assertIsNone(c._compatible_source)
                    self.assertFalse(c.nativePlan['canFlash'])
