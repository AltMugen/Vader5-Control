#!/usr/bin/env python3
"""Local Linux SCSI bridge for the official JieLi/Wine updater.

The proxy DLL inside Wine forwards raw-disk requests only for its configured
drive letter. This server maps the request to SG_IO on exactly one /dev/sgN
node whose sysfs ancestry is the single 4c4a:2342 BR23/UBOOT1.00 USB device.
It never exposes block devices or other disks. Without --write only the
verified read/RAM-loader requests are accepted; with --write only bounded
vendor CDBs are accepted.
"""
from __future__ import annotations

import argparse
import ctypes
import fcntl
import json
import os
from pathlib import Path
import secrets
import socket
import socketserver
import struct
import sys

MAGIC = 0x4A4C4252
DEFAULT_TOKEN = b'F5-BR23-8-1.3!\x00\x00'  # exactly 16 bytes

HEADER = struct.Struct('<I16sBB2xII16s')
REPLY = struct.Struct('<IIIII')

SG_IO = 0x2285
SG_INTERFACE_ID_ORIG = ord('S')
SG_DXFER_NONE = 0
SG_DXFER_TO_DEV = -1
SG_DXFER_FROM_DEV = -2

ALLOWED_SCSI_OPCODES = frozenset((0x12, 0xF5, 0xFB, 0xFC, 0xFD))
MAX_SIZE = 1048576


class sg_io_hdr(ctypes.Structure):
    _fields_ = [
        ('interface_id', ctypes.c_int),
        ('dxfer_direction', ctypes.c_int),
        ('cmd_len', ctypes.c_ubyte),
        ('mx_sb_len', ctypes.c_ubyte),
        ('iovec_count', ctypes.c_ushort),
        ('dxfer_len', ctypes.c_uint),
        ('dxferp', ctypes.c_void_p),
        ('cmdp', ctypes.c_void_p),
        ('sbp', ctypes.c_void_p),
        ('timeout', ctypes.c_uint),
        ('flags', ctypes.c_uint),
        ('pack_id', ctypes.c_int),
        ('usr_ptr', ctypes.c_void_p),
        ('status', ctypes.c_ubyte),
        ('masked_status', ctypes.c_ubyte),
        ('msg_status', ctypes.c_ubyte),
        ('sb_len_wr', ctypes.c_ubyte),
        ('host_status', ctypes.c_ushort),
        ('driver_status', ctypes.c_ushort),
        ('resid', ctypes.c_int),
        ('duration', ctypes.c_uint),
        ('info', ctypes.c_uint),
    ]


class TargetError(RuntimeError):
    pass


def _read_text(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return ''


def find_target(sysfs_usb_root=Path('/sys/bus/usb/devices'),
                sysfs_scsi=Path('/sys/class/scsi_generic'),
                dev_root=Path('/dev'), requested_port=None, requested_sg=None):
    """Dynamically resolve the single BR23/UBOOT1.00 mass-storage node."""
    sysfs_usb_root = Path(sysfs_usb_root)
    sysfs_scsi = Path(sysfs_scsi)
    dev_root = Path(dev_root)
    usb = []
    if sysfs_usb_root.is_dir():
        for entry in sorted(sysfs_usb_root.iterdir(), key=lambda p: p.name):
            if ':' in entry.name:
                continue
            if (_read_text(entry / 'idVendor').lower() == '4c4a' and
                    _read_text(entry / 'idProduct').lower() == '2342'):
                if requested_port and entry.name != requested_port:
                    continue
                usb.append(entry)
    if not usb:
        raise TargetError('BR23 UBOOT USB device 4c4a:2342 not found')
    if len(usb) != 1:
        raise TargetError('multiple 4c4a:2342 devices found; refusing to choose')
    device = usb[0]
    real_device = device.resolve()
    matches = []
    if sysfs_scsi.is_dir():
        for entry in sorted(sysfs_scsi.glob('sg*'), key=lambda p: p.name):
            if requested_sg and entry.name != requested_sg:
                continue
            scsi_dev = entry / 'device'
            try:
                resolved = scsi_dev.resolve()
            except OSError:
                continue
            if resolved != real_device and real_device not in resolved.parents:
                # Also accept the sysfs symlink directory form when not resolvable.
                if not str(resolved).startswith(str(real_device)):
                    continue
            vendor = _read_text(scsi_dev / 'vendor')
            model = _read_text(scsi_dev / 'model')
            if vendor != 'BR23' or model != 'UBOOT1.00':
                continue
            dev_path = dev_root / entry.name
            if not dev_path.exists():
                continue
            matches.append((entry.name, dev_path, str(scsi_dev.resolve())))
    if not matches:
        raise TargetError('no BR23 UBOOT1.00 SCSI node belongs to the USB device')
    if len(matches) != 1:
        raise TargetError('multiple BR23 SCSI nodes found; refusing to choose')
    sg_name, dev_path, scsi_real = matches[0]
    devnum = _read_text(device / 'devnum')
    if not devnum:
        raise TargetError('USB devnum unavailable')
    return {
        'port': device.name,
        'usb_path': str(real_device),
        'sg': sg_name,
        'dev_path': str(dev_path),
        'devnum': devnum,
        'scsi_real': scsi_real,
    }


def allowed_request(cdb, direction, size, write_enabled):
    """Return (allowed, reason). Strict, fail-closed CDB guard."""
    try:
        cdb = bytes(cdb)
    except (TypeError, ValueError):
        return False, 'invalid CDB'
    if not cdb:
        return False, 'empty CDB'
    if len(cdb) > 16 or direction not in (0, 1, 2):
        return False, 'invalid SCSI request'
    if not 0 <= size <= MAX_SIZE:
        return False, 'size out of bounds'
    opcode = cdb[0]
    if opcode not in ALLOWED_SCSI_OPCODES:
        return False, 'SCSI opcode is not a Flydigi vendor command'
    if opcode == 0x12:
        return ((direction == 1 and 1 <= size <= 256,
                 'inquiry' if direction == 1 and 1 <= size <= 256 else 'invalid inquiry'))
    op = cdb[:2]
    read = (direction == 1 and (
        (opcode in (0xF5, 0xFC) and size <= 256) or
        op in (b'\xfd\x07', b'\xfd\x05', b'\xfc\x03', b'\xfc\x09',
               b'\xfc\x0a', b'\xfc\x0b', b'\xfc\x0e', b'\xfc\x13',
               b'\xfc\x14', b'\xfc\x15', b'\xfc\x16')))
    ram_upload = (direction == 0 and op == b'\xfb\x06' and len(cdb) >= 8 and
                  0x12000 <= int.from_bytes(cdb[2:6], 'big') <= 0x2c000 - size and
                  0 < size <= 512 and int.from_bytes(cdb[6:8], 'big') == size)
    ram_jump = (direction in (1, 2) and op == b'\xfb\x08' and len(cdb) >= 8 and
                int.from_bytes(cdb[2:6], 'big') == 0x12000 and size <= 512)
    query = direction == 0 and opcode == 0xFC and size == 256 and len(cdb) == 16
    if read or ram_upload or ram_jump or query:
        return True, 'verified read/loader request'
    if write_enabled:
        # Official DLL flash protocol uses only these vendor opcodes. Reject
        # generic disk opcodes above even in write mode.
        return True, 'vendor write enabled'
    return False, 'flash guard denied (read-only bridge)'


def deny_reply():
    return REPLY.pack(MAGIC, 13, 0, 0, 0)


def parse_request_header(raw):
    if len(raw) != HEADER.size:
        raise ValueError('short header')
    magic, token, direction, cdb_len, size, timeout, raw_cdb = HEADER.unpack(raw)
    if magic != MAGIC:
        raise ValueError('bad magic')
    if len(token) != 16:
        raise ValueError('bad token length')
    if not 1 <= cdb_len <= 16 or direction > 2 or size > MAX_SIZE:
        raise ValueError('invalid request bounds')
    if timeout > 120000:
        raise ValueError('timeout out of bounds')
    return token, direction, cdb_len, size, timeout, raw_cdb[:cdb_len]


def normalize_token(value):
    if value is None:
        return DEFAULT_TOKEN
    raw = value.encode('utf-8') if isinstance(value, str) else bytes(value)
    if len(raw) == 32:
        try:
            decoded = bytes.fromhex(raw.decode('ascii'))
            if len(decoded) == 16:
                return decoded
        except (ValueError, UnicodeDecodeError):
            pass
    if len(raw) == 16:
        return raw
    raise ValueError('bridge token must be 16 raw bytes or 32 hex characters')


class Bridge:
    """Owns the verified SCSI handle and executes guarded requests."""

    def __init__(self, *, write=False, sysfs_usb_root=Path('/sys/bus/usb/devices'),
                 sysfs_scsi=Path('/sys/class/scsi_generic'), dev_root=Path('/dev'),
                 port=None, sg=None):
        self.write = bool(write)
        self.sysfs_usb_root = Path(sysfs_usb_root)
        self.sysfs_scsi = Path(sysfs_scsi)
        self.dev_root = Path(dev_root)
        self.requested_port = port
        self.requested_sg = sg
        self.target = None
        self.fd = None
        self.devinfo = None
        self._open()

    def _open(self):
        target = find_target(self.sysfs_usb_root, self.sysfs_scsi,
                             self.dev_root, self.requested_port, self.requested_sg)
        fd = os.open(target['dev_path'], os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
        self.target, self.fd = target, fd
        self.devinfo = os.fstat(fd)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def verify(self):
        target = find_target(self.sysfs_usb_root, self.sysfs_scsi,
                             self.dev_root, self.requested_port, self.requested_sg)
        if (target['port'] != self.target['port'] or target['sg'] != self.target['sg'] or
                target['devnum'] != self.target['devnum'] or
                target['scsi_real'] != self.target['scsi_real']):
            raise TargetError('target USB/SCSI identity changed')
        stat_result = os.stat(target['dev_path'], follow_symlinks=False)
        if stat_result.st_rdev != self.devinfo.st_rdev:
            raise TargetError('SCSI generic device node was recreated')
        return target

    def execute(self, cdb, direction, size, timeout, payload):
        target = self.verify()
        header = sg_io_hdr()
        header.interface_id = SG_INTERFACE_ID_ORIG
        header.dxfer_direction = (SG_DXFER_TO_DEV if direction == 0 else
                                  SG_DXFER_FROM_DEV if direction == 1 else SG_DXFER_NONE)
        header.cmd_len = len(cdb)
        header.mx_sb_len = 128
        header.dxfer_len = size
        header.timeout = max(1000, min(int(timeout), 120000))
        command = ctypes.create_string_buffer(bytes(cdb), 16)
        sense = ctypes.create_string_buffer(128)
        data = ctypes.create_string_buffer(bytes(payload) if direction == 0 else b'',
                                           max(1, size))
        if direction == 0 and size and len(payload) != size:
            raise ValueError('payload size mismatch')
        header.cmdp = ctypes.cast(command, ctypes.c_void_p)
        header.sbp = ctypes.cast(sense, ctypes.c_void_p)
        header.dxferp = ctypes.cast(data, ctypes.c_void_p) if size else None
        fcntl.ioctl(self.fd, SG_IO, header)
        count = max(0, min(size, size - header.resid))
        error = 0 if header.host_status == 0 and header.driver_status in (0, 8) else 5
        status = header.status
        # Verified BR23 vendor quirk: status 0 with resid=len still returns data.
        if cdb[0] in (0xF5, 0xFB, 0xFC, 0xFD) and not error and not status:
            count = size
        sense_written = sense.raw[:header.sb_len_wr]
        return error, status, count, sense_written, (
            data.raw[:count] if direction == 1 else b'')

    def handle(self, raw_header, payload_reader, sender):
        try:
            token, direction, cdb_len, size, timeout, cdb = parse_request_header(raw_header)
        except ValueError as exc:
            return REPLY.pack(MAGIC, 5, 0, 0, 0), ('invalid header: %s' % exc)
        if token != self.server_token:
            return REPLY.pack(MAGIC, 13, 0, 0, 0), 'token mismatch'
        payload = payload_reader(size) if direction == 0 and size else b''
        ok, reason = allowed_request(cdb, direction, size, self.write)
        if not ok:
            return deny_reply(), 'FLASH GUARD DENIED %s dir=%d size=%d: %s' % (
                cdb.hex(), direction, size, reason)
        error, status, count, sense, data = self.execute(
            cdb, direction, size, timeout, payload)
        reply = REPLY.pack(MAGIC, error, status, count, len(sense)) + sense
        if direction == 1:
            reply += data
        return reply, 'SCSI %s dir=%d size=%d -> error=%d status=%d count=%d sense=%s' % (
            cdb.hex(), direction, size, error, status, count, sense.hex())


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        bridge = self.server.bridge
        try:
            header = _recv_exact(self.request, HEADER.size)
            if header is None:
                return
            magic, token, direction, cdb_len, size, timeout, _ = HEADER.unpack(header)
            if magic != MAGIC or token != bridge.server_token:
                self.request.sendall(deny_reply())
                return
            if not 1 <= cdb_len <= 16 or direction > 2 or size > MAX_SIZE or timeout > 120000:
                self.request.sendall(REPLY.pack(MAGIC, 5, 0, 0, 0))
                return
            header = header  # parsed again in bridge.handle with exact token check
            def read_payload(expected):
                data = _recv_exact(self.request, expected)
                if data is None:
                    raise EOFError('missing payload')
                return data
            # Keep the original request header; bridge.handle reads it again.
            reply, log = bridge.handle(header, read_payload, self.request.sendall)
            self.request.sendall(reply)
            if log:
                print(log, flush=True)
        except Exception as exc:
            print('Bridge error', type(exc).__name__, str(exc), flush=True)
            try:
                self.request.sendall(REPLY.pack(MAGIC, 5, 0, 0, 0))
            except OSError:
                pass


def _recv_exact(sock, count):
    out = b''
    while len(out) < count:
        chunk = sock.recv(count - len(out))
        if not chunk:
            return None
        out += chunk
    return out


class Server(socketserver.TCPServer):
    allow_reuse_address = True

    def __init__(self, address, handler, bridge, token):
        self.bridge = bridge
        self.bridge.server_token = token
        super().__init__(address, handler)


def start_server(*, write=False, port=37421, token=None, ready_file=None,
                 sysfs_usb_root=Path('/sys/bus/usb/devices'),
                 sysfs_scsi=Path('/sys/class/scsi_generic'), dev_root=Path('/dev'),
                 target_port=None, target_sg=None, serve_forever=True):
    token_bytes = normalize_token(token) if token is not None else DEFAULT_TOKEN
    bridge = Bridge(write=write, sysfs_usb_root=sysfs_usb_root,
                    sysfs_scsi=sysfs_scsi, dev_root=dev_root,
                    port=target_port, sg=target_sg)
    server = Server(('127.0.0.1', int(port)), Handler, bridge, token_bytes)
    actual_port = server.server_address[1]
    info = {'port': actual_port, 'token': token_bytes.hex(),
            'sg': bridge.target['sg'], 'usb_port': bridge.target['port'],
            'write': bool(write)}
    if ready_file:
        ready_path = Path(ready_file)
        temp = ready_path.with_name(ready_path.name + '.part')
        temp.write_text(json.dumps(info), encoding='utf-8')
        try:
            temp.chmod(0o600)
        except OSError:
            pass
        temp.replace(ready_path)
    print(json.dumps({'ready': info}), flush=True)
    if not serve_forever:
        return server
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        bridge.close()
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true',
                        help='allow bounded vendor flash CDBs (official updater mode)')
    parser.add_argument('--port', type=int, default=int(os.environ.get('VADER5_BRIDGE_PORT', '37421')))
    parser.add_argument('--token', default=os.environ.get('VADER5_BRIDGE_TOKEN'))
    parser.add_argument('--ready-file')
    parser.add_argument('--usb-port')
    parser.add_argument('--sg')
    parser.add_argument('--sysfs-usb', default='/sys/bus/usb/devices')
    parser.add_argument('--sysfs-scsi', default='/sys/class/scsi_generic')
    parser.add_argument('--dev-root', default='/dev')
    args = parser.parse_args(argv)
    try:
        start_server(write=args.write, port=args.port, token=args.token,
                     ready_file=args.ready_file, sysfs_usb_root=args.sysfs_usb,
                     sysfs_scsi=args.sysfs_scsi, dev_root=args.dev_root,
                     target_port=args.usb_port, target_sg=args.sg)
    except Exception as exc:
        print('Bridge start error:', exc, file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
