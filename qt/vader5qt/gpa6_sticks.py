"""One explicit page Apply; separate scoped axis/DBCF/RBCF transactions.

No firmware atomic commit spans XMUL and two global records. Preflight all
requested changes; execute only requested steps with verified fresh scope
between them, stop on the first failure and never replay a write.
"""
from dataclasses import dataclass
import time
from . import compat, model, service, gpa6_vibration, gpa6_debounce, gpa6_rebound
from .gpa6_input import MappingCurves, edit_axes

protocol = compat.protocol


@dataclass(frozen=True)
class StickApply:
    snapshot: object | None
    mapping: MappingCurves | None
    completed: tuple
    failed: str = ''
    remaining: tuple = ()
    error: str = ''


def _same_records(a, b):
    return (model.snapshot_key(a) == model.snapshot_key(b)
            and a.state_token == b.state_token and a.probes == b.probes
            and a.config == b.config and a.lsta == b.lsta and a.capabilities == b.capabilities
            and a.global_raw == b.global_raw and a.dbcf == b.dbcf and a.rbcf == b.rbcf
            and a.stock_stick_options == b.stock_stick_options)


def _same_after_axes(a, b):
    return (model.snapshot_key(a) == model.snapshot_key(b)
            and a.config == b.config and a.lsta == b.lsta and a.capabilities == b.capabilities
            and a.global_raw == b.global_raw and a.dbcf == b.dbcf and a.rbcf == b.rbcf
            and a.stock_stick_options == b.stock_stick_options
            and {k:v for k,v in a.probes.items() if k != 5} == {k:v for k,v in b.probes.items() if k != 5}
            and a.state_token[0] == b.state_token[0]
            and all(x == y for i,(x,y) in enumerate(zip(a.state_token,b.state_token))
                    if i != 1+a.config.profile))


def apply(snapshot, mapping, changes, jitter, rebound, backup_dir=None, receiver_factory=None, *, sleep=time.sleep):
    """Return exact verified steps and whether the remaining drafts can stay live."""
    steps = []
    if changes:
        if (not gpa6_vibration.editable(snapshot) or not isinstance(mapping, MappingCurves)
                or set(changes) - {1,2} or edit_axes(mapping, changes).raw == mapping.raw):
            raise protocol.DeviceError('input_format')
        steps.append('axes')
    for key, value, before, cls in (
        ('jitter', jitter, snapshot.dbcf, gpa6_debounce.DebounceConfig),
        ('rebound', rebound, snapshot.rbcf, gpa6_rebound.ReboundConfig)):
        if value is not None:
            if type(value) is not bool or not isinstance(before, cls) or before.status == 1 or before.enabled == value:
                raise protocol.DeviceError('input_format')
            steps.append(key)
    if not steps:
        raise protocol.DeviceError('input_format', 'no stick changes')
    factory = receiver_factory or compat.lighting.Receiver
    current = snapshot
    completed = []
    axis_mapping = mapping
    failed = 'preflight'
    remaining = tuple(steps)

    def fresh_read():
        with factory(snapshot.config.device) as receiver:
            receiver.gpa6_identity()
            return service.collect_snapshot(receiver, probe_custom=True)

    try:
        # Validate all sources and access before any backup/write is attempted.
        with factory(snapshot.config.device) as receiver:
            gpa6_vibration._scope(receiver, snapshot, require_access=True)
            actual = service.collect_snapshot(receiver, probe_custom=True)
            if not _same_records(snapshot, actual):
                raise protocol.DeviceError('rgb_stale')
            if changes and gpa6_vibration._read_mapping(receiver, actual, require_access=True)[0] != mapping:
                raise protocol.DeviceError('rgb_stale')
            if jitter is not None and gpa6_debounce.read(receiver, actual, require_access=True) != snapshot.dbcf:
                raise protocol.DeviceError('rgb_stale')
            if rebound is not None and gpa6_rebound.read(receiver, actual, require_access=True) != snapshot.rbcf:
                raise protocol.DeviceError('rgb_stale')
        current = actual

        for index, step in enumerate(steps):
            failed = step
            remaining = tuple(steps[index + 1:])
            if step == 'axes':
                written = gpa6_vibration.apply_axes(current, mapping, changes, backup_dir, factory, sleep=sleep)
                completed.append(step)
                axis_mapping = written.result
                fresh = written.snapshot
                if not _same_after_axes(current, fresh):
                    # Axis readback is verified, but a neighboring record
                    # changed. Do not feed this unexpected snapshot into A4.
                    failed = 'scope'
                    raise protocol.DeviceError('rgb_stale')
                current = fresh
            elif step == 'jitter':
                current = gpa6_debounce.apply(current, jitter, backup_dir, factory, sleep=sleep)
                completed.append(step)
            else:
                current = gpa6_rebound.apply(current, rebound, backup_dir, factory, sleep=sleep)
                completed.append(step)
        return StickApply(current, axis_mapping, tuple(completed))
    except Exception as error:
        # One read-only reconciliation can preserve unattempted/failed drafts
        # only if all records exactly match the last verified snapshot. If
        # the failed write may have mutated anything, invalidate instead.
        try:
            actual = fresh_read()
            recovered = actual if failed != 'scope' and _same_records(current, actual) else None
        except Exception:
            recovered = None
        return StickApply(recovered, axis_mapping, tuple(completed), failed,
                          remaining, model.describe_error(error))
