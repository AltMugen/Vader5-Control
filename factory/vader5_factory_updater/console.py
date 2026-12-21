"""Official FirmwareConsole invocation, output checks and Wine preparation."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from . import constants
from .kit import KitError, verify_file

VENDOR_ID_TEXT = f'{constants.VENDOR_ID:04x}'
PRODUCT_ID_TEXT = f'{constants.PRODUCT_ID:04x}'


class ConsoleError(RuntimeError):
    pass


@dataclass(frozen=True)
class ConsoleResult:
    returncode: int
    stdout: str
    stderr: str
    success: bool
    progress: tuple


def console_arguments(phase, asset_path):
    return [
        '--device_id', 'f5',
        '--chip_module', str(phase['chip_module']),
        '--chip_type', str(phase['chip_type']),
        '--url', str(asset_path),
        '--vendor_id', VENDOR_ID_TEXT,
        '--product_id', PRODUCT_ID_TEXT,
    ]


def check_console_output(returncode, stdout, stderr=''):
    text = (stdout or '')
    err = (stderr or '')
    success = bool(re.search(r'success', text, re.I)) and not bool(
        re.search(r'fail(?:ed|ure)?', text, re.I))
    progress = tuple(int(float(m)) for m in re.findall(r'Progress:\s*(\d+(?:\.\d+)?)\s*%', text, re.I))
    if returncode != 0:
        success = False
    if re.search(r'fail(?:ed|ure)?', err, re.I):
        success = False
    if err.strip():
        # The official Electron wrapper treats any stderr as failure; Wine is
        # run with WINEDEBUG=-all so normal runs remain quiet.
        success = False
    return ConsoleResult(returncode, text, err, success, progress)


def run_console_command(command, *, cwd=None, env=None, timeout=240, runner=subprocess.run):
    try:
        if runner is subprocess.run:
            proc = subprocess.run(command, cwd=str(cwd) if cwd else None, env=env,
                                  capture_output=True, text=True, timeout=timeout)
        else:
            proc = runner(command, cwd=cwd, env=env, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise ConsoleError(f'FirmwareConsole timed out after {timeout}s') from exc
    result = check_console_output(proc.returncode, proc.stdout, proc.stderr)
    if not result.success:
        raise ConsoleError(
            f'FirmwareConsole failed (exit {proc.returncode}): '
            f'{(proc.stdout or "").strip()} {(proc.stderr or "").strip()}'.strip())
    return result


def prepare_wine_firmware(kit, workdir, proxy_dll):
    """Copy the official firmware tree and install our proxy as the JL DLL."""
    workdir = Path(workdir)
    if workdir.exists():
        raise ConsoleError(f'Wine work directory exists: {workdir}')
    workdir.mkdir(parents=True)
    kit.firmware_tree_copy(workdir)
    original = workdir / 'jl_firmware_upgrade_x64.dll'
    backup = workdir / 'jl_firmware_upgrade_x64.orig.dll'
    if not original.is_file():
        raise ConsoleError('kit is missing the official JL DLL')
    # Check the kit DLL hash before renaming it for our proxy.
    verify_file(original, constants.OFFICIAL_FILES['jl_firmware_upgrade_x64.dll']['sha256'])
    original.replace(backup)
    proxy = Path(proxy_dll)
    if not proxy.is_file():
        raise ConsoleError(f'proxy DLL not found: {proxy}')
    shutil.copy2(proxy, original)
    return workdir


def wine_windows_path(path):
    absolute = Path(path).resolve()
    return 'Z:' + str(absolute).replace('/', '\\')


def wine_command(kit, phase, asset, workdir, proxy_dll, *, bridge=None,
                 wine='wine', prefix=None):
    prepare_wine_firmware(kit, workdir, proxy_dll)
    exe = Path(workdir) / 'FirmwareConsole.exe'
    url = wine_windows_path(asset)
    args = [wine, str(exe)] + console_arguments(phase, url)
    env = dict(os.environ)
    env['DOTNET_SYSTEM_GLOBALIZATION_INVARIANT'] = '1'
    env['WINEDEBUG'] = '-all'
    if prefix:
        env['WINEPREFIX'] = str(prefix)
    if bridge:
        env['VADER5_BRIDGE_PORT'] = str(bridge['port'])
        env['VADER5_BRIDGE_TOKEN'] = bridge['token']
        env['VADER5_BRIDGE_DRIVE'] = bridge.get('drive', 'D')
    return args, env, exe.parent


def run_wine_console(kit, phase, asset, workdir, proxy_dll, *, bridge=None,
                     timeout=240, runner=subprocess.run, wine='wine', prefix=None):
    args, env, cwd = wine_command(kit, phase, asset, workdir, proxy_dll,
                                  bridge=bridge, wine=wine, prefix=prefix)
    return run_console_command(args, cwd=cwd, env=env, timeout=timeout, runner=runner)


def run_native_console(kit, phase, asset, *, timeout=240, runner=subprocess.run):
    exe = kit.firmware_console
    args = [str(exe)] + console_arguments(phase, str(Path(asset).resolve()))
    env = dict(os.environ)
    return run_console_command(args, cwd=str(exe.parent), env=env,
                               timeout=timeout, runner=runner)
