"""Offline planner and synthetic CLI exercises. No device or terminal launched."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from vader5qt import native_flasher as native, firmware
from test_firmware import FirmwareTestBase


def artifact(role,version="1.0.4.8",family="current",crc="12345678"):
    return native.FirmwareFile(role,"/tmp/"+role,role,"a"*64,20,version,crc,family)


def current_files():
    return {
        "main":artifact("main","7.2.2.8"),
        "rf":artifact("rf","1.0.4.8",crc="24040e04"),
        "si-source":artifact("si-source","3.5.1.8","source"),
        "si-target":artifact("si-target","3.6.0.5"),
        "loader":artifact("loader","BR23","loader"),
        "dongle":artifact("dongle","0.4.8.5",crc="f595a2b1"),
    }


def wired(main="7.1.5.4",si="3.5.1.8",rf="1.0.2.4",crc="29fee9d3"):
    return native.Identity("usb-port-A","rf",main,si,rf,crc)


class PlannerTests(unittest.TestCase):
    def test_native_flasher_release_pins(self):
        root=Path(__file__).resolve().parents[2]
        for platform_name in ("linux", "win32"):
            path=native.bundled_binary_path(platform_name)
            self.assertIn(native.PLATFORM_COMMIT[platform_name][:7],path.name)
            self.assertRegex(native.PINNED_BINARY[platform_name],r"^[a-f0-9]{64}$")
            if (root/"BUILD-COMMIT").is_file():
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),native.PINNED_BINARY[platform_name])
                stamp="SOURCE-COMMIT-WINDOWS.txt" if platform_name=="win32" else "SOURCE-COMMIT.txt"
                self.assertEqual((path.parent/stamp).read_text().strip(),native.PLATFORM_COMMIT[platform_name])
            else:
                for script in (root/"packaging/bundle.sh",root/"qt/build-native-flasher.sh"):
                    text=script.read_text()
                    self.assertIn(path.name,text)
                    self.assertIn(native.PINNED_BINARY[platform_name],text)

    def test_platform_pins_reject_old_and_cross_platform_binaries(self):
        old_win="9c16339fbd01b45aca66190f3b4dc41016f7006937383a5078d24823b0901855"
        old_linux="d0da477611c4a094f28dc1de78b6735bd27518a9776e31a38b4ca23a291c6033"
        with patch.object(native.platform,"machine",return_value="AMD64"):
            self.assertFalse(native.binary_pinned({"sha256":old_linux},"linux"))
            self.assertTrue(native.binary_pinned({"sha256":native.PINNED_BINARY["linux"]},"linux"))
            self.assertFalse(native.binary_pinned({"sha256":old_win},"win32"))
            self.assertTrue(native.binary_pinned({"sha256":native.PINNED_BINARY["win32"]},"win32"))
            self.assertFalse(native.binary_pinned({"sha256":native.PINNED_BINARY["win32"]},"linux"))

    def test_exact_upgrade_order_and_missing_si_artifacts(self):
        files=current_files()
        stages,missing,_=native.make_plan(files,wired())
        self.assertEqual([x["chip"] for x in stages],["rf","si","main","dongle"])
        self.assertEqual(native.next_stage(stages)["chip"],"rf")
        for role in ("loader","si-target"):
            subset={k:v for k,v in files.items() if k!=role}
            stages,missing,_=native.make_plan(subset,wired())
            self.assertIn(role,missing)
            self.assertEqual(next(x for x in stages if x["chip"]=="si")["status"],"missing")
        files.pop("si-source")
        stages,missing,_=native.make_plan(files,wired(rf="1.0.4.8",crc="24040e04"))
        self.assertFalse(missing)
        self.assertEqual(native.next_stage(stages)["chip"],"si")
        stages,missing,_=native.make_plan(files,wired(si="3.6.0.5",rf="1.0.4.8",crc="24040e04"))
        self.assertEqual(native.next_stage(stages)["chip"],"main")
        self.assertEqual(stages[1]["status"],"matched")
        self.assertIn("not byte-verified",stages[1]["reason"])

    def test_3517_upgrade_only(self):
        files=current_files()
        stages,missing,_=native.make_plan(files,wired(si="3.5.1.7"))
        self.assertEqual(native.next_stage(stages)["chip"],"rf")
        ident=wired(si="3.5.1.7",rf="1.0.4.8",crc="24040e04")
        stages,missing,warnings=native.make_plan(files,ident)
        self.assertFalse(missing)
        self.assertEqual(native.next_stage(stages)["chip"],"si")
        self.assertTrue(any("exact known physical" in w for w in warnings))
        only={k:v for k,v in files.items() if k in ("si-target","loader")}
        stages,missing,_=native.make_plan(only,ident)
        self.assertEqual(native.next_stage(stages)["chip"],"si")
        stages,missing,_=native.make_plan(only,wired(si="3.5.1.7"))
        self.assertIn("rf",missing)
        self.assertIsNone(native.next_stage(stages))
        stages,_,_=native.make_plan(only,wired(main="7.2.2.8",si="3.5.1.7",rf="1.0.4.8"))
        self.assertEqual(stages[0]["status"],"blocked")
        stages,_,_=native.make_plan({"si-target":artifact("si-target","3.5.1.8","legacy"),"loader":files["loader"]},ident)
        self.assertEqual(stages[0]["status"],"blocked")
        stages,_,_=native.make_plan(only,wired(si="0.0.0.1",rf="1.0.4.8"))
        self.assertEqual(stages[0]["status"],"blocked")
        self.assertIn("invalid version",stages[0]["reason"])

    def test_recovery_hints_do_not_suggest_reset_after_write(self):
        hint=firmware.FirmwareController._terminal_failure_hint
        before=hint("si","BR23 SCSI node unavailable; stop without flash write")
        self.assertIn("Start 8 секунд",before);self.assertIn("Запись не началась",before)
        self.assertIn("0.0.0.1",before);self.assertIn("прекратите попытки",before)
        from vader5qt.i18n import translate
        for error in ("BR23 SCSI node unavailable; stop without flash write","pre-write si storage not ready; public ram loader not established; no flash erase/program, automatic reset not attempted","cancelled before update mode"):
            en=translate(hint("si",error),"en")
            self.assertIn("0.0.0.1",en);self.assertIn("stop and save the log",en)
            self.assertIn("Do not retry flashing until normal communication is restored.",en)
        after=hint("si","Starting native Go SI update; state uncertain")
        self.assertNotIn("Start",after);self.assertIn("Не отключайте",after)
        self.assertNotIn("Start",hint("si","unknown error"))

    def test_exact_reverse_main_before_si_and_roundtrip(self):
        main=artifact("main","7.1.5.4","legacy")
        old=artifact("si-target","3.5.1.8","legacy")
        loader=artifact("loader","BR23","loader")
        fs={"main":main,"si-target":old,"loader":loader}
        current=wired("7.2.2.8","3.6.0.5","1.0.4.8","24040e04")
        stages,missing,_=native.make_plan(fs,current)
        self.assertEqual([x["chip"] for x in stages],["main","si"])
        self.assertEqual([x["status"] for x in stages],["ready","pending"])
        self.assertEqual(native.next_stage(stages)["chip"],"main")
        self.assertFalse(missing)
        stages,missing,_=native.make_plan({"si-target":old,"loader":loader},current)
        self.assertEqual(missing,["main"])
        self.assertIsNone(native.next_stage(stages))
        stages,missing,_=native.make_plan({"main":main,"si-target":old},current)
        self.assertIn("loader",missing)
        landed=wired("7.1.5.4","3.6.0.5","1.0.4.8","24040e04")
        done={"main":(main.sha256,landed.location,"done")}
        stages,missing,_=native.make_plan(fs,landed,done)
        self.assertEqual([x["status"] for x in stages],["done","ready"])
        self.assertEqual(native.next_stage(stages)["chip"],"si")
        bad=wired("7.1.5.4","3.6.0.6","1.0.4.8","24040e04")
        stages,_,_=native.make_plan(fs,bad,done)
        self.assertEqual(stages[1]["status"],"blocked")
        restored=wired("7.1.5.4","3.5.1.8","1.0.4.8","24040e04")
        stages,_,_=native.make_plan(fs,restored,{**done,"si":(old.sha256,restored.location,"done")})
        self.assertIsNone(native.next_stage(stages))
        forward={"main":current_files()["main"],"si-target":current_files()["si-target"],"loader":loader}
        stages,missing,_=native.make_plan(forward,restored)
        self.assertFalse(missing)
        self.assertEqual(native.next_stage(stages)["chip"],"si")
        stages,_,_=native.make_plan(forward,landed)
        self.assertEqual(native.next_stage(stages)["chip"],"main")

    def test_same_version_main_never_assumed_installed(self):
        fs={"main":current_files()["main"]}
        identity=wired("7.2.2.8","3.6.0.5","1.0.4.8","24040e04")
        stages,_,_=native.make_plan(fs,identity)
        self.assertEqual(native.next_stage(stages)["chip"],"main")
        stages,_,_=native.make_plan(fs,identity,{"main":(fs["main"].sha256,identity.location,"done")})
        self.assertEqual(stages[0]["status"],"done")
        self.assertIsNone(native.next_stage(stages))

    def test_wrong_si_combo_and_downgrade_block(self):
        fs=current_files()
        for identity in (wired("7.2.2.8"),wired(si="3.4.0.0"),wired(rf="1.0.4.9")):
            stages,_,_=native.make_plan(fs,identity)
            self.assertEqual(next(x for x in stages if x["chip"]=="si")["status"],"blocked")
        fs={"main":artifact("main","7.1.5.4","legacy")}
        stages,_,warnings=native.make_plan(fs,wired("7.2.2.8","3.6.0.5","1.0.4.8","24040e04"))
        self.assertEqual(stages[0]["status"],"ready")
        self.assertTrue(warnings)
        fs["rf"]=artifact("rf","1.0.2.4","legacy")
        stages,_,_=native.make_plan(fs,wired())
        self.assertEqual(stages[0]["status"],"blocked")

    def test_rf_and_dongle_crc_not_just_version(self):
        fs=current_files()
        stages,_,_=native.make_plan(fs,wired(rf="1.0.4.8",crc="00000000"))
        self.assertEqual(native.next_stage(stages)["chip"],"rf")
        self.assertEqual(stages[0]["status"],"ready")
        dongle=native.Identity("receiver-port","dongle","7.2.2.8","3.6.0.5","0.4.8.5","f595a2b1")
        s,_,_=native.make_plan({"dongle":fs["dongle"]},dongle)
        self.assertEqual(s[0]["status"],"matched")
        s,_,_=native.make_plan({"dongle":fs["dongle"]},native.Identity("receiver-port","dongle","7.2.2.8","3.6.0.5","0.4.8.5","00000000"))
        self.assertEqual(s[0]["status"],"ready")
        s,_,_=native.make_plan(fs,dongle)
        self.assertTrue(all(x["status"]=="reconnect" for x in s))

    def test_pinned_file_selection_atomic_and_unknown_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            fixtures={}
            known={}
            for name,role,version,family in (
                ("one","main","7.2.2.8","current"),("two","main","7.2.2.8","custom"),
                ("legacy","rf","1.0.2.4","legacy"),("loader","loader","BR23","loader")):
                p=root/name;p.write_bytes(name.encode());fixtures[name]=p
                known[hashlib.sha256(p.read_bytes()).hexdigest()]=(role,version,p.stat().st_size,"00",family)
            with patch.object(native,"KNOWN",known):
                files=native.group_files({},[str(fixtures["one"])])
                self.assertEqual(files["main"].name,"one")
                for name in ("two","legacy"):
                    with self.assertRaises(native.PlanError):
                        native.group_files(files,[str(fixtures[name])])
                self.assertEqual(set(files),{"main"})
                verify=native.group_files(files,[str(fixtures["loader"])])
                native.verify_files(verify)
                fixtures["one"].write_bytes(b"changed")
                with self.assertRaises(native.PlanError):native.verify_files(verify)

    def test_custom_local_manifest_exact_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"own.bin";p.write_bytes(bytes(128))
            sidecar=Path(str(p)+".json")
            meta={"schema":"vader5-native-image-v1","model":"Flydigi Vader 5 Pro","target":"main",
                  "version":"7.2.2.8","sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
                  "size":128,"source_commit":"a"*40}
            with self.assertRaises(native.PlanError):
                native.classify_file(str(p))
            sidecar.write_text(json.dumps(meta))
            f=native.classify_file(str(p))
            self.assertFalse(f.view()["verified"])
            self.assertTrue(f.view()["metadataDeclared"])
            self.assertEqual(f.version,"7.2.2.8")
            self.assertEqual(len(f.crc),8)
            sidecar.write_text(json.dumps({**meta,"source_commit":"b"*40}))
            with self.assertRaises(native.PlanError):native.verify_files({"main":f})
            for bad in ({"version":"8.0.0.0"},{"model":"other"},{"sha256":"0"*64},{"target":"si"}):
                sidecar.write_text(json.dumps({**meta,**bad}))
                with self.assertRaises(native.PlanError):native.classify_file(str(p))

    def test_cache_integrity_and_single_si_selection(self):
        blob=b"synthetic pinned loader"
        target=b"synthetic target SI"
        digest=hashlib.sha256(blob).hexdigest()
        target_hash=hashlib.sha256(target).hexdigest()
        known={digest:("loader","BR23",len(blob),"","loader"),
               target_hash:("si-target","3.6.0.5",len(target),"12345678","current")}
        with tempfile.TemporaryDirectory() as d,patch.object(native,"KNOWN",known),patch.object(native,"LOADER_HASH",digest),patch.object(native,"LOADER_SIZE",len(blob)):
            root=Path(d);cache=root/"si-tools"
            f=native.cache_loader(blob,cache)
            self.assertEqual(native.cached_loader(cache),f)
            with self.assertRaises(native.PlanError):native.cache_loader(b"bad",cache)
            self.assertEqual(Path(f.path).read_bytes(),blob)
            image=root/"target.ufw";image.write_bytes(target)
            c=firmware.FirmwareController(terminal_state_dir=root/"active")
            with patch.object(native,"download_loader") as net:
                c.addFirmwareFiles([str(image)])
                net.assert_not_called()
            self.assertEqual(set(c._native_files),{"si-target","loader"})
            c._native_verified_identity(wired(rf="1.0.4.8",crc="24040e04"))
            self.assertFalse(c.nativePlan["missing"])
            self.assertEqual(c.nativePlan["nextChip"],"si")
            c.removeFirmwareFile(image.as_uri())
            self.assertEqual(c._native_files,{})
            self.assertTrue(Path(f.path).exists())
            Path(f.path).write_bytes(b"tampered")
            self.assertIsNone(native.cached_loader(cache))
            c.addFirmwareFiles([str(image)])
            c._native_verified_identity(wired(rf="1.0.4.8",crc="24040e04"))
            self.assertEqual(c.nativePlan["missing"],["loader"])
            self.assertFalse(c.nativePlan["canFlash"])

    def test_verify_identity_and_si_arguments(self):
        f=artifact("si-target","3.6.0.5")
        text=f"Image: si, {f.size} bytes, CRC {f.crc}, factory SI 3.6.0.5 (flash payload CRC)\nSHA-256: {f.sha256}"
        native.parse_verify(text,f)
        with self.assertRaises(native.PlanError):native.parse_verify(text.replace("factory SI 3.6.0.5","factory SI 3.5.1.8"),f)
        self.assertEqual(native.parse_inspect("Vader 5 Pro F5 at USB slot A\nMain 7.1.5.4, SI 3.5.1.8, rf 1.0.4.8, active CRC 24040e04\n").kind,"rf")
        with self.assertRaises(native.PlanError):native.parse_inspect("Main 7.2.2.8")
        with tempfile.TemporaryDirectory() as d:
            backup=Path(d)/"backup.bin"
            args=native.flash_args("si",f,current_files(),backup)
            self.assertEqual(args,["flash","--loader","/tmp/loader","--backup",str(backup),"si","/tmp/si-target"])
            backup.touch()
            with self.assertRaises(native.PlanError):native.flash_args("si",f,current_files(),backup)


FAKE_NATIVE='''#!{python}
import os,sys,json
from pathlib import Path
args=sys.argv[1:]
log=Path(os.environ["NATIVE_FAKE_LOG"])
with log.open("a") as out:out.write(json.dumps(args)+"\\n")
if args[0]=="inspect":
 if os.environ.get("NATIVE_FAKE_REQUIRE_LOCK"):
  import fcntl
  loc=Path(os.environ["XDG_RUNTIME_DIR"])/("vader5-rgb-%d.lock"%os.getuid())
  fd=os.open(loc,os.O_RDWR)
  try:
   fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:
   pass
  else:
   raise SystemExit(98)
 print(Path(os.environ["NATIVE_FAKE_INSPECT"]).read_text())
elif args[0]=="verify" or args[:2]==["flash","--dry-run"]:
 role,path=args[-2:]
 import hashlib
 f=Path(path);crc="24040e04"
 print(f"Image: {{role}}, {{f.stat().st_size}} bytes, CRC {{crc}}, 1 HID reports")
 print("SHA-256: "+hashlib.sha256(f.read_bytes()).hexdigest())
 if args[0]=="flash":
  print(Path(os.environ["NATIVE_FAKE_INSPECT"]).read_text())
  print("Dry run: would update rf, CRC 29fee9d3 -> 24040e04. No update requested.")
else:raise SystemExit(99)
'''


class ControllerTests(FirmwareTestBase):
    def test_contextual_platform_notices(self):
        with tempfile.TemporaryDirectory() as d:
            c=firmware.FirmwareController(terminal_state_dir=Path(d)/'active')
            for platform in ('win32','linux'):
                with patch.object(firmware,'_platform_name',return_value=platform), patch.object(native,'platform_supported',return_value=True), patch.object(c,'_windows_si_admin',return_value=True):
                    c._native_files={};c._native_identity=None
                    self.assertFalse(c.nativePlan['platformWarning']);self.assertFalse(c.nativePlan['siNotice'])
                    c._native_files={'main':artifact('main','7.2.2.8')}
                    c._native_identity=wired('7.2.2.8','3.6.0.5','1.0.4.8','24040e04');c._native_inspected_at=time.monotonic()
                    self.assertEqual(c.nativePlan['nextChip'],'main');self.assertFalse(c.nativePlan['siNotice']);self.assertFalse(c.nativePlan['platformWarning'])
                    c._native_files=current_files()
                    c._native_identity=wired(rf='1.0.4.8',crc='24040e04')
                    self.assertEqual(c.nativePlan['nextChip'],'si');self.assertTrue(c.nativePlan['siNotice']);self.assertFalse(c.nativePlan['platformWarning'])
                    self.assertIn('Windows' if platform=='win32' else 'sudo',c.nativePlan['siConfirmationNotice'])
                    c._native_identity=wired()
                    self.assertEqual(c.nativePlan['nextChip'],'rf');self.assertFalse(c.nativePlan['siNotice'])
            with patch.object(native,'platform_supported',return_value=False):
                self.assertTrue(c.nativePlan['platformWarning']);self.assertFalse(c.nativePlan['siNotice']);self.assertFalse(c.nativePlan['canInspect'])

    def test_remove_firmware_canonical_alias_and_deleted_file(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);absolute=root/'nested';absolute.mkdir();image=absolute/'rf.bin';image.write_bytes(b'RF fixture');digest=hashlib.sha256(image.read_bytes()).hexdigest()
            with patch.dict(native.KNOWN,{digest:('rf','1.0.4.8',image.stat().st_size,'24040e04','current')}):
                c=firmware.FirmwareController(terminal_state_dir=root/'active')
                c.addFirmwareFiles([str(image)]);self.assertIn('rf',c._native_files)
                c.removeFirmwareFile((root/'nested'/'..'/'nested'/'rf.bin').as_uri());self.assertNotIn('rf',c._native_files)
                c.addFirmwareFiles([str(image)]);image.unlink();c.removeFirmwareFile(str(image));self.assertNotIn('rf',c._native_files)

    def test_grouped_native_explicit_stage_and_fresh_inspect(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);binary=root/("flydigi-vader-5-pro-flasher-4af3901.exe" if os.name=="nt" else "flydigi-vader-5-pro-flasher-4af3901")
            import sys
            binary.write_text(FAKE_NATIVE.format(python=sys.executable));binary.chmod(0o755)
            rf=root/"image.bin";rf.write_bytes(b"synthetic RF")
            digest=hashlib.sha256(rf.read_bytes()).hexdigest()
            identity=root/"identity.txt";identity.write_text("Vader 5 Pro F5 at usb-A\nMain 7.1.5.4, SI 3.5.1.8, rf 1.0.2.4, active CRC 29fee9d3\n")
            log=root/"calls";pin=hashlib.sha256(binary.read_bytes()).hexdigest()
            with patch.object(native,"KNOWN",{digest:("rf","1.0.4.8",rf.stat().st_size,"24040e04","current")}), \
                 patch.object(native,"PINNED_BINARY",{"linux":pin,"win32":pin}), \
                 patch.dict(os.environ,{"NATIVE_FAKE_LOG":str(log),"NATIVE_FAKE_INSPECT":str(identity),"XDG_RUNTIME_DIR":str(root)}):
                c=firmware.FirmwareController(terminal_state_dir=root/"active")
                c.setBinary(str(binary));c.addFirmwareFiles([str(rf)])
                self.assertTrue(c.nativePlan["canInspect"]);self.assertFalse(c.nativePlan["canDryRun"])
                c.flashFirmwareComponent("rf")
                self.assertFalse(log.exists())
                c.inspectFirmwarePlan();self.wait_idle(c)
                self.assertTrue(c.nativePlan["canDryRun"]);self.assertFalse(c.nativePlan["canFlash"])
                c.dryRunFirmwarePlan();self.wait_idle(c)
                self.assertTrue(c.nativePlan["canFlash"])
                with patch.object(c,"_launch_external") as launch,patch.object(firmware,"find_linux_terminal",return_value=["terminal","-e"]):
                    c.flashFirmwareComponent("rf");self.wait_idle(c)
                    launch.assert_called_once()
                    argv,console,start=launch.call_args.args
                    self.assertEqual(argv[-3:-1],["flash","rf"])
                    self.assertEqual(Path(argv[-1]).read_bytes(),rf.read_bytes())
                    self.assertNotEqual(Path(argv[-1]).resolve(),rf.resolve())
                    self.assertEqual(start,0 if os.name=="nt" else 2)
                    self.assertEqual(console,os.name=="nt")
                rows=[json.loads(line) for line in log.read_text().splitlines()]
                self.assertEqual(rows,[["inspect"],["verify","rf",str(rf.resolve())],["flash","--dry-run","rf",str(rf.resolve())],["inspect"]])
                self.assertFalse(c.nativePlan["canFlash"])

    def test_fresh_inspect_change_invalidates_dry_run(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);binary=root/("flydigi-vader-5-pro-flasher-4af3901.exe" if os.name=="nt" else "flydigi-vader-5-pro-flasher-4af3901")
            import sys
            binary.write_text(FAKE_NATIVE.format(python=sys.executable));binary.chmod(0o755)
            rf=root/"image.bin";rf.write_bytes(b"synthetic RF");digest=hashlib.sha256(rf.read_bytes()).hexdigest()
            identity=root/"identity.txt";identity.write_text("Vader 5 Pro F5 at usb-A\nMain 7.1.5.4, SI 3.5.1.8, rf 1.0.2.4, active CRC 29fee9d3\n")
            log=root/"calls";pin=hashlib.sha256(binary.read_bytes()).hexdigest()
            with patch.object(native,"KNOWN",{digest:("rf","1.0.4.8",rf.stat().st_size,"24040e04","current")}),patch.object(native,"PINNED_BINARY",{"linux":pin,"win32":pin}),patch.dict(os.environ,{"NATIVE_FAKE_LOG":str(log),"NATIVE_FAKE_INSPECT":str(identity),"XDG_RUNTIME_DIR":str(root)}):
                c=firmware.FirmwareController(terminal_state_dir=root/"active")
                c.setBinary(str(binary));c.addFirmwareFiles([str(rf)])
                c.inspectFirmwarePlan();self.wait_idle(c)
                c.dryRunFirmwarePlan();self.wait_idle(c);self.assertTrue(c.nativePlan["canFlash"])
                identity.write_text(identity.read_text().replace("usb-A","usb-B"))
                with patch.object(c,"_launch_external") as launch:
                    c.flashFirmwareComponent("rf");self.wait_idle(c);launch.assert_not_called()
                self.assertFalse(c.nativePlan["canFlash"])

    def test_postflight_mandatory_and_distinguish_si_version_match(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            c=firmware.FirmwareController(terminal_state_dir=root/"active")
            files=current_files()
            c._native_files=files
            # A version-only match is not a recorded successful SI write.
            c._native_verified_identity(wired(si="3.6.0.5",rf="1.0.4.8",crc="24040e04"))
            self.assertEqual(c._native_completed["si"][2],"matched")
            old=wired(si="3.5.1.8",rf="1.0.4.8",crc="24040e04")
            c._native_postflight=("si",files["si-target"].sha256,old)
            self.assertTrue(c.nativePlan["selectionLocked"])
            c.clearFirmwareFiles()
            self.assertEqual(c._native_files,files)
            c._native_verified_identity(wired(si="3.6.0.5",rf="1.0.4.8",crc="24040e04"))
            self.assertEqual(c._native_completed["si"][2],"done")
            self.assertFalse(c.nativePlan["selectionLocked"])
            self.assertEqual(next(s for s in c.nativePlan["stages"] if s["chip"]=="si")["status"],"done")
            # Failed postflight cannot be treated as success or next-stage arming.
            c._native_postflight=("main",files["main"].sha256,wired(si="3.6.0.5",rf="1.0.4.8",crc="24040e04"))
            c._native_verified_identity(wired(si="3.6.0.5",rf="1.0.4.8",crc="24040e04"))
            self.assertTrue(c._native_uncertain)
            self.assertFalse(c.nativePlan["canFlash"])

    def test_auto_select_exact_bundled_cli_without_process(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);binary=root/("flydigi-vader-5-pro-flasher-4af3901.exe" if os.name=="nt" else "flydigi-vader-5-pro-flasher-4af3901")
            binary.write_bytes(b"synthetic executable");binary.chmod(0o755)
            pin=hashlib.sha256(binary.read_bytes()).hexdigest()
            with patch.object(native,"bundled_binary_path",return_value=binary), \
                 patch.object(native,"PINNED_BINARY",{"linux":pin,"win32":pin}), \
                 patch.object(firmware.QProcess,"start") as start:
                c=firmware.FirmwareController(terminal_state_dir=root/"active")
                self.assertTrue(c.nativePlan["binaryPinned"])
                self.assertTrue(c.nativePlan["canInspect"])
                start.assert_not_called()

    def test_stage_copy_detects_changed_artifact_before_terminal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);b=root/"cli";b.write_bytes(b"cli")
            f=root/"input.bin";f.write_bytes(b"expected")
            binary={"path":str(b),"sha256":hashlib.sha256(b.read_bytes()).hexdigest(),"size":3}
            image=native.FirmwareFile("rf",str(f),f.name,hashlib.sha256(f.read_bytes()).hexdigest(),
                                      len(f.read_bytes()),"1.0.4.8","24040e04","current")
            stage=root/"stage";stage.mkdir()
            f.write_bytes(b"switched")
            with self.assertRaises(native.PlanError):
                native.stage_command_files(binary,"rf",{"rf":image},stage)

    @unittest.skipUnless(os.name=="posix","Linux lock integration")
    def test_native_inspect_refuses_busy_and_holds_lock_during_cli(self):
        from vader5qt import device_lock
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);binary=root/("flydigi-vader-5-pro-flasher-4af3901.exe" if os.name=="nt" else "flydigi-vader-5-pro-flasher-4af3901")
            import sys
            binary.write_text(FAKE_NATIVE.format(python=sys.executable));binary.chmod(0o755)
            identity=root/"identity.txt";identity.write_text("Vader 5 Pro F5 at usb-A\nMain 7.1.5.4, SI 3.5.1.8, rf 1.0.2.4, active CRC 29fee9d3\n")
            log=root/"calls";pin=hashlib.sha256(binary.read_bytes()).hexdigest()
            with patch.object(native,"PINNED_BINARY",{"linux":pin,"win32":pin}),patch.dict(os.environ,
                    {"NATIVE_FAKE_LOG":str(log),"NATIVE_FAKE_INSPECT":str(identity),
                     "XDG_RUNTIME_DIR":str(root),"NATIVE_FAKE_REQUIRE_LOCK":"1"}):
                c=firmware.FirmwareController(terminal_state_dir=root/"active")
                c.setBinary(str(binary))
                hold=device_lock.acquire_rgb_lock()
                try:
                    c.inspectFirmwarePlan()
                    self.assertFalse(c.busy)
                    self.assertFalse(log.exists())
                    self.assertFalse(c.nativePlan["inspected"])
                finally:
                    device_lock.release_rgb_lock(hold)
                c.inspectFirmwarePlan();self.wait_idle(c)
                self.assertTrue(c.nativePlan["inspected"])
                fresh=device_lock.acquire_rgb_lock()
                device_lock.release_rgb_lock(fresh)

class LoaderNetworkRetryTests(unittest.TestCase):
    def test_loader_transient_retry_and_integrity_terminal(self):
        import threading
        from urllib.error import URLError
        from unittest.mock import MagicMock
        from vader5qt import network_retry
        blob=b'loader fixture';sha=hashlib.sha256(blob).hexdigest();progress=[]
        response=MagicMock();response.__enter__.return_value.headers={'Content-Length':str(len(blob))};response.__enter__.return_value.read.return_value=blob
        opener=MagicMock();opener.open.side_effect=[URLError(TimeoutError('TLS timeout')),response]
        with tempfile.TemporaryDirectory() as d,patch.object(native,'LOADER_HASH',sha),patch.object(native,'LOADER_SIZE',len(blob)),patch.dict(native.KNOWN,{sha:('loader','BR23',len(blob),'','loader')}),patch.object(network_retry,'RETRY_DELAYS',(0,0)),patch('urllib.request.build_opener',return_value=opener):
            got=native.download_loader(d,progress=lambda *x:progress.append(x));self.assertEqual(got.sha256,sha);self.assertEqual(progress,[(2,3)]);self.assertEqual(opener.open.call_count,2)
            opener.open.reset_mock();opener.open.side_effect=None;opener.open.return_value=response;response.__enter__.return_value.read.return_value=b'wrong content'
            with self.assertRaises(native.PlanError):native.download_loader(d)
            self.assertEqual(opener.open.call_count,1)
            opener.open.reset_mock();opener.open.side_effect=URLError(TimeoutError('TLS timeout'));cancel=threading.Event()
            with self.assertRaises(native.PlanError):native.download_loader(d,cancel=cancel,progress=lambda *_:cancel.set())
            self.assertEqual(opener.open.call_count,1)
