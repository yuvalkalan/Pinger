import threading
from tkinter import ttk
from .constants import *


def _clamp_setting(key, value):
    if value is None:
        return DEFAULT_SETTINGS[key]
    min_val, max_val = RANGE_OF_SETTINGS[key]
    return max(min(int(value), max_val), min_val)


def _sanitize_color_thresholds(thresholds) -> Tuple[Tuple[str, int, str], ...]:
    min_t, max_t = COLOR_THRESHOLD_RANGE
    by_thresh = {}
    for item in thresholds:
        if not isinstance(item, (tuple, list)) or len(item) not in (2, 3):
            continue
        raw_color, raw_thresh = item[0], item[1]
        raw_name = item[2] if len(item) == 3 else ''
        norm_color = normalize_color(str(raw_color))
        if norm_color is None or norm_color in (Color.RED, Color.GRAY):
            continue
        try:
            thresh = max(min(int(raw_thresh), max_t), min_t)
        except (TypeError, ValueError):
            continue
        clean_name = (
            str(raw_name).replace(',', ' ').replace(':', ' ').replace('\r', ' ').replace('\n', ' ').strip()
            if raw_name is not None
            else ''
        )
        if not clean_name:
            clean_name = default_color_name(norm_color)
        by_thresh[thresh] = (norm_color, clean_name)
    if not by_thresh:
        return DEFAULT_COLOR_THRESHOLDS
    return tuple((color_hex, thresh, name) for thresh, (color_hex, name) in sorted(by_thresh.items()))


def _parse_color_thresholds(raw_value: str) -> Tuple[Tuple[str, int, str], ...]:
    entries = []
    for entry in raw_value.split(','):
        entry = entry.strip()
        if not entry or ':' not in entry:
            continue
        parts = entry.split(':', 2)
        if len(parts) == 2:
            entries.append((parts[0].strip(), parts[1].strip()))
        elif len(parts) == 3:
            entries.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    return _sanitize_color_thresholds(entries)


def _format_color_thresholds(thresholds) -> str:
    sanitized = _sanitize_color_thresholds(thresholds)
    return ','.join(f'{color_hex}:{thresh}:{name}' for color_hex, thresh, name in sanitized)


class Settings:
    def __init__(self):
        self._running = True
        self._stop_event = threading.Event()
        self._root = None
        self._tree_head_stl = None
        self._tree_body_stl = None
        self._table_adder = 0

        self._text_size = None
        self._ping_sleep_timer = None
        self._ping_timeout = None
        self._ping_buffer_size = None
        self._ping_ttl = None
        self._statistics_capacity = None
        self._num_of_tables = None
<<<<<<< HEAD
=======
        self._min_threshold = None
        self._max_threshold = None
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
        self._log_save = None
        self._max_miss_threshold = None
        self._have_changed = False
        self._color_thresholds: Tuple[Tuple[str, int, str], ...] = DEFAULT_COLOR_THRESHOLDS
        self.config_params = dict(DEFAULT_SETTINGS)

    @property
    def have_changed(self) -> bool:
        return self._have_changed

    @have_changed.setter
    def have_changed(self, value: bool):
        self._have_changed = bool(value)

    @property
    def running(self):
        return self._running

    @running.setter
    def running(self, running):
        self._running = running
        if not running:
            self._stop_event.set()
        else:
            self._stop_event.clear()

    @property
    def stop_event(self):
        return self._stop_event

    @property
    def tree_head_stl(self):
        return self._tree_head_stl

    @property
    def tree_body_stl(self):
        return self._tree_body_stl

    @property
    def table_adder(self):
        last = self._table_adder % self._num_of_tables
        self._table_adder = (last + 1) % self._num_of_tables
        return last

    def reset_adder(self):
        self._table_adder = 0

    @staticmethod
    def parse_settings_lines(lines) -> Tuple[Dict[str, int], Tuple[Tuple[str, int, str], ...]]:
        items = dict(DEFAULT_SETTINGS)
        color_thresholds = None
        legacy_dock = None
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue
            if '=' not in line:
                raise ValueError(f'Invalid setting line: {line}')
            key, value = line.split('=', 1)
            key = key.strip()
            value = value.strip()
            if key == COLOR_THRESHOLDS_KEY:
                color_thresholds = _parse_color_thresholds(value)
            elif key == Config.DOCK_TIME:
                try:
                    min_t, max_t = COLOR_THRESHOLD_RANGE
                    legacy_dock = max(min(int(value), max_t), min_t)
                except ValueError:
                    pass
            elif key in RANGE_OF_SETTINGS:
                try:
                    parsed = int(value)
                except ValueError:
                    continue
                items[key] = _clamp_setting(key, parsed)
        if color_thresholds is not None:
            final_thresholds = color_thresholds
        elif legacy_dock is not None:
            final_thresholds = (
                (
                    (Color.YELLOW, 0, default_color_name(Color.YELLOW)),
                    (Color.GREEN, legacy_dock, default_color_name(Color.GREEN)),
                )
                if legacy_dock > 0
                else ((Color.GREEN, 0, default_color_name(Color.GREEN)),)
            )
        else:
            final_thresholds = DEFAULT_COLOR_THRESHOLDS
        return items, final_thresholds

    def serialize_settings(self) -> str:
        lines = [PNGR_SETTINGS_SECTION]
        lines.extend(f'{key}={value}' for key, value in self.config_params.items())
        lines.append(f'{COLOR_THRESHOLDS_KEY}={_format_color_thresholds(self._color_thresholds)}')
        return '\n'.join(lines) + '\n'

    def set_text_size(self, new_text_size):
        if new_text_size is None:
            return
        self._text_size = _clamp_setting(Config.TEXT_SIZE, new_text_size)
        if self._root:
            self._set_config()

    def set_settings(self, new_settings, color_thresholds=None, mark_changed=True):
        prev_params = self.config_params
        prev_colors = self.color_thresholds
        self.config_params = new_settings
        if color_thresholds is not None:
            self.color_thresholds = color_thresholds
        if mark_changed:
            if self.config_params != prev_params or self.color_thresholds != prev_colors:
                self._have_changed = True
        else:
            self._have_changed = False

    def reset_settings(self, mark_changed=True):
        self.set_settings(dict(DEFAULT_SETTINGS), color_thresholds=DEFAULT_COLOR_THRESHOLDS, mark_changed=mark_changed)

    def _set_config(self):
        self._tree_head_stl = ttk.Style()
        self._tree_head_stl.configure('Treeview.Heading',
                                      font=(DEF_TEXT_FONT, self.text_size * TEXT_HEAD_RATIO, 'bold'))
        self._tree_body_stl = ttk.Style()
        self.tree_body_stl.configure('Treeview', font=(DEF_TEXT_FONT, self.text_size, 'bold'),
                                     rowheight=self.text_size * 2)

    @property
    def text_size(self):
        return self._text_size

    @property
    def ping_sleep_timer(self):
        return self._ping_sleep_timer

    @property
    def ping_timeout(self):
        return self._ping_timeout

    @property
    def ping_buffer_size(self):
        return self._ping_buffer_size

    @property
    def ping_ttl(self):
        return self._ping_ttl

    @property
    def statistics_capacity(self):
        return self._statistics_capacity

    @property
    def num_of_tables(self):
        return self._num_of_tables

    @property
<<<<<<< HEAD
    def dock_time(self):
        for color_hex, min_thresh, _ in self._color_thresholds:
            if color_hex == Color.GREEN:
                return min_thresh
        return Default.DOCK_TIME

    @property
    def color_thresholds(self) -> List[Tuple[str, int, str]]:
        return list(self._color_thresholds)

    @color_thresholds.setter
    def color_thresholds(self, value):
        self._color_thresholds = _sanitize_color_thresholds(value)

    def get_color_entry_for_rtt(self, rtt) -> Tuple[str, str]:
        if rtt is None:
            return Color.RED, RED_COLOR_NAME
        thresholds = self._color_thresholds
        if not thresholds:
            return Color.GREEN, default_color_name(Color.GREEN)
        assigned_color, _, assigned_name = thresholds[0]
        for color_hex, min_thresh, name in thresholds:
            if rtt >= min_thresh:
                assigned_color = color_hex
                assigned_name = name
            else:
                break
        return assigned_color, assigned_name

    def get_color_for_rtt(self, rtt) -> str:
        return self.get_color_entry_for_rtt(rtt)[0]

    def get_color_name(self, color_hex: Optional[str], fallback_name: Optional[str] = None) -> str:
        if not color_hex:
            return fallback_name or ''
        norm = normalize_color(color_hex) or color_hex
        if norm == Color.RED:
            return RED_COLOR_NAME
        matches = [name for c_hex, _, name in self._color_thresholds if c_hex == norm]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            if fallback_name in matches:
                return fallback_name
            return fallback_name or matches[-1]
        return fallback_name or default_color_name(norm)
=======
    def min_threshold(self):
        return self._min_threshold

    @property
    def max_threshold(self):
        return self._max_threshold
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6

    @property
    def log_save(self):
        return self._log_save

    @property
    def max_miss_threshold(self):
        return self._max_miss_threshold

    @property
    def config_params(self):
        return {Config.TEXT_SIZE: self.text_size,
                Config.SLEEP_TIMER: self.ping_sleep_timer,
                Config.TIMEOUT: self.ping_timeout,
                Config.BUFFER_SIZE: self.ping_buffer_size,
                Config.TTL: self.ping_ttl,
                Config.STATISTICS_CAPACITY: self.statistics_capacity,
                Config.NUM_OF_TABLES: self.num_of_tables,
<<<<<<< HEAD
=======
                Config.MIN_THRESHOLD: self.min_threshold,
                Config.MAX_THRESHOLD: self.max_threshold,
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
                Config.LOG_SAVE: self._log_save,
                Config.MAX_MISS_THRESHOLD: self.max_miss_threshold}

    @config_params.setter
    def config_params(self, config_params):
<<<<<<< HEAD
        self._text_size = _clamp_setting(Config.TEXT_SIZE, config_params.get(Config.TEXT_SIZE))
        self._ping_sleep_timer = _clamp_setting(Config.SLEEP_TIMER, config_params.get(Config.SLEEP_TIMER))
        self._ping_timeout = _clamp_setting(Config.TIMEOUT, config_params.get(Config.TIMEOUT))
        self._ping_buffer_size = _clamp_setting(Config.BUFFER_SIZE, config_params.get(Config.BUFFER_SIZE))
        self._ping_ttl = _clamp_setting(Config.TTL, config_params.get(Config.TTL))
        self._statistics_capacity = _clamp_setting(
            Config.STATISTICS_CAPACITY, config_params.get(Config.STATISTICS_CAPACITY)
        )
        self._num_of_tables = _clamp_setting(Config.NUM_OF_TABLES, config_params.get(Config.NUM_OF_TABLES))
        self._log_save = _clamp_setting(Config.LOG_SAVE, config_params.get(Config.LOG_SAVE))
        self._max_miss_threshold = _clamp_setting(
            Config.MAX_MISS_THRESHOLD, config_params.get(Config.MAX_MISS_THRESHOLD)
        )
        self._table_adder %= self._num_of_tables
=======
        self._text_size = config_params[Config.TEXT_SIZE]
        self._ping_sleep_timer = config_params[Config.SLEEP_TIMER]
        self._ping_timeout = config_params[Config.TIMEOUT]
        self._ping_buffer_size = config_params[Config.BUFFER_SIZE]
        self._ping_ttl = config_params[Config.TTL]
        self._statistics_capacity = config_params[Config.STATISTICS_CAPACITY]
        self._num_of_tables = config_params[Config.NUM_OF_TABLES]
        self._min_threshold = config_params[Config.MIN_THRESHOLD]
        self._max_threshold = config_params[Config.MAX_THRESHOLD]
        self._log_save = config_params[Config.LOG_SAVE]
        self._log_ignore_dock = config_params[Config.LOG_IGNORE_DOCK]
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
        if self._root:
            self._set_config()

    def add_root(self, root):
        self._root = root
        self._set_config()


settings = Settings()
