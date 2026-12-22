"""Explicit, bounded GPA6 button-event recording (no configuration writes).

The reconstructed 7.2.2.8 firmware emits unsequenced KEY_DOWN/KEY_UP notices
(0x21), with an eight-entry queue that can silently drop events. Timing is
estimated from host arrival, not a device clock. A balanced result is checked
but does not prove that no complete press/release pair was lost. LT/RT notices
are threshold events; they record full-scale trigger actions, not analog
travel. No PC keyboard hook is installed and no macro is saved or applied.
"""
import math
import time

from . import compat, input_service, gpa6_vibration

protocol = compat.protocol
CMD_EVENTS = 0x20
CMD_NOTICE = 0x21
ENABLE = b'ENABLE_KEY_EVENT'
DISABLE = b'DISABLE_KEY_EVENT'
MAX_STEPS = 32
MAX_DURATION = 30.0
POLL = 0.05
ACK_TIMEOUT = 1.0

# XMUL gamepad output codes are not the physical button bit positions.
_BUTTONS = (
    'GP_A', 'GP_B', 'GP_X', 'GP_Y', 'GP_LB', 'GP_RB', 'GP_SELECT',
    'GP_START', 'GP_THL', 'GP_THR', 'GP_DPAD_UP', 'GP_DPAD_DOWN',
    'GP_DPAD_LEFT', 'GP_DPAD_RIGHT',
)
_ACTIONS = {name: (0, code) for code, name in enumerate(_BUTTONS)}
_ACTIONS.update({'GP_LT': (44, 255), 'GP_RT': (45, 255)})
# Physical source IDs from mapping/pad_keys.h and protocol/key_events.c.
_SOURCES = {name: index for index, name in enumerate((*_BUTTONS, 'GP_C', 'GP_Z',
            'GP_M1', 'GP_M2', 'GP_M3', 'GP_M4', 'GP_M5', 'GP_M6', 'GP_LT', 'GP_RT'))}


def _error(detail):
    # A dedicated key preserves this diagnostic in the existing UI error
    # presenter, which otherwise intentionally hides generic DeviceError detail.
    return protocol.DeviceError('macro_recording', detail)


def _event_body(report):
    """Accept only the exact padded GPA6 replies used by the event command."""
    if not isinstance(report, (bytes, bytearray)):
        raise _error('Invalid recording report')
    data = bytes(report)
    if len(data) >= 4 and data[1:3] == b'\x5a\xa5' and data[3] in (CMD_EVENTS, CMD_NOTICE):
        if data[0] != 0:
            raise _error('Invalid recording report ID')
        data = data[1:]
    # Ignore other input reports, including unsolicited other vendor commands.
    if len(data) < 3 or data[:2] != b'\x5a\xa5' or data[2] not in (CMD_EVENTS, CMD_NOTICE):
        return None
    if len(data) != 32 or (sum(data[2:31]) & 255) != data[31]:
        raise _error('Corrupt recording response (length/checksum)')
    return data


def _notice(body, accepted=_ACTIONS):
    if body[3:5] != b'\x01\x00':
        raise _error('Invalid key-event notice status')
    text = body[5:31].rstrip(b'\0')
    if not text or any(not 32 <= value <= 126 for value in text):
        raise _error('Invalid key-event notice text/padding')
    if not text.startswith((b'KEY_DOWN', b'KEY_UP')):
        return None                    # a non-key diagnostic notice
    parts = text.decode('ascii').split(' ')
    if len(parts) != 2 or parts[0] not in ('KEY_DOWN', 'KEY_UP'):
        raise _error('Invalid key-event notice')
    event, name = (0 if parts[0] == 'KEY_DOWN' else 1), parts[1]
    if name not in accepted:
        raise _error('Unsupported key-event button: ' + name)
    return event, name


class _Timeline:
    def __init__(self):
        self.steps = []
        self.held = set()
        self.start = None

    def add(self, body, now):
        result = _notice(body)
        if result is None:
            return
        event, name = result
        if (event == 0) == (name in self.held):
            raise _error('Unbalanced/duplicate key event; release all buttons and record again')
        if len(self.steps) == MAX_STEPS:
            raise _error('Recording exceeds 32 steps')
        if self.start is None:
            self.start = now
        elapsed = max(0, round((now - self.start) * 1000))
        if self.steps:
            elapsed = max(elapsed, self.steps[-1]['time'])
        if elapsed > 65535:
            raise _error('Recording time out of range')
        kind, code = _ACTIONS[name]
        self.steps.append({'event': event, 'time': elapsed,
                           'action': {'type': kind, 'code': code, 'value': 0, 'extra': 0}})
        if event == 0:
            self.held.add(name)
        else:
            self.held.remove(name)

    def finish(self):
        if self.held:
            raise _error('Recording ended with held buttons; no partial macro returned')
        return tuple(self.steps)


def _read(receiver, deadline, monotonic, sleep):
    chunk = receiver._read_chunk(deadline)
    if not chunk:
        # Some transports return empty before their timeout (e.g. EOF or a
        # fake transport). Avoid an unbounded CPU spin while waiting.
        delay = min(0.005, max(0, deadline - monotonic()))
        if delay:
            sleep(delay)
        return None
    return chunk


def _ack(receiver, deadline, monotonic, sleep, timeline=None, *, capture_until=None, cancel=None):
    """Wait for 0x20 acknowledgement, retaining early notices on enable."""
    while monotonic() < deadline:
        report = _read(receiver, min(deadline, monotonic() + POLL), monotonic, sleep)
        if report is None:
            continue
        if timeline is None:
            # During stop, a bad notice must not prevent consuming the ACK.
            # Ignore all reports other than 0x20; they cannot validate a stop.
            raw = bytes(report)
            if raw[:3] == b'\x00\x5a\xa5':
                raw = raw[1:]
            if raw[:3] != bytes((0x5a, 0xa5, CMD_EVENTS)):
                continue
        body = _event_body(report)
        if body is None:
            continue
        if body[2] == CMD_EVENTS:
            if body[3:5] != b'\x01\x00' or any(body[5:31]):
                raise _error('Recording command rejected or malformed acknowledgement')
            return
        now = monotonic()
        if (timeline is not None and (capture_until is None or now < capture_until)
                and not (cancel is not None and cancel.is_set())
                and len(timeline.steps) < MAX_STEPS):
            timeline.add(body, now)
    raise _error('Timeout waiting for recording command acknowledgement')


def _command(receiver, text, monotonic, sleep, timeline=None, *, capture_until=None, cancel=None):
    receiver.send_gpa6(CMD_EVENTS, text)
    _ack(receiver, monotonic() + ACK_TIMEOUT, monotonic, sleep, timeline,
         capture_until=capture_until, cancel=cancel)


def _drain(receiver, monotonic, sleep):
    """Discard old reports only while disabled; require a quiet interval."""
    deadline = monotonic() + 0.25
    quiet = monotonic() + 0.03
    while monotonic() < deadline:
        report = _read(receiver, min(deadline, quiet), monotonic, sleep)
        if report is None:
            if monotonic() >= quiet:
                return
        else:
            # Unrelated report streams need not become silent. Only stale
            # 0x20/0x21 frames can collide with this recording.
            body = _event_body(report)
            if body is not None:
                quiet = monotonic() + 0.03
            elif monotonic() >= quiet:
                return
    raise _error('Event stream did not become quiet before recording')


def _scope(receiver, snapshot):
    gpa6_vibration._scope(receiver, snapshot, require_access=False)
    if receiver.access_status().owner:
        raise protocol.DeviceError('device_owned')
    probe = snapshot.probes[5]
    if receiver.gpa6_ram_info(5) != (probe.slot, probe.total, probe.crc):
        raise protocol.DeviceError('rgb_stale')
    if receiver.gpa6_state() != snapshot.state_token:
        raise protocol.DeviceError('rgb_stale')


def record(snapshot, cancel=None, duration=20.0, receiver_factory=None,
           monotonic=time.monotonic, sleep=time.sleep):
    """Record a balanced draft, using one exclusive vendor HID session.

    Call from a worker, not GUI thread. Set cancel.is_set() to stop; a clean
    stop or elapsed duration returns the complete (possibly empty) timeline,
    never partial unbalanced steps. Max duration is 30s; ACK and scope checks
    add bounded overhead. Any malformed event, unbalanced end, transport
    failure or failed stop raises; no draft should be applied on failure.
    The controller must be exclusive to this application during recording.
    """
    if (type(duration) not in (float, int) or not math.isfinite(duration) or
            not 0 < duration <= MAX_DURATION):
        raise ValueError('Recording duration must be in (0, 30] seconds')
    if not input_service.gpa6_input_available(snapshot):
        raise protocol.DeviceError('input_format')
    if cancel is not None and cancel.is_set():
        return ()
    factory = receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        _scope(receiver, snapshot)
        # Clear an abandoned event stream from an earlier app session, then
        # drain its queued notices before enabling recording.
        _command(receiver, DISABLE, monotonic, sleep)
        _drain(receiver, monotonic, sleep)
        if cancel is not None and cancel.is_set():
            return ()
        timeline = _Timeline()
        enabled_ack = False
        try:
            deadline = monotonic() + duration
            _command(receiver, ENABLE, monotonic, sleep, timeline,
                     capture_until=deadline, cancel=cancel)
            enabled_ack = True
            while (monotonic() < deadline and len(timeline.steps) < MAX_STEPS and
                   not (cancel is not None and cancel.is_set())):
                report = _read(receiver, min(deadline, monotonic() + POLL), monotonic, sleep)
                if monotonic() >= deadline or (cancel is not None and cancel.is_set()):
                    break
                if report is None:
                    continue
                body = _event_body(report)
                if body is None:
                    continue
                if body[2] == CMD_EVENTS:
                    raise _error('Unexpected recording acknowledgement')
                timeline.add(body, monotonic())
        finally:
            # An enable request may have succeeded even if its ACK was lost.
            # A different read-only request is a barrier for a delayed ACK;
            # still attempt disable if the barrier itself fails.
            if not enabled_ack:
                try:
                    receiver.gpa6_state()
                except Exception:
                    pass
            try:
                _command(receiver, DISABLE, monotonic, sleep)
            except Exception as error:
                raise _error('Could not confirm recording disabled; reconnect the controller before retrying') from error
        _scope(receiver, snapshot)
        return timeline.finish()


class _SourceSelection:
    def __init__(self):
        self.steps = []  # _ack() accepts this same bounded capture interface

    def add(self, body, now):
        if self.steps:
            return
        result = _notice(body, _SOURCES)
        if result is None:
            return
        event, name = result
        # A release alone may be the enabled stream's initial held baseline.
        # Never choose it; wait for an explicit new press.
        if event == 0:
            self.steps.append(_SOURCES[name])


def listen(snapshot, cancel=None, duration=10.0, receiver_factory=None,
           monotonic=time.monotonic, sleep=time.sleep):
    """Return one new physical source ID 0..23 or None. No mapping is edited.

    This is the same exclusive, bounded CMD20/21 channel as macro recording;
    C/Z/M1..M6 are valid sources even though they are not digital outputs.
    Initial held releases never choose a target, cancellation/timeouts return
    None, malformed notices/stale slot/failed DISABLE refuse the selection.
    """
    if (type(duration) not in (float,int) or not math.isfinite(duration)
            or not 0 < duration <= 10.0):
        raise ValueError('Listen duration must be in (0, 10] seconds')
    if not input_service.gpa6_input_available(snapshot):
        raise protocol.DeviceError('input_format')
    if cancel is not None and cancel.is_set():
        return None
    factory=receiver_factory or compat.lighting.Receiver
    with factory(snapshot.config.device) as receiver:
        _scope(receiver,snapshot)
        _command(receiver,DISABLE,monotonic,sleep)
        _drain(receiver,monotonic,sleep)
        if cancel is not None and cancel.is_set():
            return None
        selection=_SourceSelection(); enabled_ack=False
        try:
            deadline=monotonic()+duration
            _command(receiver,ENABLE,monotonic,sleep,selection,capture_until=deadline,cancel=cancel)
            enabled_ack=True
            while monotonic()<deadline and not selection.steps and not (cancel is not None and cancel.is_set()):
                report=_read(receiver,min(deadline,monotonic()+POLL),monotonic,sleep)
                if monotonic()>=deadline or (cancel is not None and cancel.is_set()):
                    break
                if report is None:continue
                body=_event_body(report)
                if body is None:continue
                if body[2]==CMD_EVENTS:raise _error('Unexpected listen acknowledgement')
                selection.add(body,monotonic())
        finally:
            if not enabled_ack:
                try:receiver.gpa6_state()
                except Exception:pass
            try:_command(receiver,DISABLE,monotonic,sleep)
            except Exception as error:
                raise _error('Could not confirm listen disabled; reconnect the controller before retrying') from error
        _scope(receiver,snapshot)
        return selection.steps[0] if selection.steps and not (cancel is not None and cancel.is_set()) else None
