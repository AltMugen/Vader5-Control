"""Offline synthetic tests for the detachable firmware controller/page.

No real controller, flasher binary or terminal is used.  A tiny local mock
script named like the official flasher records its argument list and prints
canned output; the real flash launcher is mocked and never executed.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

QT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QT_DIR))

try:
    from vader5qt import firmware
except ImportError as _import_error:  # pragma: no cover
    firmware = None
    _IMPORT_ERROR = _import_error
else:
    _IMPORT_ERROR = None

try:
    from PySide6.QtCore import QCoreApplication
except ImportError:  # tests run with PyQt6 fallback if PySide6 is absent
    try:
        from PyQt6.QtCore import QCoreApplication
    except ImportError:  # pragma: no cover
        QCoreApplication = None


FAKE_SCRIPT = '''#!{python}
import json
import os
import sys
import time

args = sys.argv[1:]
log_path = os.environ.get("FAKE_FLASHER_LOG")
if log_path:
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({{"argv": args}}, ensure_ascii=False) + "\\n")
mode = os.environ.get("FAKE_FLASHER_MODE", "ok")
if mode == "sleep":
    print("sleeping", flush=True)
    time.sleep(30)
if mode == "fail":
    print("flydigi-vader-5-pro-flasher: simulated failure", file=sys.stderr, flush=True)
    sys.exit(2)
print("FAKE OUTPUT " + " ".join(args), flush=True)
if args[:3] == ["flash", "--dry-run", "main"]:
    print("Vader 5 Pro F5 at fake-test-port")
    print("Main 7.2.2.8, SI 3.6.0.5, rf 1.0.4.8, active CRC 24040e04")
'''


def _make_fake_files(directory, image_name="F5-RF.bin", binary_name=None):
    directory = Path(directory)
    binary_name = binary_name or ("flydigi-vader-5-pro-flasher.exe" if os.name=="nt" else "flydigi-vader-5-pro-flasher")
    binary = directory / binary_name
    binary.write_text(FAKE_SCRIPT.format(python=sys.executable), encoding="utf-8")
    binary.chmod(0o755)
    image = directory / image_name
    image.write_bytes(b"fake-firmware-image-bytes")
    return binary, image


def _read_log(log_path):
    path = Path(log_path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


class _FakeEnv:
    def __init__(self, log_path, mode="ok"):
        self.log_path = str(log_path)
        self.mode = mode

    def __enter__(self):
        self._patch = mock.patch.dict(os.environ, {
            "FAKE_FLASHER_LOG": self.log_path,
            "FAKE_FLASHER_MODE": self.mode,
        })
        self._patch.start()
        return self

    def __exit__(self, *exc):
        self._patch.stop()
        return False


@unittest.skipIf(firmware is None, f"Qt binding for firmware unavailable: {_IMPORT_ERROR}")
class FirmwareTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if QCoreApplication is None:
            raise unittest.SkipTest("no Qt binding available")
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        super().setUp()
        if os.name=='nt':
            # Native Windows cannot execute POSIX shebang scripts. Retain the
            # *real* asynchronous QProcess, process output/exit/cancel and argv
            # checks, but dispatch only our synthetic script through the real
            # embedded Python executable. Never invoke a production flasher.
            original=firmware.QProcess.start
            def start(process,program,args,*rest):
                path=Path(program)
                if path.name.startswith('flydigi-vader-5-pro-flasher') and path.is_file():
                    with path.open('rb') as f:header=f.read(2)
                    if header==b'#!':return original(process,sys.executable,[str(path),*args],*rest)
                raise AssertionError('Unexpected executable in offline firmware fixture')
            dispatch=mock.patch.object(firmware.QProcess,'start',new=start);dispatch.start();self.addCleanup(dispatch.stop)

    def wait_until(self, predicate, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if predicate():
                return True
            time.sleep(0.01)
        self.app.processEvents()
        return predicate()

    def wait_idle(self, controller, timeout=5.0):
        self.assertTrue(self.wait_until(lambda: not controller.busy, timeout),
                        "controller did not finish its operation in time")

    def make_temp_files(self, image_name="F5-RF.bin", binary_name=None):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        directory = Path(holder.name)
        runtime=directory/"runtime"
        runtime.mkdir(mode=0o700)
        env=mock.patch.dict(os.environ,{"XDG_RUNTIME_DIR":str(runtime)})
        env.start()
        self.addCleanup(env.stop)
        binary, image = _make_fake_files(
            directory, image_name=image_name, binary_name=binary_name)
        log = directory / "calls.jsonl"
        return directory, binary, image, log


class PureCommandTests(unittest.TestCase):
    def test_build_cli_args_exact_and_rejects_invalid_input(self):
        image = "/tmp/F5 image; $(touch nope).bin"
        self.assertEqual(firmware.build_cli_args("inspect"), ["inspect"])
        self.assertEqual(
            firmware.build_cli_args("verify", "main", image),
            ["verify", "main", image])
        self.assertEqual(
            firmware.build_cli_args("dry-run", "rf", image),
            ["flash", "--dry-run", "rf", image])
        self.assertEqual(
            firmware.build_cli_args("flash", "dongle", image),
            ["flash", "dongle", image])
        with self.assertRaises(firmware.FirmwareError):
            firmware.build_cli_args("verify", "bogus", image)
        with self.assertRaises(firmware.FirmwareError):
            firmware.build_cli_args("verify", "rf", "")
        with self.assertRaises(firmware.FirmwareError):
            firmware.build_cli_args("verify", "rf", "bad\x00path")
        with self.assertRaises(firmware.FirmwareError):
            firmware.build_cli_args("erase-device", "rf", image)

    def test_linux_main_uses_sudo_and_other_targets_do_not(self):
        calls = []

        def which(name):
            calls.append(name)
            return "/usr/bin/sudo" if name == "sudo" else None

        argv, uses_sudo = firmware.build_flash_command(
            "/opt/fw/flasher", "main", "/opt/images/F5-Main.bin",
            platform_name="linux", which=which)
        self.assertTrue(uses_sudo)
        self.assertEqual(argv, [
            "/usr/bin/sudo", "--", "/opt/fw/flasher",
            "flash", "main", "/opt/images/F5-Main.bin",
        ])
        self.assertEqual(calls, ["sudo"])

        calls.clear()
        argv_rf, uses_sudo_rf = firmware.build_flash_command(
            "/opt/fw/flasher", "rf", "/opt/images/F5-RF.bin",
            platform_name="linux", which=which)
        self.assertFalse(uses_sudo_rf)
        self.assertEqual(argv_rf, [
            "/opt/fw/flasher", "flash", "rf", "/opt/images/F5-RF.bin",
        ])
        self.assertEqual(calls, [])

        argv_dongle, uses_sudo_dongle = firmware.build_flash_command(
            "/opt/fw/flasher", "dongle", "/opt/images/F5-Dongle.bin",
            platform_name="linux", which=which)
        self.assertFalse(uses_sudo_dongle)
        self.assertEqual(argv_dongle[0], "/opt/fw/flasher")

        with self.assertRaises(firmware.FirmwareError):
            firmware.build_flash_command(
                "/opt/fw/flasher", "main", "/x.bin",
                platform_name="linux", which=lambda _name: None)

    def test_windows_flash_has_no_sudo_and_requests_new_console(self):
        def which(_name):
            raise AssertionError("which must not be called on Windows")

        argv, uses_sudo = firmware.build_flash_command(
            "C:\\tools\\flydigi-vader-5-pro-flasher.exe", "main",
            "C:\\images\\F5 Main.bin", platform_name="win32", which=which)
        self.assertFalse(uses_sudo)
        self.assertEqual(argv, [
            "C:\\tools\\flydigi-vader-5-pro-flasher.exe",
            "flash", "main", "C:\\images\\F5 Main.bin",
        ])
        launch = firmware.prepare_flash_launch(
            "C:\\tools\\flydigi-vader-5-pro-flasher.exe", "main",
            "C:\\images\\F5 Main.bin", platform_name="win32", which=which)
        self.assertTrue(launch.new_console)
        self.assertFalse(launch.uses_sudo)
        self.assertEqual(launch.argv, tuple(argv))

    def test_linux_terminal_wrapper_keeps_argument_list_without_shell(self):
        mapping = {
            "sudo": "/usr/bin/sudo",
            "konsole": "/usr/bin/konsole",
        }
        launch = firmware.prepare_flash_launch(
            "/opt/fw/flasher", "main", "/opt/F5; rm -rf.bin",
            platform_name="linux", which=lambda name: mapping.get(name))
        self.assertFalse(launch.new_console)
        self.assertTrue(launch.uses_sudo)
        self.assertEqual(launch.argv, (
            "/usr/bin/konsole", "-e",
            "/usr/bin/sudo", "--", "/opt/fw/flasher",
            "flash", "main", "/opt/F5; rm -rf.bin",
        ))
        # The dangerous-looking path is a single argument, not shell syntax.
        self.assertEqual(launch.argv.count("/opt/F5; rm -rf.bin"), 1)

        mapping_rf = {"xterm": "/usr/bin/xterm"}
        launch_rf = firmware.prepare_flash_launch(
            "/opt/fw/flasher", "rf", "/opt/F5-RF bin.bin",
            platform_name="linux", which=lambda name: mapping_rf.get(name))
        self.assertFalse(launch_rf.new_console)
        self.assertFalse(launch_rf.uses_sudo)
        self.assertEqual(launch_rf.argv, (
            "/usr/bin/xterm", "-e", "/opt/fw/flasher",
            "flash", "rf", "/opt/F5-RF bin.bin",
        ))

        with self.assertRaises(firmware.FirmwareError):
            firmware.prepare_flash_launch(
                "/opt/fw/flasher", "rf", "/opt/F5-RF.bin",
                platform_name="linux", which=lambda _name: None)
        with self.assertRaises(firmware.FirmwareError):
            firmware.prepare_flash_launch(
                "/opt/fw/flasher", "rf", "/opt/F5-RF.bin",
                platform_name="darwin", which=lambda _name: "/usr/bin/xterm")


class ValidationTests(FirmwareTestBase):
    def test_binary_validation_accepts_official_name_and_rejects_unsafe_files(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            binary, image = _make_fake_files(directory,binary_name="flydigi-vader-5-pro-flasher")
            # POSIX executable permissions exist only on POSIX. Windows tests
            # still exercise filename, size, URL and EXE validation.
            selected = firmware.validate_binary(str(binary), "linux") if os.name=="posix" else firmware.validate_binary(str(_make_fake_files(directory,binary_name="flydigi-vader-5-pro-flasher.exe")[0]), "win32")
            if os.name=="nt":binary=directory/"flydigi-vader-5-pro-flasher.exe"
            self.assertEqual(selected["path"], str(binary.resolve()))
            self.assertEqual(selected["name"], binary.name)
            self.assertEqual(
                selected["sha256"],
                hashlib.sha256(binary.read_bytes()).hexdigest())

            wrong = directory / "other-tool"
            wrong.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            wrong.chmod(0o755)
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_binary(str(wrong), "linux")

            not_exec = directory / "flydigi-vader-5-pro-flasher-noexec"
            not_exec.write_text("data", encoding="utf-8")
            not_exec.chmod(0o644)
            if os.name=="posix":
                with self.assertRaises(firmware.FirmwareError):
                    firmware.validate_binary(str(not_exec), "linux")

            empty = directory / "flydigi-vader-5-pro-flasher-empty"
            empty.write_bytes(b"")
            empty.chmod(0o755)
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_binary(str(empty), "linux")

            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_binary(str(directory), "linux")

            windows_bin = directory / "flydigi-vader-5-pro-flasher.exe"
            windows_bin.write_bytes(b"MZfake")
            selected_win = firmware.validate_binary(str(windows_bin), "win32")
            self.assertEqual(selected_win["name"], windows_bin.name)
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_binary(str(not_exec), "win32")

            selected_image = firmware.validate_image(str(image))
            self.assertEqual(selected_image["size"], image.stat().st_size)
            self.assertEqual(
                selected_image["sha256"],
                hashlib.sha256(image.read_bytes()).hexdigest())

            empty_image = directory / "empty.bin"
            empty_image.write_bytes(b"")
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_image(str(empty_image))
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_image(str(directory))
            huge = directory / "huge.bin"
            huge.write_bytes(b"x" * (firmware.MAX_IMAGE_SIZE + 1))
            with self.assertRaises(firmware.FirmwareError):
                firmware.validate_image(str(huge))


class ControllerTests(FirmwareTestBase):
    def new_controller(self):
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        # Unit tests never even select a packaged production CLI.
        with mock.patch.object(firmware.native, 'bundled_binary_path', return_value=Path(state.name)/'absent'):
            controller = firmware.FirmwareController(terminal_state_dir=Path(state.name) / 'active')
        self.addCleanup(controller.cancelOperation)
        self.addCleanup(controller._external_timer.stop)
        return controller

    def test_initial_state_and_links_only_mode_never_launch_processes(self):
        controller = self.new_controller()
        self.assertFalse(controller.busy)
        self.assertFalse(controller.linksOnly)
        self.assertEqual(controller.journal, [])
        self.assertEqual(controller.projectUrl,
                         "https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher")
        self.assertEqual(controller.firmwareUrl,
                         "https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw")
        self.assertIn("releases", controller.releasesUrl)
        self.assertFalse(controller.canInspect)
        self.assertFalse(controller.canVerify)
        self.assertFalse(controller.canDryRun)
        self.assertFalse(controller.canFlash)
        self.assertIsNone(controller._process)

        directory, binary, image, log = self.make_temp_files()
        controller.setLinksOnly(True)
        self.assertTrue(controller.linksOnly)
        self.assertIn("ссылок", controller.flashBlockedReason)
        with mock.patch.object(firmware, "_spawn_detached") as spawn:
            controller.setBinary(str(binary))
            controller.setImage(str(image))
            controller.inspectDevice()
            controller.verifyImage()
            controller.dryRun()
            controller.startFlash()
            self.assertFalse(controller.busy)
            self.assertEqual(controller.binaryPath, "")
            self.assertEqual(controller.imagePath, "")
            self.assertFalse(controller.canInspect)
            self.assertFalse(controller.canFlash)
            spawn.assert_not_called()
        self.assertEqual(_read_log(log), [])
        self.assertIsNone(controller._process)
        self.assertIn("только ссылок", controller.status.lower())

        controller.setLinksOnly(False)
        self.assertFalse(controller.linksOnly)
        self.assertFalse(controller.preflightValid)
        self.assertTrue(any(entry["title"] == "Режим только ссылок"
                            for entry in controller.journal))

    def test_async_inspect_verify_dry_run_and_preflight(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        self.assertTrue(controller.binaryReady)
        self.assertTrue(controller.imageReady)
        self.assertTrue(controller.canInspect)
        self.assertTrue(controller.canVerify)
        self.assertTrue(controller.canDryRun)
        self.assertFalse(controller.canFlash)
        self.assertIn("verify", controller.flashBlockedReason)

        with _FakeEnv(log):
            controller.verifyImage()
            self.assertTrue(controller.busy)
            self.assertEqual(controller.operation, "verify")
            self.wait_idle(controller)
            self.assertEqual(controller.lastExitCode, 0)
            self.assertEqual(controller.lastAction, "verify")
            self.assertIn("FAKE OUTPUT verify rf " + str(image.resolve()),
                          controller.lastOutput)
            self.assertFalse(controller.canFlash)
            self.assertIn("dry run", controller.flashBlockedReason)

            controller.dryRun()
            self.wait_idle(controller)
            self.assertEqual(controller.lastExitCode, 0)
            self.assertEqual(controller.lastAction, "dry-run")
            self.assertIn("FAKE OUTPUT flash --dry-run rf",
                          controller.lastOutput)
            self.assertTrue(controller.preflightValid)
            self.assertTrue(controller.canFlash)
            self.assertEqual(controller.flashBlockedReason, "")
            # dry run alone after verify is enough, but inspect must not write.
            controller.inspectDevice()
            self.wait_idle(controller)
            self.assertEqual(controller.lastAction, "inspect")
            self.assertIn("FAKE OUTPUT inspect", controller.lastOutput)
            self.assertTrue(controller.preflightValid)

        calls = _read_log(log)
        self.assertEqual(calls[0]["argv"], ["verify", "rf", str(image.resolve())])
        self.assertEqual(calls[1]["argv"], [
            "flash", "--dry-run", "rf", str(image.resolve())])
        self.assertEqual(calls[2]["argv"], ["inspect"])

        titles = [entry["title"] for entry in controller.journal]
        self.assertTrue(any("verify: успешно" in title for title in titles))
        self.assertTrue(any("dry run: успешно" in title for title in titles))
        self.assertTrue(any("inspect: успешно" in title for title in titles))
        self.assertEqual(controller.journal[0]["kind"], "ok")

        controller.clearJournal()
        self.assertEqual(controller.journal, [])

    def test_preflight_resets_on_selection_or_target_change(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.preflightValid)

        controller.setTarget("main")
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)
        controller.setTarget("rf")
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)

        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.preflightValid)
        controller.setImage(str(image))
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)

        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.preflightValid)
        controller.setBinary(str(binary))
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)

    def test_failed_verify_and_dry_run_report_error_and_never_enable_flash(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with _FakeEnv(log, mode="fail"):
            controller.verifyImage()
            self.wait_idle(controller)
        self.assertEqual(controller.lastExitCode, 2)
        self.assertIn("simulated failure", controller.error)
        self.assertIn("simulated failure", controller.lastOutput)
        self.assertEqual(controller.journal[0]["kind"], "error")
        self.assertIn("verify: ошибка", controller.journal[0]["title"])
        self.assertFalse(controller.canFlash)

        with _FakeEnv(log, mode="ok"):
            controller.dryRun()
            self.wait_idle(controller)
        self.assertEqual(controller.lastExitCode, 0)
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)
        self.assertIn("verify", controller.flashBlockedReason)

        with _FakeEnv(log, mode="ok"):
            controller.verifyImage()
            self.wait_idle(controller)
        # verify and the earlier dry run both succeeded for the same selection.
        self.assertTrue(controller.canFlash)
        with _FakeEnv(log, mode="fail"):
            controller.dryRun()
            self.wait_idle(controller)
        self.assertFalse(controller.canFlash)
        self.assertEqual(controller.lastExitCode, 2)
        self.assertIn("dry run: ошибка", controller.journal[0]["title"])

    def test_verify_dry_run_then_real_flash_only_through_mocked_terminal(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.canFlash)
        self.assertEqual(len(_read_log(log)), 2)

        with mock.patch.object(firmware, "_spawn_detached") as spawn:
            with mock.patch.object(firmware, "_platform_name", return_value="linux"):
                with mock.patch.object(
                        firmware, "_which",
                        side_effect=lambda name: {
                            "sudo": "/usr/bin/sudo",
                            "konsole": "/usr/bin/konsole",
                        }.get(name)):
                    controller.startFlash()
            spawn.assert_called_once()
            argv, new_console = spawn.call_args.args
            self.assertFalse(new_console)
            self.assertEqual(argv[:2], ("/usr/bin/konsole", "-e"))
            self.assertEqual(argv[2], sys.executable)
            self.assertTrue(argv[4].endswith('terminal_worker.py'))
            self.assertEqual(argv[7:], (str(binary.resolve()), "flash", "rf", str(image.resolve())))
            self.assertTrue(controller.externalPending)
            self.assertNotIn("/usr/bin/sudo", argv)
        self.assertEqual(controller.lastAction, "flash")
        self.assertEqual(controller.lastExitCode, -1)
        self.assertFalse(controller.preflightValid)
        self.assertFalse(controller.canFlash)
        self.assertEqual(controller.journal[0]["kind"], "flash")
        self.assertIn("родная проверка CLI", controller.journal[0]["text"])
        self.assertIn("не выполняет запись в фоне",
                      controller.journal[0]["text"])
        # No real (non dry-run) flash command reached the mock CLI.
        for call in _read_log(log):
            argv = call["argv"]
            if argv and argv[0] == "flash":
                self.assertIn("--dry-run", argv)

        # A second immediate flash launch is blocked until checks are redone.
        with mock.patch.object(firmware, "_spawn_detached") as spawn_again:
            controller.startFlash()
            spawn_again.assert_not_called()

    def test_linux_main_real_flash_uses_sudo_inside_visible_terminal(self):
        directory, binary, image, log = self.make_temp_files(
            image_name="F5-Main.bin")
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("main")
        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.canFlash)

        def which(name):
            return {
                "sudo": "/usr/bin/sudo",
                "xterm": "/usr/bin/xterm",
                "x-terminal-emulator": None,
            }.get(name)

        with mock.patch.object(firmware, "_spawn_detached") as spawn:
            with mock.patch.object(firmware, "_platform_name", return_value="linux"):
                with mock.patch.object(firmware, "_which", side_effect=which):
                    controller.startFlash()
            spawn.assert_called_once()
            argv, new_console = spawn.call_args.args
            self.assertFalse(new_console)
            self.assertEqual(argv[:2], ("/usr/bin/xterm", "-e"))
            self.assertEqual(argv[2], sys.executable)
            self.assertTrue(argv[4].endswith('terminal_worker.py'))
            self.assertEqual(argv[7:], ("/usr/bin/sudo", "--", str(binary.resolve()),
                                       "flash", "main", str(image.resolve())))
        self.assertIn("sudo", controller.journal[0]["text"])
        for call in _read_log(log):
            if call["argv"] and call["argv"][0] == "flash":
                self.assertIn("--dry-run", call["argv"])

    def test_windows_real_flash_opens_new_console_without_sudo(self):
        directory, binary, image, log = self.make_temp_files(
            image_name="F5-RF.bin",
            binary_name="flydigi-vader-5-pro-flasher.exe")
        controller = self.new_controller()
        with mock.patch.object(firmware, "_platform_name", return_value="win32"):
            controller.setBinary(str(binary))
            controller.setImage(str(image))
            controller.setTarget("rf")
            with _FakeEnv(log):
                controller.verifyImage()
                self.wait_idle(controller)
                controller.dryRun()
                self.wait_idle(controller)
            self.assertTrue(controller.canFlash)
            with mock.patch.object(firmware, "_spawn_detached") as spawn:
                with mock.patch.object(firmware, "_which",
                                       side_effect=AssertionError(
                                           "which must not be called on Windows")):
                    controller.startFlash()
                spawn.assert_called_once()
                argv, new_console = spawn.call_args.args
                self.assertTrue(new_console)
                self.assertEqual(argv[0], sys.executable)
                self.assertTrue(argv[2].endswith('terminal_worker.py'))
                self.assertEqual(argv[5:], (str(binary.resolve()), "flash", "rf", str(image.resolve())))

    def test_start_flash_blocked_without_preflight_and_when_files_change(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with mock.patch.object(firmware, "_spawn_detached") as spawn:
            controller.startFlash()
            spawn.assert_not_called()
        self.assertIn("verify", controller.flashBlockedReason)

        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
            controller.dryRun()
            self.wait_idle(controller)
        self.assertTrue(controller.canFlash)
        calls_before = len(_read_log(log))
        image.write_bytes(b"changed-firmware-image-bytes")
        with mock.patch.object(firmware, "_spawn_detached") as spawn:
            controller.startFlash()
            spawn.assert_not_called()
        self.assertFalse(controller.canFlash)
        self.assertFalse(controller.preflightValid)
        self.assertIn("изменился", controller.error)
        self.assertEqual(controller.journal[0]["kind"], "error")
        self.assertEqual(controller.journal[0]["title"], "Прошивка не запущена")
        self.assertEqual(len(_read_log(log)), calls_before)

        # verify itself refuses to run changed files before spawning QProcess.
        with _FakeEnv(log):
            controller.verifyImage()
        self.assertFalse(controller.busy)
        self.assertIn("изменился", controller.error)
        self.assertEqual(len(_read_log(log)), calls_before)

    def test_binary_change_is_detected_before_inspect_or_verify(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        binary.write_text(binary.read_text(encoding="utf-8") + "# changed\n",
                          encoding="utf-8")
        binary.chmod(0o755)
        with _FakeEnv(log):
            controller.inspectDevice()
            self.assertFalse(controller.busy)
        self.assertIn("изменился", controller.error)
        self.assertEqual(_read_log(log), [])

    def test_cancel_stops_read_only_process_and_logs_warning(self):
        directory, binary, image, log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with _FakeEnv(log, mode="sleep"):
            controller.verifyImage()
            self.assertTrue(self.wait_until(
                lambda: controller._process is not None
                and controller._process.state()
                == firmware.QProcess.ProcessState.Running, 3.0))
            controller.cancelOperation()
            self.wait_idle(controller, 3.0)
        self.assertFalse(controller.busy)
        self.assertEqual(controller.lastExitCode != 0, True)
        self.assertEqual(controller.journal[0]["kind"], "warn")
        self.assertIn("отменено", controller.journal[0]["title"])
        self.assertFalse(controller.canFlash)

    def test_shell_metacharacters_in_paths_are_passed_as_single_arguments(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        directory = Path(holder.name)
        weird_name = "F5; touch INJECTED.bin; $(touch INJECTED2.bin).bin"
        binary, image = _make_fake_files(directory, image_name=weird_name)
        log = directory / "calls.jsonl"
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        controller.setTarget("rf")
        with _FakeEnv(log):
            controller.verifyImage()
            self.wait_idle(controller)
        calls = _read_log(log)
        self.assertEqual(calls[0]["argv"], ["verify", "rf", str(image.resolve())])
        self.assertFalse((directory / "INJECTED.bin").exists())
        self.assertFalse((directory / "INJECTED2.bin").exists())
        self.assertFalse((Path.cwd() / "INJECTED.bin").exists())
        self.assertFalse((Path.cwd() / "INJECTED2.bin").exists())

    def test_file_url_conversion_for_qml_file_dialog(self):
        directory, binary, image, _log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(binary.as_uri())
        controller.setImage(image.as_uri())
        self.assertEqual(controller.binaryPath, str(binary.resolve()))
        self.assertEqual(controller.imagePath, str(image.resolve()))

    def test_invalid_selection_clears_previous_file_and_reports_error(self):
        directory, binary, image, _log = self.make_temp_files()
        controller = self.new_controller()
        controller.setBinary(str(binary))
        controller.setImage(str(image))
        self.assertTrue(controller.binaryReady)
        controller.setBinary(str(directory / "missing-flasher"))
        self.assertFalse(controller.binaryReady)
        self.assertEqual(controller.binaryPath, "")
        self.assertIn("не выбран", controller.status.lower())
        controller.setImage(str(directory / "missing.bin"))
        self.assertFalse(controller.imageReady)
        self.assertEqual(controller.imagePath, "")


class QmlStaticTests(unittest.TestCase):
    def test_firmware_page_contract_and_safe_actions(self):
        path = QT_DIR / "qml" / "FirmwarePage.qml"
        text = path.read_text(encoding="utf-8")
        self.assertIn("required property var firmware", text)
        passive_catalog_loader = 'Component.onCompleted: if (active) setSource("FirmwareCatalogPanel.qml", {catalog: firmwareCatalogController, firmware: firmwarePage.firmware, theme: firmwarePage.theme, translator: firmwarePage.tr})'
        self.assertLessEqual(text.count(passive_catalog_loader), 1)
        self.assertNotIn("Component.onCompleted", text.replace(passive_catalog_loader, ""))
        self.assertNotIn("Timer {", text)
        for needle in (
            "firmware.setBinary(",
            "firmware.setImage(",
            "firmware.inspectDevice()",
            "firmware.verifyImage()",
            "firmware.dryRun()",
            "firmware.startFlash()",
            "firmware.cancelOperation()",
            "firmware.flashBlockedReason",
            "родн",
            "sudo",
        ):
            self.assertIn(needle, text)
        # The GitHub-only mode is not exposed as a checkbox in the page.
        self.assertNotIn("firmware.setLinksOnly", text)
        self.assertNotIn("Только ссылки", text)
        for link in ("firmware.projectUrl", "firmware.releasesUrl", "firmware.firmwareUrl", "Qt.openUrlExternally"):
            self.assertIn(link, text)
        # Real flash button must be gated by preflight and an explicit dialog.
        self.assertIn("enabled: firmware.canFlash", text)
        self.assertIn("flashAck.checked", text)
        self.assertIn("firmware.startFlash()", text)


if __name__ == "__main__":
    unittest.main()
