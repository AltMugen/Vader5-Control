"""Independent convenience mapping onto existing native XMUL stick endpoints.

Preset node coordinates and keep-deadzone behavior were verified in the public
Space Station web basic stick assets; no vendor source/runtime is embedded.
"""

PRESETS = {
    'standard': ((85, 85), (170, 170)),
    'smooth': ((85, 50), (170, 200)),
    'fast': ((60, 160), (160, 235)),
    'dynamic': ((80, 50), (175, 210)),
    'gentle': ((85, 70), (170, 185)),
}
FIELDS = ('deadzone', 'compensation', 'maxStart', 'maxOutput')


def percent(raw):
    return (raw * 100 + 127) // 255


def raw_percent(value):
    return (value * 255 + 50) // 100


def limits(nodes, field):
    if len(nodes) < 2 or field not in FIELDS:
        raise ValueError('missing curve or invalid field')
    if field == 'deadzone':
        return 0, min(nodes[1][0], nodes[-1][0] - 1), 0, 0
    if field == 'maxStart':
        return max(nodes[-2][0], nodes[0][0] + 1), 255, -1, 0
    return 0, 255, 0 if field == 'compensation' else -1, 1


def edit_percent(nodes, field, value):
    """Only change the selected endpoint coordinate; never rescale midpoints.

    Rounded UI re-selection is a no-op, including for non-round-trip bytes.
    Bounds are presented in percent; an edge rounding to a neighboring node's
    raw coordinate clamps to that exact raw bound, not to an invalid curve.
    """
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError('invalid percentage')
    low, high, index, axis = limits(nodes, field)
    original = nodes[index][axis]
    if not percent(low) <= value <= percent(high):
        raise ValueError('percentage outside existing curve bounds')
    if percent(original) == value:
        return tuple(nodes)
    new = [list(node) for node in nodes]
    new[index][axis] = max(low, min(high, raw_percent(value)))
    return tuple(tuple(node) for node in new)


def preset_nodes(nodes, name):
    if len(nodes) < 2 or name not in PRESETS:
        raise ValueError('invalid preset or missing curve')
    points = PRESETS[name]
    if nodes[0][0] > points[0][0]:
        raise ValueError('dead zone exceeds first intermediate point')
    return ((nodes[0][0], 0), *points, (255, 255))


def view(curve):
    nodes = curve.nodes
    if not nodes:
        return {}
    fields = {}
    for field in FIELDS:
        low, high, index, axis = limits(nodes, field)
        fields[field] = {'value': percent(nodes[index][axis]), 'min': percent(low), 'max': percent(high)}
    selected = next((name for name in PRESETS if nodes[0][0] <= PRESETS[name][0][0]
                     and preset_nodes(nodes, name) == nodes), '')
    return {'fields': fields, 'round': bool((curve.flags or 0) & 4), 'preset': selected,
            'allowedPresets': [name for name, points in PRESETS.items() if nodes[0][0] <= points[0][0]]}
