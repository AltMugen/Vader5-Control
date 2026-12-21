"""Command-line interface for the local Vader 5 Pro factory updater."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from . import constants, kit, messages, planner, platforms, updater


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIST = ROOT / 'dist' / 'kit'
DEFAULT_CACHE = ROOT / 'cache' / 'official'
DEFAULT_PROXY = ROOT / 'dist' / 'build' / 'jl_firmware_upgrade_x64.dll'


def _platform(args):
    kit_root = Path(args.dist)
    local_kit = kit.Kit(kit_root)
    local_kit.verify()
    if os.name == 'nt':
        return platforms.WindowsPlatform(
            local_kit, console_timeout=args.console_timeout)
    proxy = Path(args.proxy_dll) if getattr(args, 'proxy_dll', None) else DEFAULT_PROXY
    if not proxy.is_file():
        env_proxy = os.environ.get('VADER5_BRIDGE_PROXY')
        if env_proxy:
            proxy = Path(env_proxy)
    if not proxy.is_file():
        packaged = ROOT / 'vader5_factory_updater' / 'linux_bridge' / 'jl_firmware_upgrade_x64.dll'
        if packaged.is_file():
            proxy = packaged
    return platforms.LinuxPlatform(
        local_kit, proxy_dll=proxy, wine=args.wine,
        wineprefix=args.wineprefix, work_parent=args.work_dir,
        console_timeout=args.console_timeout)


def _describe(info):
    return {
        'device_type': info.model,
        'connection': 'USB cable' if info.cable else 'USB receiver' if info.receiver else 'unknown',
        'dialect': 'GPA6' if info.gpa6 else 'legacy',
        'main': info.main_text,
        'si': info.si_text,
        'rf': info.rf_text,
        'receiver': info.dongle_text,
        'features': f'0x{info.features:02x}',
    }


def _stage_printer(lang):
    def show(stage):
        suffix = f' {stage.progress}%' if stage.progress is not None else ''
        detail = f' {stage.detail}' if stage.detail else ''
        print(f"[{stage.phase['name']}] {stage.state}{suffix}{detail}", flush=True)
    return show


def _confirm(args, lang, key):
    if args.dry_run:
        return False
    if args.yes:
        return True
    print(messages.text(lang, key))
    answer = sys.stdin.readline().strip()
    if answer != 'YES':
        raise SystemExit(messages.text(lang, 'cancelled'))
    return True


def command_fetch_kit(args):
    images = {}
    for spec in args.image or []:
        if '=' not in spec:
            raise SystemExit('--image expects TYPE=PATH (main, rf, dongle)')
        key, path = spec.split('=', 1)
        if key not in constants.OFFICIAL_IMAGES:
            raise SystemExit(f'unknown image key: {key}')
        images[key] = Path(path)
    platform_name = 'windows' if os.name == 'nt' else 'linux'
    local = kit.assemble_kit(
        Path(args.dist), Path(args.cache), installer=Path(args.installer) if args.installer else None,
        image_files=images, platform=platform_name,
        include_legacy=not args.no_legacy)
    print(f'Kit assembled and verified: {local.root}')
    for item in local.verify(include_legacy=not args.no_legacy):
        print(f'{item.sha256}  {item.name}')


def command_verify_kit(args):
    local = kit.Kit(args.dist)
    files = local.verify(include_legacy=not args.no_legacy)
    print(messages.text(args.lang, 'kit_ok'))
    for item in files:
        print(f'{item.sha256}  {item.name}')


def command_inspect(args):
    local = kit.Kit(args.dist)
    local.verify()
    if os.name == 'nt':
        platform = platforms.WindowsPlatform(local)
    else:
        proxy = Path(args.proxy_dll) if args.proxy_dll else DEFAULT_PROXY
        if not proxy.is_file():
            packaged = ROOT / 'vader5_factory_updater' / 'linux_bridge' / 'jl_firmware_upgrade_x64.dll'
            if packaged.is_file():
                proxy = packaged
        platform = platforms.LinuxPlatform(local, proxy_dll=proxy,
                                           wine=args.wine, wineprefix=args.wineprefix)
    try:
        with platform.open_controller() as ctrl:
            info = ctrl.info
        print(messages.text(args.lang, 'inspect'))
        for key, value in _describe(info).items():
            print(f'{key}: {value}')
        print('controller phases:', [p['name'] for p in planner.plan_controller(info)]
              if info.cable else '-')
        if info.receiver:
            try:
                print('receiver phases:', [p['name'] for p in planner.plan_receiver(info)])
            except planner.PlanError as exc:
                print('receiver plan refused:', exc)
    finally:
        platform.close()


def _run_update(args, lang, receiver=False):
    local = kit.Kit(args.dist)
    local.verify()
    platform = _platform(args)
    engine = updater.UpdaterEngine(
        local, platform, console_delay=args.console_delay,
        transition_timeout=args.transition_timeout,
        reconnect_timeout=args.reconnect_timeout,
        progress=_stage_printer(lang))
    try:
        info = engine.read_info()
        phases = (planner.plan_receiver(info) if receiver
                  else planner.plan_controller(info))
        print(messages.text(lang, 'plan_receiver' if receiver else 'plan_controller'))
        if not phases:
            print(messages.text(lang, 'complete'))
            return 0
        for phase in phases:
            print(messages.text(lang, 'phase', name=phase['name'], label=phase['label']))
        print(messages.text(lang, 'warning'))
        if args.dry_run:
            print(messages.text(lang, 'dry_run'))
            return 0
        if not _confirm(args, lang, 'confirm_receiver' if receiver else 'confirm_controller'):
            print(messages.text(lang, 'dry_run'))
            return 0
        if receiver:
            final, _ = engine.run_receiver()
        else:
            final, _ = engine.run_controller()
        print(messages.text(lang, 'inspect'))
        for key, value in _describe(final).items():
            print(f'{key}: {value}')
        print(messages.text(lang, 'success'))
        return 0
    except (planner.PlanError, platforms.PlatformError, updater.UpdateError,
            kit.KitError, RuntimeError) as exc:
        print(messages.text(lang, 'failed'), exc, file=sys.stderr)
        return 1
    finally:
        platform.close()


def command_update_controller(args):
    return _run_update(args, args.lang, receiver=False)


def command_update_receiver(args):
    return _run_update(args, args.lang, receiver=True)


def command_rollback(args):
    import subprocess
    from . import rollback
    print("Beta: Main 7.2.2.8 -> 7.1.5.4. SI 3.6.0.5 and RF 1.0.4.8 stay installed.")
    print("Settings may be incompatible. Keep USB power stable. No automatic retry.")
    platform = _platform(args)
    try:
        result = rollback.run(platform, args.flasher, args.image, dry_run=not args.write)
        print(_describe(result) if result else "Dry run completed. No write requested.")
        return 0
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print("Rollback stopped:", exc, file=sys.stderr)
        return 1
    finally:
        platform.close()


def build_parser():
    parser = argparse.ArgumentParser(description='Vader 5 Pro factory transition CLI')
    parser.add_argument('--lang', choices=('ru', 'en'), default=messages.detect_language())
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('fetch-kit', help='assemble dist kit from verified official inputs')
    p.add_argument('--dist', default=str(DEFAULT_DIST))
    p.add_argument('--cache', default=str(DEFAULT_CACHE))
    p.add_argument('--installer', help='local Space Station 4.2.2.3 installer (hash checked)')
    p.add_argument('--image', action='append', help='KEY=PATH local official CDN image')
    p.add_argument('--no-legacy', action='store_true')
    p.set_defaults(func=command_fetch_kit)

    p = sub.add_parser('verify-kit', help='verify local dist kit hashes only')
    p.add_argument('--dist', default=str(DEFAULT_DIST))
    p.add_argument('--no-legacy', action='store_true')
    p.set_defaults(func=command_verify_kit)

    def add_common(p):
        p.add_argument('--dist', default=str(DEFAULT_DIST))
        p.add_argument('--yes', action='store_true')
        p.add_argument('--dry-run', action='store_true')
        p.add_argument('--console-delay', type=float, default=5.0)
        p.add_argument('--transition-timeout', type=float, default=45.0)
        p.add_argument('--reconnect-timeout', type=float, default=45.0)
        p.add_argument('--console-timeout', type=float, default=240.0)
        p.add_argument('--proxy-dll')
        p.add_argument('--wine', default='wine')
        p.add_argument('--wineprefix')
        p.add_argument('--work-dir')

    p = sub.add_parser('inspect', help='read device identity/versions (no writes)')
    p.add_argument('--dist', default=str(DEFAULT_DIST))
    p.add_argument('--proxy-dll')
    p.add_argument('--wine', default='wine')
    p.add_argument('--wineprefix')
    p.set_defaults(func=command_inspect)

    p = sub.add_parser('update-controller',
                       help='update wired controller in SI -> RF -> Main order')
    add_common(p)
    p.set_defaults(func=command_update_controller)

    p = sub.add_parser('rollback-main', help='Beta: Main 7.1.5.4 only, preserve SI and RF')
    p.add_argument('--dist', default=str(DEFAULT_DIST))
    p.add_argument('--flasher', required=True)
    p.add_argument('--image', required=True)
    p.add_argument('--write', action='store_true', help='run interactive flasher after dry run')
    p.set_defaults(func=command_rollback, console_timeout=240, wine='wine',
                   wineprefix=None, work_dir=None)

    p = sub.add_parser('update-receiver',
                       help='update USB receiver separately in dongle mode')
    add_common(p)
    p.set_defaults(func=command_update_receiver)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
