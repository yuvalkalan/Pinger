from basic import Color, Optional, color_display_name


LOG_FILE = 'log.txt'


LOG_MODE_R2Y = 'התחבר לתקשורת רציף לאחר נפילה'
LOG_MODE_R2G = 'הרותם עלה'
LOG_MODE_Y2R = 'התנתק מהרציף ונפל'
LOG_MODE_Y2G = 'התנתק מהרציף ועלה'
LOG_MODE_G2R = 'הרותם נפל'
LOG_MODE_G2Y = 'התחבר לתקשורת רציף מרותם'

LOG_MODES = {Color.RED: {Color.GRAY: None, Color.RED: None, Color.YELLOW: LOG_MODE_R2Y, Color.GREEN: LOG_MODE_R2G},
             Color.YELLOW: {Color.GRAY: None, Color.RED: LOG_MODE_Y2R, Color.YELLOW: None, Color.GREEN: LOG_MODE_Y2G},
             Color.GREEN: {Color.GRAY: None, Color.RED: LOG_MODE_G2R, Color.YELLOW: LOG_MODE_G2Y, Color.GREEN: None},
             Color.GRAY: {Color.GRAY: None, Color.RED: None, Color.YELLOW: None, Color.GREEN: None}}

MAX_SUBJECT_LENGTH = 27


def get_log_transition(from_color: Optional[str], to_color: Optional[str]) -> Optional[str]:
    if not from_color or not to_color or from_color == to_color or Color.GRAY in (from_color, to_color):
        return None
    if from_color in LOG_MODES and to_color in LOG_MODES[from_color]:
        return LOG_MODES[from_color][to_color]
    from_name = color_display_name(from_color)
    to_name = color_display_name(to_color)
    if from_color == Color.RED:
        return f'חזר מנפילה לצבע {to_name}'
    if to_color == Color.RED:
        return f'נפל מצבע {from_name}'
    return f'עבר מצבע {from_name} לצבע {to_name}'


def is_online_log_entry(value: str) -> Optional[bool]:
    if value in (LOG_MODE_R2G, LOG_MODE_Y2G):
        return True
    if value in (LOG_MODE_G2R, LOG_MODE_G2Y):
        return False
    if value.startswith('נפל מצבע '):
        return False
    if value.startswith('חזר מנפילה לצבע '):
        return not value.endswith(' yellow')
    if value.startswith('עבר מצבע ') and ' לצבע ' in value:
        target = value.rsplit(' לצבע ', 1)[1].strip()
        return target != 'yellow'
    return None
