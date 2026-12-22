"""Independent host-facing labels, editing choices and offline macro preview.

Numeric IDs are the firmware XMUL v10 enum. Media names verified against the
public Space Station macroPatterns asset; unlabelled supported bit codes remain
explicit numeric choices. This module has no hardware access.
"""
SOURCES = ('A','B','X','Y','LB','RB','Select','Start','LS','RS','D-pad ↑','D-pad ↓','D-pad ←','D-pad →','C','Z','M1','M2','M3','M4','M5','M6','LT','RT')
EVENTS = ('Удержание','Короткое нажатие','Долгое нажатие','Двойное нажатие','Нажатие (импульс)','Отпускание (импульс)','Переключение')
TYPES = {0:'Кнопка геймпада',1:'Клавиатура',2:'Кнопка мыши',3:'Медиа',10:'Turbo',20:'Shift (удержание)',21:'Shift (переключение)',30:'Макрос',40:'Движение мыши',41:'Колесо мыши',42:'Левый стик (симуляция)',43:'Правый стик (симуляция)',44:'LT (симуляция)',45:'RT (симуляция)',46:'Моторы (симуляция)'}
MODES = ('Один раз','Повтор (остановить сразу)','Повтор (закончить цикл)','Удержание последнего состояния')
SECTORS = ('↑','↓','←','→','↖','↗','↙','↘')
ZONE_MODES = ('4 направления','8 направлений','4 направления с перекрытием')
KEYS = {**{4+i:chr(65+i) for i in range(26)},**{30+i:str((i+1)%10) for i in range(10)},
        40:'Enter',41:'Esc',42:'Backspace',43:'Tab',44:'Space',45:'-',46:'=',47:'[',48:']',49:'\\',51:';',52:"'",53:'`',54:',',55:'.',56:'/',57:'Caps Lock',
        **{58+i:f'F{i+1}' for i in range(12)},70:'Print Screen',71:'Scroll Lock',72:'Pause',73:'Insert',74:'Home',75:'Page Up',76:'Delete',77:'End',78:'Page Down',79:'→',80:'←',81:'↓',82:'↑',83:'Num Lock',84:'Numpad /',85:'Numpad *',86:'Numpad -',87:'Numpad +',88:'Numpad Enter',**{89+i:f'Numpad {i+1}' for i in range(9)},98:'Numpad 0',99:'Numpad .',**{104+i:f'F{i+13}' for i in range(12)},255:'Только модификаторы'}
MEDIA = {0:'Громкость +',1:'Громкость −',2:'Воспроизведение / пауза',3:'Следующий трек',4:'Предыдущий трек',5:'Стоп',7:'Без звука',101:'Сон',102:'Пробуждение'}
MOUSE = ('Левая кнопка','Правая кнопка','Средняя кнопка','Назад','Вперёд')


def choices(mapping):
    return [{'id':k,'label':v} for k,v in (mapping.items() if isinstance(mapping,dict) else enumerate(mapping))]


def catalog():
    return {'sources':choices(SOURCES),'events':choices(EVENTS),'types':choices(TYPES),'modes':choices(MODES),'sectors':choices(SECTORS),'zoneModes':choices(ZONE_MODES),
            'buttons':choices(SOURCES[:14]),'keys':choices(KEYS),'mouse':choices(MOUSE),'media':choices({n:MEDIA.get(n, 'Media ID '+str(n)) for n in (*range(13),*range(100,113))})}


def signed(raw): return raw if raw < 128 else raw - 256


def action_label(action, tr=lambda x:x):
    t,c,v,e=(action[k] for k in ('type','code','value','extra'))
    name=tr(TYPES.get(t,'RAW'))
    if t in (0,10):
        return name+' · '+(SOURCES[c] if c<14 else str(c))+(f' · {(v|(e<<8))*10} ms' if t==10 else '')
    if t==1:
        modifiers=['LCtrl','LShift','LAlt','LGUI','RCtrl','RShift','RAlt','RGUI']
        prefix='+'.join(m for i,m in enumerate(modifiers) if v&(1<<i))
        return name+' · '+((prefix+'+') if prefix and c not in (0,255) else prefix)+('' if prefix and c in (0,255) else tr(KEYS.get(c,f'HID {c}')))
    if t==2:return name+' · '+(tr(MOUSE[c]) if c<5 else f'ID {c}')
    if t==3:return name+' · '+tr(MEDIA.get(c,f'ID {c}'))
    if t in (20,21,30):return name+f' #{c}'
    if t in (40,42,43,46):return name+f' · {signed(c)}, {signed(v)}' if t != 46 else name+f' · {c}, {v}'
    if t==41:return name+f' · {signed(c)}'
    if t in (44,45):return name+f' · {c}/255'
    return name+f' · {c}/{v}/{e}'


def decorate(view, tr=lambda x:x):
    """View-only additions. Never pass decorated objects into the codec."""
    import copy
    view=copy.deepcopy(view)
    for layer in view['layers']:
        for activator in layer['activators']:
            activator['label']=SOURCES[activator['source']]
            for binding in activator['bindings']:
                binding['label']=action_label(binding['action'],tr)
        for macro in layer['macros']:
            macro['timelineWarning']=timeline_issues(macro['steps'],macro['mode']==3)
            for step in macro['steps']:
                step['label']=action_label(step['action'],tr)
        for section in layer['triggers']+layer['sticks']:
            for zone in section['zones']:
                zone['label']=action_label(zone['action'],tr)
    return view


def next_macro_id(layer):
    used={m['id'] for m in layer['macros']}
    return next(i for i in range(256) if i not in used)


def copy_macro_operation(source_macro,target_layer,target_index):
    """Copy semantic, validated macro data only; new ID in destination layer."""
    return {'op':'add_macro','layer':target_index,'id':next_macro_id(target_layer),
            'mode':source_macro['mode'],'interval':source_macro['interval'],'flags':source_macro['flags'],
            'steps':[{k:step[k] for k in ('event','time','action')} for step in source_macro['steps']],
            **({'name':source_macro['name']} if isinstance(source_macro.get('name'),str) else {})}


def action_allowed(action, kind, when, layer, macro_modes):
    """Additional runtime/UI guard for newly authored actions; existing opaque
    or less useful but format-valid values are not rewritten on inspection."""
    t=action['type']; c=action['code']
    if kind=='step' and t in (10,20,21,30): return False
    if kind=='zone' and t in (20,21): return False
    if kind=='binding':
        if t in (20,21) and (layer!=0 or when!=0 or c==0): return False
        if t==10 and when in (1,4,5): return False
        if t==30 and when in (1,4,5) and macro_modes.get(c)!=0:return False
    if t==2 and c>=5:return False
    if t==3 and c not in (*range(13),*range(100,113)):return False
    return True


def timeline_issues(steps,allow_held=False):
    held=set(); bad=False
    for step in steps:
        a=step['action']; key=(a['type'],a['code'],a['value'],a['extra'])
        if a['type']==0:key=(0,a['code'])
        if step['event']==0:
            if key in held: bad=True
            held.add(key)
        else:
            if key not in held: bad=True
            held.discard(key)
    return bool((held and not allow_held) or bad)


def normalize_qml(value):
    """Qt converts JS numbers to doubles in nested QVariantMaps. Accept only
    exact finite integers and plain JSON-shaped values at the UI boundary;
    preserve booleans so the wire codec still enforces exact field types."""
    import math
    if hasattr(value, 'toVariant'):
        value=value.toVariant()
    if type(value) is float:
        if not math.isfinite(value) or not value.is_integer() or abs(value)>2**53-1:
            raise ValueError('Expected exact integer')
        return int(value)
    if isinstance(value,dict):
        if not all(type(key) is str for key in value):raise ValueError('Invalid mapping field')
        return {key:normalize_qml(item) for key,item in value.items()}
    if isinstance(value,(tuple,list)):
        return [normalize_qml(item) for item in value]
    if value is None or type(value) in (str,int,bool):return value
    raise ValueError('Invalid mapping field type')


def action_identity(action):
    """Semantic target identity, not unused bytes. Keep first raw action.
    XMUL action payload layouts are from mapping/action.h/held_actions.c.
    """
    t,c,v,e=(action[k] for k in ('type','code','value','extra'))
    if t in (0,2,3,20,21,30,41,44,45):return (t,c)
    if t in (1,40,42,43,46):return (t,c,v)
    return (t,c,v,e)


def convert_hold_steps(steps, to_hold, interval=50):
    """Space Station's mode-conversion semantics, independently encoded.

    Entering hold retains unique press targets, dropping releases; leaving
    hold expands each press into a press/release pair. Official default is
    50 ms; an explicitly chosen interval is supported in the host preview.
    The first raw action is preserved, including reserved bytes. No name or
    macro ID is changed; never truncate or silently convert joystick actions.
    """
    if type(interval) is not int or not 1<=interval<=65535:
        raise ValueError('Интервал преобразования должен быть от 1 до 65535 мс.')
    if to_hold and any(step['action']['type'] in (42,43) for step in steps):
        raise ValueError('Режим удержания не поддерживает симуляцию стиков.')
    result=[];seen=set()
    for step in steps:
        if step['event']!=0:continue
        action=dict(step['action']); key=action_identity(action)
        if to_hold and key in seen:continue
        seen.add(key)
        result.append({'event':0,'time':len(result)*interval,'action':action})
        if not to_hold:result.append({'event':1,'time':len(result)*interval,'action':dict(action)})
    if len(result)>32 or (result and result[-1]['time']>65535):
        raise ValueError('Преобразование превышает лимит 32 шагов или 65535 мс.')
    return result
