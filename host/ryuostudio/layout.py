"""Strict, portable panel-pixel widget layout contract shared with the renderers."""
import copy
import math
import re

LIMITS = {
    'pin-group': (540, 340),
    'metric': (180, 110), 'system-fan': (230, 110),
    'pin': (150, 120), 'temperature': (180, 130), 'power': (180, 110),
    'fans': (190, 110), 'connector': (350, 70), 'cpu': (180, 95),
    'pump': (230, 95), 'board': (180, 95), 'weather': (180, 300),
    'storage': (180, 130), 'clock': (180, 110),
}
PIN_STYLES = frozenset(('matrix', 'bars', 'connector', 'dials', 'columns', 'thermal'))
SENSORS = frozenset(('cpu-temperature', 'cpu-load', 'cpu-usage', 'cpu-power', 'cpu-frequency', 'cpu-voltage', 'chipset',
                     'memory-load', 'memory-temperature', 'disk-activity', 'disk-temperature', 'gpu-load', 'gpu-memory-temperature', 'gpu-hotspot'))


def default_layout():
    return dict(version=1, mode='default', widgets=[])


def finite(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_layout(value):
    if not isinstance(value, dict) or set(value) != {'version', 'mode', 'widgets'}:
        raise ValueError('Invalid layout fields')
    if type(value['version']) is not int or value['version'] != 1 or not isinstance(value['mode'], str) or value['mode'] not in ('default', 'custom'):
        raise ValueError('Unsupported layout version or mode')
    widgets = value['widgets']
    if not isinstance(widgets, list) or len(widgets) > 40 or (value['mode'] == 'default' and widgets):
        raise ValueError('Invalid widget collection')
    seen = set()
    for widget in widgets:
        if not isinstance(widget, dict) or not isinstance(widget.get('type'), str) or widget['type'] not in LIMITS:
            raise ValueError('Invalid widget type')
        fields = {'id', 'type', 'title', 'x', 'y', 'w', 'h', 'textScale'} | ({'pin'} if widget['type'] == 'pin' else {'style'} if widget['type'] == 'pin-group' else {'sensor'} if widget['type'] == 'metric' else {'channel'} if widget['type'] == 'system-fan' else set())
        if set(widget) != fields:
            raise ValueError('Invalid widget fields')
        ident, title = widget['id'], widget['title']
        if not isinstance(ident, str) or not re.fullmatch(r'[a-z0-9-]{1,60}', ident) or ident in seen:
            raise ValueError('Invalid or duplicate widget ID')
        seen.add(ident)
        if not isinstance(title, str) or not 1 <= len(title) <= 45 or any(ord(c) < 32 or ord(c) == 127 for c in title):
            raise ValueError('Invalid widget title')
        min_w, min_h = LIMITS[widget['type']]
        if not all(finite(widget[key], low, high) for key, low, high in
                   (('x', 0, 2240), ('y', 0, 1080), ('w', min_w, 2240), ('h', min_h, 1080), ('textScale', 70, 160))):
            raise ValueError('Invalid widget position, size or text scale')
        if widget['x'] + widget['w'] > 2240.001 or widget['y'] + widget['h'] > 1080.001:
            raise ValueError('Widget extends beyond the panel')
        if widget['type'] == 'pin' and (type(widget['pin']) is not int or not 1 <= widget['pin'] <= 6):
            raise ValueError('Invalid pin channel')
        if widget['type'] == 'pin-group' and (not isinstance(widget['style'], str) or widget['style'] not in PIN_STYLES):
            raise ValueError('Invalid pin presentation')
        if widget['type'] == 'metric' and (not isinstance(widget['sensor'], str) or widget['sensor'] not in SENSORS):
            raise ValueError('Invalid sensor')
        if widget['type'] == 'system-fan' and (not isinstance(widget['channel'], str) or not 1 <= len(widget['channel']) <= 80 or any(ord(c) < 32 or ord(c) == 127 for c in widget['channel'])):
            raise ValueError('Invalid fan channel')
    return copy.deepcopy(value)
