"""Scoped XMUL v10 host mapper. No write without explicit unpatched opt-in.

The installed custom 7.2.2.8 firmware has an A4 active-slot race: the host
cannot make the last check and commit atomic. Do not promise otherwise.
"""
from dataclasses import dataclass,replace
from pathlib import Path
import struct
import time
import zlib
from . import compat, input_service, model, service
from . import gpa6_mapping as codec
from .gpa6_vibration import _scope, _verified_backup, editable

protocol = compat.protocol


def mapping_available(snapshot):
    return input_service.gpa6_input_available(snapshot)


def mapping_writable(snapshot):
    access = snapshot.info.get('access') if snapshot else None
    return bool(editable(snapshot) and access and access.enabled and not access.owner)


def _read(receiver,snapshot,*,write=False):
    if not mapping_available(snapshot):
        raise protocol.DeviceError('input_format')
    _scope(receiver,snapshot,require_access=write)
    slot=snapshot.config.profile
    probe=snapshot.probes[5]
    got,fingerprint,raw=receiver.read_ram_gpa6(5,expected_slot=slot)
    if (got!=slot or fingerprint!=(probe.slot,probe.total,probe.crc)
            or len(raw)<4 or snapshot.state_token[1+slot]!=struct.unpack_from('<H',raw,2)[0]):
        raise protocol.DeviceError('rgb_stale')
    result=codec.parse_xmul(raw)
    _scope(receiver,snapshot,require_access=write)
    if receiver.gpa6_ram_info(5)!=fingerprint or receiver.gpa6_state()!=snapshot.state_token:
        raise protocol.DeviceError('rgb_stale')
    return result,fingerprint


def read_mapping(snapshot,receiver_factory=None):
    if not mapping_available(snapshot):
        raise protocol.DeviceError('input_format')
    factory=receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        return _read(receiver,snapshot)[0]


@dataclass(frozen=True)
class AppliedMapping:
    snapshot: model.DeviceSnapshot
    document: codec.MappingDocument
    backup: Path
    persistence_verified: bool = False
    save_requested: bool = True


def _check_only_mapping_edits(before,after):
    if not isinstance(before,codec.MappingDocument) or not isinstance(after,codec.MappingDocument):
        raise codec.MappingError('Mapping source and draft required')
    if after._origin != before.raw:
        raise codec.MappingError('Draft is not based on this exact mapping record')
    old,new=codec.parse_xmul(before.raw),codec.parse_xmul(after.raw)
    if old.raw==new.raw:
        raise codec.MappingError('No mapping changes')
    # Non-mapping header fields and all opaque curve/other TLVs stay identical.
    a,b=bytearray(old._header),bytearray(new._header)
    for h in (a,b):
        h[14:16]=bytes(2)  # double press time
        h[24]=0            # layer count
    if a!=b:
        raise codec.MappingError('Non-mapping header bytes changed')
    if tuple(x for x in old._tail if x[0] not in (32,33,34,35)) != tuple(
            x for x in new._tail if x[0] not in (32,33,34,35)):
        raise codec.MappingError('Opaque or non-mapping TLV changed')
    old_view,new_view=old.view(),new.view()
    if tuple(x for x in old._tail if x[0]==32)!=tuple(x for x in new._tail if x[0]==32):
        if not (old_view['metadataEditable'] and new_view['metadataEditable']):
            raise codec.MappingError('Unsupported metadata changed')
    if not old_view['metadataEditable']:
        def identities(view):
            return [(layer['id'],tuple(sorted(m['id'] for m in layer['macros'])))
                    for layer in view['layers']]
        if identities(old_view)!=identities(new_view):
            raise codec.MappingError('Identity changes require recognized metadata')
    return old,new


def apply_mapping(snapshot,before,after,backup_dir=None,receiver_factory=None, *,
                  allow_unpatched=False,sleep=time.sleep):
    """Backup, guarded A4, exact full RAM readback, A7 and repeat readback.

    Only custom extension-capable clean LSTA and active free third-party
    permission qualify. A7 asks firmware to flush pending settings including
    unrelated ones; it does not report proven durable flash persistence.
    Any ambiguity is surfaced to caller; never automatically retry.
    """
    if allow_unpatched is not True:
        raise protocol.DeviceError('rgb_unsupported','Explicit acknowledgement of the A4 slot race is required')
    if not mapping_writable(snapshot):
        raise protocol.DeviceError('rgb_unsupported','Mapping write requires qualified custom firmware, clean LSTA and free access')
    old,new=_check_only_mapping_edits(before,after)
    factory=receiver_factory or compat.lighting.Receiver
    slot=snapshot.config.profile
    with factory(snapshot.config.device) as receiver:
        current,fingerprint=_read(receiver,snapshot,write=True)
        if current.raw!=old.raw:
            raise protocol.DeviceError('rgb_stale')
        backup=_verified_backup(snapshot,current,backup_dir,'bindings')
        # Host guard immediately before A4 stage; firmware remains unpatched.
        _scope(receiver,snapshot,require_access=True)
        if receiver.gpa6_ram_info(5)!=fingerprint:
            raise protocol.DeviceError('rgb_stale')

        def before_commit():
            _scope(receiver,snapshot,require_access=True)
            if receiver.gpa6_ram_info(5)!=fingerprint or receiver.gpa6_state()!=snapshot.state_token:
                raise protocol.DeviceError('rgb_stale')

        receiver.write_ram_gpa6(5,new.raw,slot,expected_before=fingerprint,before_commit=before_commit)
        expected_state=list(snapshot.state_token)
        expected_state[1+slot]=struct.unpack_from('<H',new.raw,2)[0]
        expected_fingerprint=(slot,len(new.raw),zlib.crc32(new.raw)&0xffffffff)
        probes=dict(snapshot.probes)
        probes[5]=model.DigestProbe(5,status=0,slot=slot,total=expected_fingerprint[1],crc=expected_fingerprint[2])
        expected=replace(snapshot,state_token=tuple(expected_state),probes=probes)

        def verify():
            result,digest=_read(receiver,expected,write=True)
            if result.raw!=new.raw or digest!=expected_fingerprint:
                raise protocol.DeviceError('rgb_verify','Full XMUL readback mismatch')

        verify()
        # A stale slot after commit is reported and no A7 is sent.
        receiver.save_slot_gpa6(slot)
        sleep(.15)
        verify()
        fresh=service.collect_snapshot(receiver,probe_custom=True)
        if (model.snapshot_key(fresh)!=model.snapshot_key(expected)
                or fresh.state_token!=expected.state_token or fresh.probes.get(5)!=probes[5]
                or not mapping_writable(fresh)):
            raise protocol.DeviceError('rgb_verify','Final mapping snapshot mismatch')
        return AppliedMapping(fresh,new,backup)
