"""Lossless XMUL v10 mapping editor; firmware layout defined by mapping/format.h.

The public view never exposes editable opaque state. Operations rebuild a single
document in memory, then parse and validate the resulting full envelope. Existing
reserved bytes, inactive stick slots and unedited TLVs round-trip exactly.
"""
from dataclasses import dataclass, replace
import binascii
import copy
import struct

SOURCES = ('A','B','X','Y','LB','RB','Select','Start','LS','RS','Up','Down','Left','Right',
           'C','Z','M1','M2','M3','M4','M5','M6','LT','RT')
EVENTS = ('Hold','Tap','Long press','Double press','Press','Release','Toggle')
ACTION_TYPES = (0,1,2,3,10,20,21,30,40,41,42,43,44,45,46)
MACRO_MODES = ('Once','Repeat','Finish repeat','Hold')
MAX_SIZE = 4096


class MappingError(ValueError):
    """Rejected document or edit; the previous immutable document is unchanged."""


def require(condition, detail):
    if not condition:
        raise MappingError(detail)


def integer(value, low=0, high=255):
    require(type(value) is int and low <= value <= high, f'Expected integer {low}..{high}')
    return value


def boolean(value):
    require(type(value) is bool, 'Expected boolean')
    return value


def number(value):
    return integer(value, 0, 65535)


def take_index(rows, index):
    return rows[integer(index, 0, len(rows)-1)]


def fields(obj, *names):
    require(isinstance(obj, dict) and all(name in obj for name in names), 'Incomplete mapping fields')
    return [obj[name] for name in names]


def byte_fields(obj, *names):
    return bytes(integer(v) for v in fields(obj, *names))


def curve_valid(curve):
    require(len(curve) == 9, 'Invalid motion curve size')
    x0, _, x1, _, count = curve[:5]
    require(x0 < x1 and count <= 2, 'Invalid motion curve endpoints/count')
    xs = [x0] + [curve[5+2*i] for i in range(count)] + [x1]
    require(xs == sorted(xs), 'Invalid motion curve point order')


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, n):
        require(n >= 0 and self.pos+n <= len(self.data), 'Truncated XMUL record')
        out = self.data[self.pos:self.pos+n]
        self.pos += n
        return out

    def byte(self):
        return self.take(1)[0]


def read_action(reader):
    return dict(zip(('type','code','value','extra'), reader.take(4)))


def action_bytes(action, layer_count, used, *, macro=False, zone=False):
    data = byte_fields(action, 'type','code','value','extra')
    t, c, v, e = data
    require(t in ACTION_TYPES, f'Unknown action type {t}')
    require(not macro or t not in (10,20,21,30), 'Macro step cannot invoke Turbo, layer or macro')
    require(not zone or t not in (20,21), 'Zone cannot change layers')
    if t == 0:
        require(c < 14, 'Gamepad output must be 0..13')
    elif t == 1:
        require(c != 255 or v, 'Keyboard action requires a key or modifier')
    elif t == 2:
        require(c < 8, 'Mouse action must be 0..7')
    elif t == 10:
        require(c < 14 and 1 <= (v | e << 8) <= 6553, 'Invalid turbo target/interval (10 ms units)')
    elif t in (20,21):
        # Firmware validates zero but does not switch to base on this event.
        require(c < layer_count, 'Layer target does not exist')
    elif t == 30:
        used.add(c)
    return data


def read_binding(r):
    return {'when':r.byte(), 'action':read_action(r)}


def read_step(r):
    event = r.byte()
    action = read_action(r)
    return {'event':event, 'action':action, 'time':struct.unpack('<H',r.take(2))[0]}


def read_zone(r, stick=False):
    low, high = r.take(2)
    result = {'low':low, 'high':high}
    if stick:
        result['sector'] = r.byte()
    result['action'] = read_action(r)
    return result


def read_section(r, stick=False):
    enabled = r.byte()
    require(enabled in (0,1), 'Invalid zone enable flag')
    result = {'enabled':bool(enabled), 'zones':[]}
    if stick:
        result.update(mode=0, _unused=b'')
    if enabled:
        if stick:
            result['mode'] = r.byte()
        count = r.byte()
        require(1 <= count <= (8 if stick else 4), 'Invalid zone count')
        result['zones'] = [read_zone(r,stick) for _ in range(count)]
        if stick:
            result['_unused'] = r.take(7 * (8-count))
    return result


def read_layer(r):
    id_, mode, count, macro_count, reserved = struct.unpack('<BBHH2s', r.take(8))
    require(count <= 32 and macro_count <= 16, 'Layer capacity exceeded')
    layer = {'id':id_,'mode':mode,'_reserved':reserved,'activators':[],'macros':[]}
    for _ in range(count):
        source, n, opaque = struct.unpack('<BB2s',r.take(4))
        require(1 <= n <= 5, 'Invalid activator binding count')
        layer['activators'].append({'source':source,'_reserved':opaque,
                                    'bindings':[read_binding(r) for _ in range(n)]})
    for _ in range(macro_count):
        id_, mode, interval, n, flags = struct.unpack('<BBHBB',r.take(6))
        require(n <= 32, 'Too many macro steps')
        layer['macros'].append({'id':id_,'mode':mode,'interval':interval,'flags':flags,
                                'steps':[read_step(r) for _ in range(n)]})
    layer['triggers'] = [read_section(r) for _ in range(2)]
    layer['sticks'] = [read_section(r, True) for _ in range(2)]
    return layer


def zone_bytes(section, nlayer, used, stick=False):
    enabled, zones = fields(section,'enabled','zones')
    boolean(enabled)
    require(isinstance(zones,list), 'Zones must be a list')
    if not enabled:
        require(not zones, 'Disabled zone section must be empty')
        return b'\0'
    require(1 <= len(zones) <= (8 if stick else 4), 'Invalid zone count')
    result = bytearray([1])
    if stick:
        result.append(integer(section['mode'],0,2))
    result.append(len(zones))
    for zone in zones:
        low, high = byte_fields(zone,'low','high')
        require(low < high, 'Zone lower limit must be below upper limit')
        result.extend((low,high))
        if stick:
            result.append(integer(zone['sector'],0,7))
        result.extend(action_bytes(zone['action'], nlayer, used, zone=True))
    if stick:
        # Preserve physical unused slots, including arbitrary unknown bytes.
        unused = section.get('_unused', b'')
        require(isinstance(unused,bytes) and len(unused)%7 == 0, 'Invalid opaque stick slots')
        size = 7*(8-len(zones))
        result.extend(unused[:size].ljust(size,b'\0'))
    return result


def layer_bytes(layer,index,nlayer):
    activators, macros, trigs, sticks = fields(layer,'activators','macros','triggers','sticks')
    require(all(isinstance(x,list) for x in (activators,macros,trigs,sticks)), 'Invalid layer lists')
    require(len(activators)<=32 and len(macros)<=16 and len(trigs)==len(sticks)==2,'Layer capacity exceeded')
    require(layer['id']==index, 'Layers must have sequential IDs')
    reserved = layer.get('_reserved',b'\0\0')
    require(isinstance(reserved,bytes) and len(reserved)==2,'Invalid opaque layer bytes')
    result = bytearray(struct.pack('<BBHH2s',index,integer(layer['mode']),len(activators),len(macros),reserved))
    used, defined = set(),set()
    for activator in activators:
        source, bindings = fields(activator,'source','bindings')
        require(isinstance(bindings,list) and 1<=len(bindings)<=5,'Invalid activator binding count')
        reserved = activator.get('_reserved',b'\0\0')
        require(isinstance(reserved,bytes) and len(reserved)==2,'Invalid opaque activator bytes')
        result.extend(struct.pack('<BB2s',integer(source,0,23),len(bindings),reserved))
        for binding in bindings:
            result.append(integer(binding['when'],0,6))
            result.extend(action_bytes(binding['action'],nlayer,used))
    for macro in macros:
        id_,mode,interval,flags,steps = fields(macro,'id','mode','interval','flags','steps')
        integer(id_)
        require(id_ not in defined,'Duplicate macro ID in layer')
        defined.add(id_)
        require(isinstance(steps,list) and len(steps)<=32,'Too many macro steps')
        result.extend(struct.pack('<BBHBB',id_,integer(mode,0,3),number(interval),len(steps),integer(flags)))
        previous=0
        for step in steps:
            time=number(step['time'])
            require(time>=previous,'Macro steps must be nondecreasing in time')
            previous=time
            result.append(integer(step['event'],0,1))
            result.extend(action_bytes(step['action'],nlayer,used,macro=True))
            result.extend(struct.pack('<H',time))
    for section in trigs:
        result.extend(zone_bytes(section,nlayer,used))
    for section in sticks:
        result.extend(zone_bytes(section,nlayer,used,True))
    require(used <= defined, 'Macro reference must exist in the same layer')
    return result


def tail_view(tail,nlayers):
    mouse=tilt=None
    masks=[]
    for tag,data in tail:
        if tag==33:
            require(tilt is None and len(data)==18,'Duplicate/invalid tilt mapping')
            ax,ay,stick,invert=data[:4]
            require(ax<=2 and ay<=2 and stick<=1 and invert<=3,'Invalid tilt axes')
            curve_valid(data[4:13])
            count=data[13]
            require(count==255 or count<=2,'Invalid tilt gate count')
            gates=None if count==255 else []
            if gates is not None:
                for i in range(count):
                    mode,key=data[14+2*i:16+2*i]
                    require(mode<=1 and key<24,'Invalid tilt gate')
                    gates.append({'mode':mode,'key':key})
            tilt={'axisX':ax,'axisY':ay,'stick':stick,'invert':invert,
                  'curve':list(data[4:13]),'gates':gates}
        elif tag==34:
            require(mouse is None and len(data)==11,'Duplicate/invalid stick-to-mouse mapping')
            stick,exclusive=data[:2]
            require(stick<=1 and exclusive<=1,'Invalid mouse mapping')
            curve_valid(data[2:])
            mouse={'stick':stick,'exclusive':bool(exclusive),'curve':list(data[2:])}
        elif tag==35:
            require(len(data)==3,'Invalid layer mask')
            layer,known,suppressed=data
            require(layer<nlayers and known<=15 and not suppressed & ~known and
                    all(mask['layer']!=layer for mask in masks),'Invalid/duplicate layer mask')
            masks.append({'layer':layer,'known':known,'suppressed':suppressed})
        # Other TLVs are intentionally opaque. Firmware's curve loader may
        # skip bad known lengths or fall back on invalid curves; no rewriting.
    return {'mouse':mouse,'tilt':tilt,'layerMasks':masks,'tailTags':[tag for tag,_ in tail]}


def _metadata(tail, layers):
    """Recognize only the official v1.9/v1.10 TLV 32 name structure.

    The current firmware ignores it. Unsupported/malformed/ambiguous metadata
    remains opaque and read-only; orphan references cannot be reassigned.
    """
    matches = [data for tag,data in tail if tag==32]
    if not matches:
        return True,b'',[]
    if len(matches)!=1:
        return False,None,[]
    try:
        r=Reader(matches[0])
        name=r.take(r.byte());name.decode('utf-8',errors='strict')
        count=r.byte()
        entries=[];seen=set()
        existing={(layer['id'],m['id']) for layer in layers for m in layer['macros']}
        for _ in range(count):
            layer,macro,length=r.take(3)
            value=r.take(length);value.decode('utf-8',errors='strict')
            key=(layer,macro)
            require(key in existing and key not in seen,'Orphan/duplicate metadata name')
            seen.add(key);entries.append((layer,macro,value))
        require(r.pos==len(r.data),'Unexpected metadata suffix')
        return True,name,entries
    except (MappingError,UnicodeDecodeError):
        return False,None,[]


def _name_bytes(value):
    require(type(value) is str,'Name must be text')
    try:
        raw=value.encode('utf-8',errors='strict')
    except UnicodeEncodeError as error:
        raise MappingError('Invalid UTF-8 name') from error
    require(len(raw)<=255,'Name exceeds 255 UTF-8 bytes')
    return raw


def _metadata_bytes(name,entries):
    value=bytearray([len(name)]);value.extend(name);value.append(len(entries))
    for layer,macro,text in entries:
        value.extend((layer,macro,len(text)));value.extend(text)
    require(len(value)<=255,'Profile and macro names exceed 255-byte metadata limit')
    return bytes(value)


def _edit_metadata(op, old_layers, tail):
    """Change only the relevant name entries, retaining name order and raw bytes."""
    kind=op['op']
    identity_change=kind in ('add_layer','remove_layer','add_macro','remove_macro')
    identity_change = identity_change or (kind=='set_macro' and 'id' in op and
        op['id']!=old_layers[op['layer']]['macros'][op['macro']]['id'])
    requested_name=kind=='set_profile_name' or (kind in ('add_macro','set_macro') and 'name' in op)
    if not identity_change and not requested_name:
        return
    editable,name,entries=_metadata(tail,old_layers)
    require(editable,'Metadata is unknown, malformed or orphaned; identity/name edits refused')
    original=(name,list(entries))
    if kind=='set_profile_name':
        name=_name_bytes(op['name'])
    elif kind=='remove_layer':
        entries=[entry for entry in entries if entry[0]!=op['layer']]
    elif kind in ('add_macro','remove_macro','set_macro'):
        layer=op['layer']
        if kind=='add_macro':
            macro=op['id']
        else:
            macro=old_layers[layer]['macros'][op['macro']]['id']
        if kind=='remove_macro':
            entries=[entry for entry in entries if entry[:2]!=(layer,macro)]
        else:
            new_id=op.get('id',macro)
            if macro!=new_id:
                entries=[(layer,new_id,val) if (l,m)==(layer,macro) else (l,m,val)
                         for l,m,val in entries]
            if 'name' in op:
                value=_name_bytes(op['name']);key=(layer,new_id)
                index=next((i for i,entry in enumerate(entries) if entry[:2]==key),None)
                if index is None:
                    if value:
                        entries.append((layer,new_id,value))
                elif value:
                    entries[index]=(layer,new_id,value)
                else:
                    del entries[index]
    if (name,entries)!=original:
        _replace_tail(tail,32,_metadata_bytes(name,entries))


def public(value):
    if isinstance(value,dict):
        return {k:public(v) for k,v in value.items() if not k.startswith('_')}
    if isinstance(value,list):
        return [public(item) for item in value]
    return value


@dataclass(frozen=True)
class MappingDocument:
    raw: bytes
    _header: bytes
    _layers: tuple
    _tail: tuple
    _origin: bytes

    def view(self):
        editable,name,entries=_metadata(self._tail,self._layers)
        result=public({'layers':list(self._layers),
                       'holdMs':struct.unpack_from('<H',self._header,12)[0],
                       'doubleMs':struct.unpack_from('<H',self._header,14)[0],
                       'metadataEditable':editable,
                       'profileName':name.decode('utf-8') if editable else None,
                       **tail_view(self._tail,len(self._layers))})
        names={(layer,macro):value.decode('utf-8') for layer,macro,value in entries}
        for layer in result['layers']:
            for macro in layer['macros']:
                macro['name']=names.get((layer['id'],macro['id']),'') if editable else None
        return result


def encode(header,layers,tail):
    require(len(header)==28 and 1<=len(layers)<=4,'Invalid layer count/header')
    h=bytearray(header)
    h[24]=len(layers)
    payload=bytearray(h)
    for i,layer in enumerate(layers):
        payload.extend(layer_bytes(layer,i,len(layers)))
    tail_view(tail,len(layers))
    for tag,value in tail:
        require(0<=tag<255 and len(value)<=255,'Invalid tail record')
        payload.extend((tag,len(value)));payload.extend(value)
    payload.extend(b'\xff\0')
    require(len(payload)+4<=MAX_SIZE,'XMUL exceeds 4096 bytes')
    return struct.pack('<HH',len(payload)+4,binascii.crc_hqx(payload,0xffff))+payload


def parse_xmul(raw):
    raw=bytes(raw)
    require(42<=len(raw)<=MAX_SIZE,'Invalid XMUL envelope length')
    total,checksum=struct.unpack_from('<HH',raw)
    payload=raw[4:]
    require(total==len(raw) and binascii.crc_hqx(payload,0xffff)==checksum,'XMUL envelope CRC/length mismatch')
    r=Reader(payload)
    header=r.take(28)
    require(header[:8]==b'XMUL\x0a\0\0\0' and header[8]==1 and 1<=header[24]<=4,
            'Only one-slot XMUL v10 supports editing')
    layers=[read_layer(r) for _ in range(header[24])]
    tail=[]
    while True:
        tag,length=r.take(2)
        if tag==255:
            require(not length and r.pos==len(payload),'Invalid XMUL terminator')
            break
        tail.append((tag,r.take(length)))
    # Exact canonical re-emission must match: no hidden normalization.
    require(encode(header,layers,tail)==raw,'XMUL roundtrip was not byte-identical')
    return MappingDocument(raw,header,tuple(layers),tuple(tail),raw)


def _button_action(op):
    return dict(zip(('type','code','value','extra'),
                    byte_fields(op['action'],'type','code','value','extra')))


def _binding(op):
    return {'when':integer(op['when'],0,6),'action':_button_action(op)}


def _step(op):
    return {'event':integer(op['event'],0,1),'time':number(op['time']),
            'action':_button_action(op)}


def _zone(op,stick):
    result={'low':integer(op['low']),'high':integer(op['high']),
            'action':_button_action(op)}
    if stick:
        result['sector']=integer(op['sector'],0,7)
    return result


def _all_actions(layer):
    for activator in layer['activators']:
        for binding in activator['bindings']:
            yield binding['action']
    for section in layer['triggers']+layer['sticks']:
        for zone in section['zones']:
            yield zone['action']
    # Macro steps cannot invoke macros or layers by strict validation.


def _empty_layer(index,mode):
    return {'id':index,'mode':mode,'_reserved':b'\0\0','activators':[],'macros':[],
            'triggers':[{'enabled':False,'zones':[]} for _ in range(2)],
            'sticks':[{'enabled':False,'mode':0,'zones':[],'_unused':b''} for _ in range(2)]}


def _replace_tail(tail,tag,value,match=lambda _data: True):
    indices=[i for i,(t,d) in enumerate(tail) if t==tag and match(d)]
    require(len(indices)<=1,'Ambiguous tail record')
    if indices:
        if value is None:
            del tail[indices[0]]
        else:
            tail[indices[0]]=(tag,value)
    elif value is not None:
        tail.append((tag,value))


def _physical_slots(section):
    if not section['enabled']:
        return bytes(56)
    old=bytearray()
    for zone in section['zones']:
        old.extend(byte_fields(zone,'low','high','sector'))
        old.extend(byte_fields(zone['action'],'type','code','value','extra'))
    old.extend(section['_unused'])
    require(len(old)==56,'Invalid original stick zone slots')
    return bytes(old)


def _new_curve(raw, previous=None):
    require(isinstance(raw,list) and len(raw)==9,'Motion curve requires 9 bytes')
    curve=bytearray(integer(v) for v in raw)
    curve_valid(curve)
    # Inactive point bytes are not editable. Preserve the original unused
    # bytes while the selected curve point count remains below two.
    if previous is not None:
        for i in range(curve[4],2):
            curve[5+2*i:7+2*i]=previous[5+2*i:7+2*i]
    return bytes(curve)


def _tail_edit(op,tail,nlayer):
    kind=op['op']
    if kind=='set_layer_mask':
        layer=integer(op['layer'],0,nlayer-1);known=integer(op['known'],0,15)
        suppressed=integer(op['suppressed'],0,15)
        require(not suppressed & ~known,'Suppression must be subset of known mask')
        _replace_tail(tail,35,bytes((layer,known,suppressed)) if known else None,
                      lambda d:d[0]==layer)
    elif kind=='set_mouse':
        data=op['mouse'];old=next((d for tag,d in tail if tag==34),None)
        if data is None:
            value=None
        else:
            stick=integer(data['stick'],0,1);exclusive=boolean(data['exclusive'])
            value=bytes((stick,int(exclusive)))+_new_curve(data['curve'],old[2:] if old else None)
        _replace_tail(tail,34,value)
    elif kind=='set_tilt':
        data=op['tilt']; old=next((d for tag,d in tail if tag==33),None)
        if data is None:
            value=None
        else:
            axes=bytes((integer(data['axisX'],0,2),integer(data['axisY'],0,2),
                        integer(data['stick'],0,1),integer(data['invert'],0,3)))
            curve=_new_curve(data['curve'],old[4:13] if old else None)
            gates=data['gates']; keybytes=bytearray(old[14:18] if old else bytes(4))
            require(gates is None or (isinstance(gates,list) and len(gates)<=2),'Invalid tilt gates')
            if gates is not None:
                for i,gate in enumerate(gates):
                    keybytes[2*i:2*i+2]=bytes((integer(gate['mode'],0,1),integer(gate['key'],0,23)))
            value=axes+curve+bytes((255 if gates is None else len(gates),))+keybytes
        _replace_tail(tail,33,value)


def edit_mapping(document,operation):
    """Apply one explicit operation atomically to the immutable source document."""
    require(isinstance(document,MappingDocument) and isinstance(operation,dict),'Invalid mapping edit')
    # Reparse raw so callers cannot mutate the internal view to bypass checks.
    current=parse_xmul(document.raw)
    header=bytearray(current._header);layers=copy.deepcopy(list(current._layers))
    tail=list(current._tail);op=copy.deepcopy(operation)
    try:
        kind=op['op']
        if kind=='set_profile_name':
            pass  # Schema-checked metadata edit below.
        elif kind in ('set_mouse','set_tilt','set_layer_mask'):
            _tail_edit(op,tail,len(layers))
        elif kind=='set_timings':
            hold, double=struct.unpack_from('<HH',header,12)
            require(number(op.get('holdMs',hold))==hold,'Hold timing is stored but ignored by current firmware')
            struct.pack_into('<H',header,14,number(op.get('doubleMs',double)))
        elif kind=='add_layer':
            require(len(layers)<4,'Maximum four layers')
            layers.append(_empty_layer(len(layers),integer(op.get('mode',1),1,2)))
        elif kind=='remove_layer':
            idx=integer(op['layer'],1,len(layers)-1)
            require(idx==len(layers)-1,'Only last layer can be removed without renumbering')
            # Refuse removal if a preserved mask exists; it must be removed
            # explicitly and incoming shift references edited first.
            require(not any(tag==35 and d[0]==idx for tag,d in tail),'Remove layer mask first')
            del layers[idx]
        else:
            layer=take_index(layers,op['layer'])
            acts=layer['activators'];macros=layer['macros']
            if kind=='set_layer_mode':
                mode=integer(op['mode'],0,2)
                require(mode==0 if layer['id']==0 else mode in (1,2),'Invalid layer mode')
                layer['mode']=mode
            elif kind=='add_activator':
                acts.append({'source':integer(op['source'],0,23),'_reserved':b'\0\0',
                             'bindings':[_binding(op)]})
            elif kind=='remove_activator':
                del acts[integer(op['activator'],0,len(acts)-1)]
            elif kind in ('set_activator_source','add_binding','set_binding','remove_binding'):
                activator=take_index(acts,op['activator'])
                bindings=activator['bindings']
                if kind=='set_activator_source':
                    activator['source']=integer(op['source'],0,23)
                elif kind=='add_binding':
                    bindings.append(_binding(op))
                elif kind=='set_binding':
                    bindings[integer(op['binding'],0,len(bindings)-1)]=_binding(op)
                else:
                    require(len(bindings)>1,'Remove activator to remove its last binding')
                    del bindings[integer(op['binding'],0,len(bindings)-1)]
            elif kind=='add_macro':
                steps=op.get('steps',[])
                require(isinstance(steps,list),'Macro steps must be a list')
                macros.append({'id':integer(op['id']),'mode':integer(op.get('mode',0),0,3),
                               'interval':number(op.get('interval',0)),
                               'flags':integer(op.get('flags',0)),
                               'steps':[_step(step) for step in steps]})
            elif kind=='remove_macro':
                del macros[integer(op['macro'],0,len(macros)-1)]
            elif kind in ('set_macro','add_step','set_step','remove_step'):
                macro=take_index(macros,op['macro'])
                if kind=='set_macro':
                    old=macro['id'];new=integer(op.get('id',old))
                    macro.update(id=new,mode=integer(op.get('mode',macro['mode']),0,3),
                                 interval=number(op.get('interval',macro['interval'])),
                                 flags=integer(op.get('flags',macro['flags'])))
                    if new!=old:
                        require(sum(m['id']==new for m in macros)==1,'Macro ID already used')
                        for action in _all_actions(layer):
                            if action['type']==30 and action['code']==old:
                                action['code']=new
                else:
                    steps=macro['steps']
                    if kind=='add_step':
                        idx=integer(op.get('step',len(steps)),0,len(steps))
                        steps.insert(idx,_step(op))
                    elif kind=='set_step':
                        steps[integer(op['step'],0,len(steps)-1)]=_step(op)
                    else:
                        del steps[integer(op['step'],0,len(steps)-1)]
            elif kind in ('set_stick','set_trigger'):
                stick=kind=='set_stick'; side=integer(op['side'],0,1)
                sections=layer['sticks' if stick else 'triggers']
                zones=op['zones'];require(isinstance(zones,list),'Zones must be a list')
                changed={'enabled':boolean(op['enabled']),'zones':[_zone(row,stick) for row in zones]}
                if stick:
                    changed['mode']=integer(op.get('mode',0),0,2)
                    changed['_unused']=(_physical_slots(sections[side])[7*len(zones):]
                                        if changed['enabled'] else b'')
                sections[side]=changed
            else:
                raise MappingError('Unknown mapping operation')
        _edit_metadata(op,current._layers,tail)
        return replace(parse_xmul(encode(header,layers,tail)), _origin=document._origin)
    except (KeyError,TypeError,IndexError,struct.error) as error:
        raise MappingError('Invalid mapping operation fields') from error
