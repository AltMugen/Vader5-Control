"""Platform USB discovery helpers (no real devices are opened by tests)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import subprocess


@dataclass(frozen=True)
class UsbDevice:
    vendor: int
    product: int
    port: str
    product_name: str = ''
    path: str = ''


def read_text(path):
    try:
        return path.read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return ''


def discover_linux(sysfs_root=Path('/sys/bus/usb/devices')):
    """Enumerate USB devices from sysfs; ignore interface entries with colons."""
    root = Path(sysfs_root)
    result = []
    if not root.is_dir():
        return result
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if ':' in entry.name:
            continue
        vendor = read_text(entry / 'idVendor')
        product = read_text(entry / 'idProduct')
        if not vendor or not product:
            continue
        try:
            result.append(UsbDevice(int(vendor, 16), int(product, 16),
                                    entry.name, read_text(entry / 'product'),
                                    str(entry)))
        except ValueError:
            continue
    return result


def find_unique(devices, vendor, product):
    matches = [d for d in devices if d.vendor == vendor and d.product == product]
    if not matches:
        return None
    if len(matches) != 1:
        ports = ', '.join(d.port for d in matches)
        raise RuntimeError(f'multiple USB devices {vendor:04x}:{product:04x} found: {ports}')
    return matches[0]


_PS_SCRIPT = r"""
$ids = @('USB\\VID_37D7&PID_2401','USB\\VID_4C4A&PID_2342','USB\\VID_057E&PID_2009')
$rows = @()
Get-CimInstance Win32_PnPEntity | Where-Object {
  $id = $_.PNPDeviceID
  ($id -like 'USB\VID_37D7&PID_2401*' -or $id -like 'USB\VID_4C4A&PID_2342*' -or $id -like 'USB\VID_057E&PID_2009*')
} | ForEach-Object {
  $rows += [pscustomobject]@{ PnpId=$_.PNPDeviceID; Name=$_.Name; Location=$_.Location }
}
$rows | ConvertTo-Json -Compress
"""


def discover_windows(runner=subprocess.run):
    """Enumerate relevant USB PnP entities through PowerShell CIM.

    Returns UsbDevice entries with the PNP instance id as `port`. PowerShell
    emits one JSON object for one row or a list for several.
    """
    result = runner(['powershell.exe', '-NoProfile', '-Command', _PS_SCRIPT],
                    capture_output=True, text=True, timeout=20)
    if result.returncode != 0:
        raise RuntimeError('PowerShell USB enumeration failed: ' +
                           (result.stderr or result.stdout).strip())
    text = (result.stdout or '').strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise RuntimeError('PowerShell USB enumeration returned invalid JSON') from exc
    rows = data if isinstance(data, list) else [data]
    devices = []
    for row in rows:
        pnp = str(row.get('PnpId', '')).upper()
        if 'VID_37D7&PID_2401' in pnp:
            vid, pid = 0x37d7, 0x2401
        elif 'VID_4C4A&PID_2342' in pnp:
            vid, pid = 0x4c4a, 0x2342
        elif 'VID_057E&PID_2009' in pnp:
            vid, pid = 0x057e, 0x2009
        else:
            continue
        devices.append(UsbDevice(vid, pid, pnp, str(row.get('Name', '')),
                                 str(row.get('Location', ''))))
    return devices
