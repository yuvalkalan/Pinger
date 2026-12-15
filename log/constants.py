from basic import Color, Optional, RED_COLOR_NAME, default_color_name
from settings import settings


LOG_FILE_SUFFIX = '.log.txt'
MAX_SUBJECT_LENGTH = 27
LOG_CHANGE_PREFIX = 'השתנה מ'


def log_path_for_pngr(pngr_path: Optional[str]) -> Optional[str]:
    if not pngr_path:
        return None
    return f'{pngr_path}{LOG_FILE_SUFFIX}'

_LEGACY_ONLINE_LOGS = ('הרותם עלה', 'התנתק מהרציף ועלה')
_LEGACY_OFFLINE_LOGS = ('הרותם נפל', 'התחבר לתקשורת רציף מרותם', 'התנתק מהרציף ונפל', 'התחבר לתקשורת רציף לאחר נפילה')


def format_log_transition(from_name: str, to_name: str) -> str:
    return f'השתנה מ{from_name} ל{to_name}'


def get_log_transition(
    from_color: Optional[str],
    to_color: Optional[str],
    from_name: Optional[str] = None,
    to_name: Optional[str] = None,
) -> Optional[str]:
    if not from_color or not to_color or from_color == to_color or Color.GRAY in (from_color, to_color):
        return None
    resolved_from = settings.get_color_name(from_color, fallback_name=from_name)
    resolved_to = settings.get_color_name(to_color, fallback_name=to_name)
    return format_log_transition(resolved_from, resolved_to)


def is_online_log_entry(value: str) -> Optional[bool]:
    if value.startswith(LOG_CHANGE_PREFIX) and ' ל' in value:
        rest = value[len(LOG_CHANGE_PREFIX):]
        offline_names = {RED_COLOR_NAME, 'red', default_color_name(Color.YELLOW), 'yellow'}
        online_names = {default_color_name(Color.GREEN), 'green'}
        for c_hex, _, name in settings.color_thresholds:
            if c_hex == Color.YELLOW:
                offline_names.add(name)
            else:
                online_names.add(name)
        for candidate in sorted(offline_names | online_names, key=len, reverse=True):
            if rest.endswith(f' ל{candidate}'):
                return candidate not in offline_names
        if ' ל' in rest:
            target = rest.rsplit(' ל', 1)[1].strip()
            return target not in offline_names
    if value in _LEGACY_ONLINE_LOGS:
        return True
    if value in _LEGACY_OFFLINE_LOGS:
        return False
    if value.startswith('נפל מצבע '):
        return False
    if value.startswith('חזר מנפילה לצבע '):
        return not value.endswith(' yellow')
    if value.startswith('עבר מצבע ') and ' לצבע ' in value:
        target = value.rsplit(' לצבע ', 1)[1].strip()
        return target != 'yellow'
    return None
