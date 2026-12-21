"""Linux-only repair for the BR23 UBOOT USB Mass Storage interface.

Only the interface belonging to the discovered 4c4a:2342 BR23 device may be
unbound/rebound or have its SCSI host rescanned. Other disks are never touched.
"""
from __future__ import annotations

import os
from pathlib import Path


class StorageRepairError(RuntimeError):
    pass


def _read(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return ''


def _write(path, value):
    try:
        Path(path).write_text(value, encoding='utf-8')
    except OSError as exc:
        raise StorageRepairError(f'cannot write {path}: {exc}') from exc


def find_br23(sysfs_usb_root=Path('/sys/bus/usb/devices'), port=None,
              sysfs_class=Path('/sys/class')):
    """Return (usb_port, interface_names) for exactly one 4c4a:2342 device."""
    root = Path(sysfs_usb_root)
    candidates = []
    if root.is_dir():
        for entry in sorted(root.iterdir(), key=lambda p: p.name):
            if ':' in entry.name:
                continue
            vendor = _read(entry / 'idVendor').lower()
            product = _read(entry / 'idProduct').lower()
            if vendor == '4c4a' and product == '2342':
                if port is not None and entry.name != port:
                    continue
                candidates.append(entry)
    if not candidates:
        raise StorageRepairError('BR23 UBOOT USB device 4c4a:2342 not found')
    if len(candidates) != 1:
        raise StorageRepairError('more than one BR23 UBOOT USB device found; refusing repair')
    device = candidates[0]
    interfaces = []
    for child in sorted(device.parent.glob(device.name + ':*'), key=lambda p: p.name):
        if not child.name.startswith(device.name + ':'):
            continue
        if _read(child / 'bInterfaceClass').lower() == '08':
            interfaces.append(child.name)
    if not interfaces:
        raise StorageRepairError('BR23 device has no USB Mass Storage interface')
    return device.name, interfaces


def _driver_of(interface_name, sysfs_bus_usb_drivers=Path('/sys/bus/usb/drivers')):
    drivers = Path(sysfs_bus_usb_drivers)
    for driver in sorted(drivers.glob('*')):
        link = driver / interface_name
        if link.exists() or link.is_symlink():
            return driver, link
    return None, None


def _scsi_hosts_for(port, sysfs_class):
    hosts = []
    for host in sorted((Path(sysfs_class) / 'scsi_host').glob('host*')):
        try:
            resolved = str(host.resolve())
        except OSError:
            continue
        if f'/{port}/' in resolved or f'/{port}:' in resolved:
            hosts.append(host)
    return hosts


def repair_br23_storage(*, sysfs_usb_root=Path('/sys/bus/usb/devices'),
                        sysfs_bus_usb_drivers=Path('/sys/bus/usb/drivers'),
                        sysfs_class=Path('/sys/class'), port=None, execute=False):
    """Rescan/rebind only the BR23 Mass Storage interface.

    Returns a list of planned/performed actions. With `execute=False` it only
    validates and describes the actions.
    """
    port, interfaces = find_br23(sysfs_usb_root, port=port, sysfs_class=sysfs_class)
    if len(interfaces) != 1:
        raise StorageRepairError(
            f'ambiguous BR23 mass-storage interfaces: {interfaces}')
    interface = interfaces[0]
    driver, link = _driver_of(interface, sysfs_bus_usb_drivers)
    actions = []
    if driver is not None and driver.name != 'usb-storage':
        actions.append(('unbind', driver.name, interface))
        if execute:
            _write(driver / 'unbind', interface)
        driver = None
        link = None
    if driver is None:
        storage = Path(sysfs_bus_usb_drivers) / 'usb-storage'
        if not storage.is_dir():
            raise StorageRepairError('usb-storage driver is not available')
        actions.append(('bind', 'usb-storage', interface))
        if execute:
            _write(storage / 'bind', interface)
    hosts = _scsi_hosts_for(port, sysfs_class)
    if not hosts:
        # Binding creates a new host; sysfs scan is optional.
        if not any(action[0] == 'bind' for action in actions):
            raise StorageRepairError('no SCSI host is associated with the BR23 port')
    for host in hosts:
        scan = host / 'scan'
        actions.append(('rescan', host.name, '- - -'))
        if execute and scan.exists():
            _write(scan, '- - -')
    return actions
