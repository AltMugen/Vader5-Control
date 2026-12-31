"""Exact v0.5.0 terminal receipts and negatively tested SI safety boundaries."""
from dataclasses import replace
from pathlib import Path
import hashlib
import tempfile
import unittest
from vader5qt import native_flasher as native, firmware
from test_native_flasher import wired, current_files

class V050Receipts(unittest.TestCase):
    def test_return_requires_both_exact_v050_lines(self):
        for before, after in (('3.5.1.7','3.6.0.5'),('3.5.1.8','3.6.0.5'),('3.6.0.5','3.5.1.8'),('3.6.0.5','3.6.0.5')):
            old=wired(si=before,rf='1.0.4.8',crc='24040e04')
            target=replace(current_files()['si-target'],version=after)
            proof=f"SI {after} written and verified byte for byte. The rest of the flash is unchanged."
            unchanged=f"The controller is back at {old.location} unchanged: Main {old.main}, SI {old.si}, RF {old.version}, CRC {old.crc}."
            returned=unchanged if before==after else f"The controller is back: Main {old.main}, SI {after}, RF {old.version}."
            self.assertTrue(native.confirmed_return(proof+'\n'+returned,'si',target,old))
            for bad in (proof,returned,proof+'\n'+returned[:-1],proof+'\n'+returned.replace('RF 1.0.4.8','RF 1.0.2.4'),proof+'\n'+returned+'\nSI_PREWRITE_RETURN_UNVERIFIED backup_saved=true'):
                self.assertFalse(native.confirmed_return(bad,'si',target,old))
            noop=unchanged+'\nSI_NOOP_RETURN_VERIFIED backup_saved=true'
            self.assertEqual(native.confirmed_return(noop,'si',target,old),before==after)
            self.assertFalse(native.confirmed_return(noop+'\nWriting SI. Do not disconnect or interrupt.','si',target,old))

    def test_v050_backup_hash_source_refusal_and_no_reset_on_write(self):
        C=firmware.FirmwareController
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'backup.bin'
            p.write_bytes(b'\x11'*524288)
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            backup=f'SI backup saved and read back: 524288 bytes, SHA-256 {h}.'
            unchanged='The controller is back at usb-port-A unchanged: Main 7.1.5.4, SI 3.5.1.8, RF 1.0.4.8, CRC 24040e04.'
            refusal=f'{backup}\n{unchanged}\nSI_PREWRITE_RETURN_VERIFIED backup_saved=true\nthe flash does not hold factory SI 3.5.1.8; nothing was written'
            self.assertTrue(C._si_saved_backup_matches(backup,p))
            self.assertFalse(C._si_saved_backup_matches(backup.replace(h,'0'*64),p))
            self.assertFalse(C._si_saved_backup_matches(backup+'\n'+backup,p))
            self.assertTrue(C._si_unchanged_return(unchanged))
            self.assertFalse(C._si_unchanged_return(unchanged[:-1]))
            self.assertTrue(C._si_source_rejected(refusal))
            self.assertIn('Исходная SI не распознана',C._si_prewrite_hint(refusal,p))
            self.assertFalse(C._si_prewrite_hint(refusal+'\nWriting SI. Do not disconnect or interrupt.',p))
            pre='the SI loader did not start; nothing was written to flash, no restart was requested: unexpected NOR'
            self.assertIn('Start 8 секунд',C._si_initial_prewrite_failure_hint(pre))
            for post in ('the SI write failed and the flash may be partly written; keep the controller powered and do not retry',
                         'SI was written but could not be verified; keep the controller powered, do not retry and do not restart',
                         'Writing SI. Do not disconnect or interrupt.'):
                self.assertFalse(C._si_initial_prewrite_failure_hint(post+'\n'+pre))
                self.assertNotIn('Start 8 секунд',C._terminal_failure_hint('si',post+'\n'+pre))
            admin='SI needs an elevated process on Windows: run the terminal as administrator and retry; the controller was not switched to BR23 mode and nothing was written to flash'
            self.assertTrue(C._si_admin_refusal(admin))
            self.assertFalse(C._si_admin_refusal('Controller identified. Switching the SI chip to BR23 mode for the backup; nothing is written yet.\n'+admin))
