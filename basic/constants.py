from typing import *
import enum

COLOR = str
POSITION = Tuple[int, int]


class BaseEnum(enum.Enum):
    def __get__(self, *args, **kwargs):
        return self.value


class Keycodes(BaseEnum):
    A = 65
    SHIFT = 16
    ESCAPE = 27
    LEFT = 37
    UP = 38
    RIGHT = 39
    DOWN = 40
    DELETE = 46


class Modifiers(BaseEnum):
    SHIFT = 'SHIFT'
    CAPS_LOCK = 'CAPS_LOCK'
    CTRL = 'CTRL'
    LEFT_ALT = 'LEFT_ALT'
    NUM_LOCK = 'NUM_LOCK'
    RIGHT_ALT = 'RIGHT_ALT'
    MOUSE_LEFT = 'MOUSE_LEFT'
    MOUSE_MID = 'MOUSE_MID'
    MOUSE_RIGHT = 'MOUSE_RIGHT'
    SCROLL_LOCK = 'SCROLL_LOCK'


class Color(BaseEnum):
    BLACK: COLOR = '#000000'
    RED: COLOR = '#FF0000'
    GREEN: COLOR = '#00FF00'
    BLUE: COLOR = '#0000FF'
    WHITE: COLOR = '#FFFFFF'
    YELLOW: COLOR = '#FFFF00'
    GRAY: COLOR = '#808080'
    ORANGE: COLOR = '#FFA500'


class Status(BaseEnum):
    CALCULATING = 'Calculating...'
    ONLINE = 'Online'
    OFFLINE = 'Offline'
    PAUSED = 'Paused'


FILE_TYPES = (('Pinger Files (*.pngr)', '*.pngr'), ('All Files (*.*)', '*.*'))
MAX_AUTO_INSERT_IPS = 512

MODIFIER_KEYS = {Modifiers.SHIFT: 1,
                 Modifiers.CAPS_LOCK: 2,
                 Modifiers.CTRL: 4,
                 Modifiers.NUM_LOCK: 8,
                 Modifiers.SCROLL_LOCK: 32,
                 Modifiers.MOUSE_LEFT: 256,
                 Modifiers.MOUSE_MID: 512,
                 Modifiers.MOUSE_RIGHT: 1024,
                 Modifiers.LEFT_ALT: 131072,
                 Modifiers.RIGHT_ALT: 131080}

NAMED_COLORS = {
    'green': Color.GREEN,
    'lime': Color.GREEN,
    'yellow': Color.YELLOW,
    'red': Color.RED,
    'blue': Color.BLUE,
    'gray': Color.GRAY,
    'grey': Color.GRAY,
    'black': Color.BLACK,
    'white': Color.WHITE,
    'orange': '#FFA500',
    'cyan': '#00FFFF',
    'aqua': '#00FFFF',
    'magenta': '#FF00FF',
    'purple': '#800080',
    'pink': '#FFC0CB',
    'brown': '#A52A2A',
    'navy': '#000080',
    'teal': '#008080',
    'olive': '#808000',
    'gold': '#FFD700',
}

HEX_TO_COLOR_NAME = {
    Color.YELLOW: 'yellow',
    Color.GREEN: 'green',
    Color.RED: 'red',
    Color.BLUE: 'blue',
    Color.GRAY: 'gray',
    Color.BLACK: 'black',
    Color.WHITE: 'white',
    '#FFA500': 'orange',
    '#00FFFF': 'cyan',
    '#FF00FF': 'magenta',
    '#800080': 'purple',
    '#FFC0CB': 'pink',
    '#A52A2A': 'brown',
    '#000080': 'navy',
    '#008080': 'teal',
    '#808000': 'olive',
    '#FFD700': 'gold',
}

RED_COLOR_NAME = 'אדום'

HEX_TO_HEBREW_COLOR_NAME = {
    Color.YELLOW: 'צהוב',
    Color.GREEN: 'ירוק',
    Color.RED: RED_COLOR_NAME,
    Color.BLUE: 'כחול',
    Color.GRAY: 'אפור',
    Color.BLACK: 'שחור',
    Color.WHITE: 'לבן',
    '#FFA500': 'כתום',
    '#00FFFF': 'תכלת',
    '#FF00FF': 'מגנטה',
    '#800080': 'סגול',
    '#FFC0CB': 'ורוד',
    '#A52A2A': 'חום',
    '#000080': 'כחול כהה',
    '#008080': 'טורקיז',
    '#808000': 'זית',
    '#FFD700': 'זהב',
}

_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')


def normalize_color(color_str: str, tk_widget=None) -> Optional[str]:
    if not isinstance(color_str, str):
        return None
    cleaned = color_str.strip()
    if not cleaned:
        return None
    named = NAMED_COLORS.get(cleaned.lower())
    if named is not None:
        return named
    if cleaned.startswith('#'):
        digits = cleaned[1:]
        if len(digits) == 6 and all(ch in _HEX_DIGITS for ch in digits):
            return '#' + digits.upper()
        if len(digits) == 3 and all(ch in _HEX_DIGITS for ch in digits):
            return '#' + ''.join(ch * 2 for ch in digits).upper()
        return None
    if tk_widget is not None:
        try:
            r16, g16, b16 = tk_widget.winfo_rgb(cleaned)
            return f'#{r16 >> 8:02X}{g16 >> 8:02X}{b16 >> 8:02X}'
        except Exception:
            return None
    return None


def color_display_name(color_hex: str) -> str:
    norm = normalize_color(color_hex) or color_hex
    return HEX_TO_COLOR_NAME.get(norm, norm)


def default_color_name(color_hex: str) -> str:
    norm = normalize_color(color_hex) or color_hex
    return HEX_TO_HEBREW_COLOR_NAME.get(norm, color_display_name(norm))


def text_fg_for_bg(color_hex: str) -> str:
    norm = normalize_color(color_hex)
    if norm and len(norm) == 7 and norm.startswith('#'):
        r = int(norm[1:3], 16)
        g = int(norm[3:5], 16)
        b = int(norm[5:7], 16)
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum < 60:
            return Color.WHITE
    return Color.BLACK
