"""Offline-only portability and privilege boundary tests (no HID or sudo)."""
import hashlib
import os
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vader5qt import firmware, native_flasher as native, portable_appimage as portable


@unittest.skipUnless(os.name == "posix", "Linux AppImage")
class AppImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = self.root / "AppDir"
        self.bundle.mkdir()
        self.image = self.root / "Vader5 Control.AppImage"
        self.image.write_bytes(b"fixture")
        self.image.chmod(0o700)
        self.worker = self.bundle / "terminal_worker.py"
        self.worker.write_text("# fake worker\n")
        self.environment = {"VADER5_APPIMAGE_MODE": "1",
                            "VADER5_APPIMAGE_ROOT": str(self.bundle),
                            "VADER5_APPIMAGE_FILE": str(self.image)}

    def test_preview_banner_is_appimage_only_and_translated(self):
        from vader5qt.i18n import translate
        with patch.dict(os.environ,self.environment):
            c=firmware.FirmwareController(terminal_state_dir=self.root/"preview"/"active")
            self.assertTrue(c.appImagePreview)
        with patch.dict(os.environ,{"VADER5_APPIMAGE_MODE":"0"}):
            c=firmware.FirmwareController(terminal_state_dir=self.root/"regular"/"active")
            self.assertFalse(c.appImagePreview)
        self.assertEqual(translate("Экспериментальный AppImage","en"),"Experimental AppImage")
        self.assertIn("has not yet been tested",translate("Прошивка через AppImage пока не проверялась на устройстве. Для прошивки используйте обычную установленную версию.","en"))

    def test_worker_reopens_original_image_as_user(self):
        with patch.dict(os.environ, self.environment):
            portable.outside_bundle(self.root / "config")
            self.assertEqual(portable.worker_prefix(self.worker),
                             (str(self.image), "--appimage-extract-and-run", "--terminal-worker"))
            with self.assertRaises(portable.PortableError):
                portable.outside_bundle(self.bundle / "config")
            alias = self.root / "alias"
            alias.symlink_to(self.bundle, target_is_directory=True)
            with self.assertRaises(portable.PortableError):
                portable.outside_bundle(alias / "config")
            self.image.unlink()
            with self.assertRaises(portable.PortableError):
                portable.worker_prefix(self.worker)
        with patch.dict(os.environ, {**self.environment,"VADER5_APPIMAGE_FILE":""}):
            self.assertEqual(portable.worker_prefix(self.worker)[-2:], ("-IB", str(self.worker)))
        with patch.dict(os.environ, {"VADER5_APPIMAGE_MODE":"0"}):
            self.assertEqual(portable.worker_prefix(self.worker)[-2:], ("-B", str(self.worker)))

    def test_native_si_uses_only_staged_paths_after_bundle_is_gone(self):
        source = self.bundle / "pinned-flasher"; source.write_bytes(b"CLI bytes")
        target = self.bundle / "target.ufw"; target.write_bytes(b"target fixture")
        loader = self.bundle / "loader.bin"; loader.write_bytes(b"loader fixture")
        def file(role,path,version):
            data=path.read_bytes()
            return native.FirmwareFile(role,str(path),path.name,hashlib.sha256(data).hexdigest(),
                                       len(data),version,"", "loader" if role=="loader" else "current")
        binary={"path":str(source),"sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"size":source.stat().st_size}
        state=self.root / "config" / "active"
        with patch.dict(os.environ,self.environment):
            c=firmware.FirmwareController(terminal_state_dir=state)
            c._binary=binary
            c._native_files={"si-target":file("si-target",target,"3.6.0.5"),"loader":file("loader",loader,"BR23")}
            fake_identity=native.Identity("usb-A","rf","7.1.5.4","3.5.1.8","1.0.4.8","24040e04")
            with patch.object(c,"_native_check_artifacts"), patch.object(firmware,"_which",return_value="/usr/bin/sudo"), patch.object(firmware,"find_linux_terminal",return_value=["/fake/terminal","--"]), patch.object(c,"_launch_external") as launch:
                c._native_launch_flash("si",fake_identity)
            argv,console,start=launch.call_args.args
            self.assertEqual(argv[:4],["/fake/terminal","--","/usr/bin/sudo","--"])
            self.assertFalse(console);self.assertEqual(start,2)
            for original,name in ((source,"pinned-flasher"),(target,"si-target.ufw"),(loader,"loader.bin")):
                staged=c._native_staging/name
                portable.outside_bundle(staged)
                self.assertEqual(staged.read_bytes(),original.read_bytes())
                self.assertIn(str(staged),argv)
                original.unlink()
                self.assertTrue(staged.is_file())
            self.assertEqual((c._native_staging/"pinned-flasher").stat().st_mode & 0o777,0o500)
            self.assertNotIn(str(self.bundle),str(argv))
            c._cleanup_native_staging()
            self.assertTrue(c.appImagePreview and not c.legacyToolsAvailable and not c.canFlash)
            with patch.object(c,"_launch_external") as blocked:
                c.startFlash();c.factoryMenu()
                blocked.assert_not_called()

    def test_detached_worker_never_uses_mount_python_and_missing_image_refuses(self):
        with patch.dict(os.environ,self.environment):
            c=firmware.FirmwareController(terminal_state_dir=self.root/"config"/"active")
            with patch.object(firmware,"_spawn_detached") as spawn:
                c._launch_external(["/fake/terminal","--","/usr/bin/sudo","--","/safe/staged"],False,2)
            args,console=spawn.call_args.args
            self.assertFalse(console)
            self.assertEqual(args[:5],("/fake/terminal","--",str(self.image),"--appimage-extract-and-run","--terminal-worker"))
            self.assertEqual(args[-3:],("/usr/bin/sudo","--","/safe/staged"))
            c._external_timer.stop()
            self.image.unlink()
            d=firmware.FirmwareController(terminal_state_dir=self.root/"other"/"active")
            with patch.object(firmware,"_spawn_detached") as spawn:
                with self.assertRaises(portable.PortableError):
                    d._launch_external(["/fake/terminal","--","/safe/staged"],False,2)
                spawn.assert_not_called()
            self.assertFalse(d._terminal_dir.exists())

    def test_staging_in_appdir_refused_before_marker(self):
        with patch.dict(os.environ,self.environment):
            c=firmware.FirmwareController(terminal_state_dir=self.bundle/"active")
            with patch.object(firmware,"_spawn_detached") as spawn:
                with self.assertRaises(firmware.FirmwareError):
                    c._launch_external(["/fake/terminal","--","/safe/staged"],False,2)
                spawn.assert_not_called()
            self.assertFalse(c._terminal_dir.exists())
