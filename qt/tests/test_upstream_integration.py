"""Offline v0.4.0 contract and catalog boundaries. No device or network."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from vader5qt import firmware, firmware_catalog as cat, native_flasher as native, terminal_worker
from test_firmware import FirmwareTestBase
from test_native_flasher import current_files, wired


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tag='v0.2.0'
        self.commit,pins=cat.UPSTREAM_RELEASES[self.tag]
        base='https://github.com/'+cat.REPOS['upstream']+'/releases/download/'+self.tag+'/'
        self.rows=[dict(name=name, state='uploaded', size=size, digest='sha256:'+sha,
                        browser_download_url=base+name)
                   for name,(sha,size,_,_) in pins.items()]
        self.assets=self.listed(self.rows)

    def listed(self,rows):
        listing=json.dumps([dict(tag_name=self.tag,draft=False,assets=rows)])
        return cat.github_assets('upstream',lambda *_:listing)

    def test_exact_v020_and_shared_rf(self):
        kit=cat.kit_groups(self.assets)[0]
        self.assertEqual(kit['sourceCommit'],'d4e65399ae75634da441c61aa1a1ad5a55b77ba3')
        self.assertTrue(kit['auditedUpstreamRelease'])
        self.assertEqual(kit['missing'],['si-target'])
        self.assertTrue(kit['factoryMirrorAvailable'])
        self.assertEqual({a.role:(a.version,a.size) for a in self.assets},
                         {'main':('7.2.2.8',140076),'rf':('1.0.4.8',27476),'dongle':('0.4.8.5',27124)})
        for a in self.assets:
            self.assertEqual(a.view()['sourceCommit'],self.commit)
            self.assertEqual(a.view()['reviewedPreview'],0)
            if a.role=='rf':
                self.assertEqual(a.sha256,cat.FORK_PREVIEWS['altmugen-0.1.0-lighting.2'][2]['rf'])

    def test_tamper_or_relabel_cannot_inherit_declaration(self):
        for a in self.assets:
            for change in (dict(sha256='0'*64),dict(size=a.size+1),dict(release='v0.1.0'),
                           dict(release='v0.2.1',sidecar_sha='1'*64),dict(source='fork'),
                           dict(name='other.bin'),dict(role='si-target')):
                with self.subTest(asset=a.name,change=change):
                    self.assertFalse(cat.kit_groups([replace(a,**change)])[0]['components'])
        with self.assertRaises(cat.CatalogError):
            self.listed(self.rows+self.rows[:1])

    def test_declaration_only_after_size_and_digest(self):
        data=bytes(256)
        digest=hashlib.sha256(data).hexdigest()
        main=next(a for a in self.assets if a.role=='main')
        test_pin={main.name:(digest,len(data),'main',main.version)}
        with tempfile.TemporaryDirectory() as d,patch.dict(cat.UPSTREAM_RELEASES,{self.tag:(self.commit,test_pin)}):
            a=replace(main,size=len(data),sha256=digest)
            with self.assertRaises(cat.CatalogError):
                cat.download(a,d,lambda *_:b'x'*256)
            self.assertFalse(list(Path(d).iterdir()))
            result=cat.download_kit([a],'upstream',self.tag,[a.url],d,lambda *_:data)
            image=native.classify_file(result['paths'][0])
            self.assertEqual((image.source_commit,image.family),(self.commit,'custom-local'))
            self.assertFalse(image.view()['verified'])
            side=Path(image.path+'.json')
            side.write_text(json.dumps({**json.loads(side.read_text()),'source_commit':'0'*40}))
            with self.assertRaises(native.PlanError):
                native.classify_file(image.path)

    def test_multiple_manual_additions_cannot_mix_kits(self):
        main=next(a for a in self.assets if a.role=='main')
        f=replace(current_files()['main'],family='custom-local',source_commit=self.commit,
                  sha256=main.sha256,size=main.size)
        with patch.object(native,'classify_file',return_value=f):
            for family in ('current','custom-local'):
                with self.assertRaises(native.PlanError):
                    native.group_files({'rf':replace(current_files()['rf'],family=family)},['new'])
            self.assertIn('main',native.group_files({'si-target':current_files()['si-target']},['new']))


class ProtocolTests(FirmwareTestBase):
    def test_verify_and_dry_are_distinct(self):
        f=current_files()['main']
        verified=f'Image: main, {f.size} bytes, CRC {f.crc}\nSHA-256: {f.sha256}\n'
        inspected='Vader 5 Pro F5 at slot A\nMain 7.2.2.8, SI 3.6.0.5, rf 1.0.4.8, active CRC 24040e04\n'
        dry=f'Dry run: would replace Main 7.2.2.8 with the image, CRC {f.crc}. No update requested.'
        text=verified+inspected+dry
        self.assertEqual(native.parse_dry_run(text,f).location,'slot A')
        for wrong in (verified+inspected,verified+text,text+chr(10)+dry,
                      text.replace('would replace Main','would replace RF'),
                      text.replace('rf 1.0.4.8','dongle 1.0.4.8')):
            with self.assertRaises(native.PlanError):
                native.parse_dry_run(wrong,f)

    def finish(self,d,chip,output,code):
        c=firmware.FirmwareController(terminal_state_dir=Path(d)/'active')
        c._native_files=current_files()
        c._native_pending_flash=(chip,'a'*64,wired(rf='1.0.4.8',crc='24040e04'))
        c._external_output=output
        c._terminal_dir.mkdir()
        c._external=c._busy=True
        c._finish_external(code)
        return c

    def test_missing_receipt_never_proves_main_or_si(self):
        with tempfile.TemporaryDirectory() as d:
            for chip in ('main','rf','si','dongle'):
                c=self.finish(d,chip,'',0)
                self.assertIsNone(c._native_postflight)
                self.assertTrue(c.nativePlan['uncertain'])
                self.assertFalse(c.nativePlan['retryStep'])

    def test_unverified_cancelled_return_does_not_offer_si_retry(self):
        with tempfile.TemporaryDirectory() as d:
            for marker in ('','SI_PREWRITE_RETURN_UNVERIFIED backup_saved=true',
                           'SI_PREWRITE_RETURN_VERIFIED backup_saved=false','Starting native Go SI update'):
                c=self.finish(d,'si',marker+'\ncancelled before update mode',1)
                self.assertFalse(c.nativePlan['retryStep'])
                self.assertTrue(c.nativePlan['uncertain'])
            c=self.finish(d,'main','cancelled before update mode',1)
            self.assertTrue(c.nativePlan['retryStep'])
            self.assertFalse(c.nativePlan['canFlash'])

    def test_unknown_si_after_write_never_retries(self):
        with tempfile.TemporaryDirectory() as d:
            c=self.finish(d,'si','Starting native Go SI update\nSI state uncertain: keep power connected, do not retry automatically: error',1)
            plan=c.nativePlan
            self.assertTrue(plan['uncertain'])
            self.assertIn('Не отключайте',plan['siPostwriteResult'])
            self.assertFalse(plan['siPrewriteResult'] or plan['retryStep'] or plan['canFlash'])

    def test_backup_integrity_and_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            c=self.finish(d,'si','remove backup preflight link: Sharing violation',1)
            self.assertTrue(c.nativePlan['retryStep'])
            self.assertFalse(c.nativePlan['canFlash'])
            backup=Path(d)/'backup.bin'
            backup.write_bytes(bytes(524288))
            digest=hashlib.sha256(backup.read_bytes()).hexdigest()
            log=f'Private full SI backup saved and verified: 524288 bytes, SHA-256 {digest}.'
            self.assertTrue(c._si_saved_backup_matches(log,backup))
            backup.write_bytes(b'a'*524288)
            self.assertFalse(c._si_saved_backup_matches(log,backup,allow_private=True))

    def test_windows_parent_count_before_cli(self):
        parent=r'USB\VID_37D7&PID_2401\1'
        child=r'USB\VID_37D7&PID_2401&MI_00\2'
        self.assertTrue(terminal_worker._single_f5_parent([parent.lower(),child]))
        with tempfile.TemporaryDirectory() as d,patch.object(terminal_worker.sys,'platform','win32'), \
                patch.object(terminal_worker.subprocess,'Popen') as launch:
            for ids in ([child],[parent,parent+'2']):
                with patch.object(terminal_worker,'_present_usb_ids',return_value=ids):
                    for verb in ('flash','backup-si'):
                        self.assertEqual(terminal_worker.run_visible(['fake',verb],Path(d)),75)
            launch.assert_not_called()

    def test_native_admin_refusal_keeps_uac_available(self):
        text=('SI requires an elevated Administrator process on Windows. The controller has NOT '
              'been switched to BR23 by this operation. No flash write attempted')
        with tempfile.TemporaryDirectory() as d,patch.object(firmware,'_platform_name',return_value='win32'), \
                patch.object(firmware.FirmwareController,'_windows_si_admin',return_value=False):
            c=self.finish(d,'si',text,1)
            self.assertTrue(c.nativePlan['siAdminNeeded'])
            self.assertFalse(c.nativePlan['uncertain'])
            self.assertFalse(c.nativePlan['canFlash'])
            self.assertFalse(c.nativePlan['retryStep'])

    def test_si_both_directions_require_backup_and_verified_return(self):
        for before,after in (('3.5.1.8','3.6.0.5'),('3.6.0.5','3.5.1.8')):
            old=wired(si=before,rf='1.0.4.8',crc='24040e04')
            target=replace(current_files()['si-target'],version=after)
            output=(f'Image: si, {target.size} bytes, CRC {target.crc}, factory SI {after} (flash payload CRC)\n'
                    f'SHA-256: {target.sha256}\nVader 5 Pro F5 at {old.location}\n'
                    f'Main {old.main}, SI {before}, rf {old.version}, active CRC {old.crc}\n'
                    f'Dry run: SI {before} -> {after}; no update mode entered, no flash written.')
            self.assertEqual(native.parse_dry_run(output,target),old)
            with self.assertRaises(native.PlanError):
                native.parse_dry_run(output.replace('-> '+after,'-> '+before),target)
            done=(f'Native SI {after} written and verified byte-for-byte; preserved all bytes outside the stock firmware range. Restart and verify reported SI version.\n'
                  f'Controller returned at same port, same board, Main {old.main}, SI {after}, RF {old.version}.')
            self.assertTrue(native.confirmed_return(done,'si',target,old))
            self.assertFalse(native.confirmed_return(done.splitlines()[0],'si',target,old))
            self.assertFalse(native.confirmed_return(done.replace(after,before),'si',target,old))

    def test_receiver_and_rf_return_must_match_crc(self):
        for chip in ('rf','dongle'):
            image=current_files()[chip]
            receipt=f'Verified {chip} {image.version} after restart, active CRC {image.crc}'
            self.assertTrue(native.confirmed_return(receipt,chip,image,wired()))
            self.assertFalse(native.confirmed_return(receipt[:-1],chip,image,wired()))
