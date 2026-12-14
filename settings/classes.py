import threading
from tkinter import ttk
from .constants import *


def _clamp_setting(key, value):
    if value is None:
        return DEFAULT_SETTINGS[key]
    min_val, max_val = RANGE_OF_SETTINGS[key]
    return max(min(int(value), max_val), min_val)


def _sanitize_color_thresholds(thresholds) -> Tuple[Tuple[str, int], ...]:
    min_t, max_t = COLOR_THRESHOLD_RANGE
    by_thresh = {}
    for item in thresholds:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            continue
        raw_color, raw_thresh = item
        norm_color = normalize_color(str(raw_color))
        if norm_color is None or norm_color in (Color.RED, Color.GRAY):
            continue
        try:
            thresh = max(min(int(raw_thresh), max_t), min_t)
        except (TypeError, ValueError):
            continue
        by_thresh[thresh] = norm_color
    if not by_thresh:
        return DEFAULT_COLOR_THRESHOLDS
    return tuple((color_hex, thresh) for thresh, color_hex in sorted(by_thresh.items()))


def _parse_color_thresholds(raw_value: str) -> Tuple[Tuple[str, int], ...]:
    pairs = []
    for entry in raw_value.split(','):
        entry = entry.strip()
        if not entry or ':' not in entry:
            continue
        color_part, thresh_part = entry.rsplit(':', 1)
        pairs.append((color_part.strip(), thresh_part.strip()))
    return _sanitize_color_thresholds(pairs)


def _format_color_thresholds(thresholds) -> str:
    return ','.join(f'{color_hex}:{thresh}' for color_hex, thresh in thresholds)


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
        self._log_save = None
        self._log_ignore_dock = None
        self._max_miss_threshold = None
        self._color_thresholds: Tuple[Tuple[str, int], ...] = self._read_color_thresholds_file()
        self.config_params = self._read_settings_file()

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
    def _read_settings_file():
        items = dict(DEFAULT_SETTINGS)
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8-sig') as my_file:
                for raw_line in my_file:
                    line = raw_line.strip()
                    if not line or '=' not in line:
                        continue
                    key, value = line.split('=', 1)
                    key = key.strip()
                    if key not in RANGE_OF_SETTINGS:
                        continue
                    try:
                        parsed = int(value.strip())
                    except ValueError:
                        continue
                    items[key] = _clamp_setting(key, parsed)
        except OSError:
            return dict(DEFAULT_SETTINGS)
        return items

    @staticmethod
    def _read_color_thresholds_file() -> Tuple[Tuple[str, int], ...]:
        legacy_dock = None
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8-sig') as my_file:
                for raw_line in my_file:
                    line = raw_line.strip()
                    if not line or '=' not in line:
                        continue
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    if key == COLOR_THRESHOLDS_KEY:
                        return _parse_color_thresholds(value)
                    if key == Config.DOCK_TIME:
                        try:
                            min_t, max_t = COLOR_THRESHOLD_RANGE
                            legacy_dock = max(min(int(value), max_t), min_t)
                        except ValueError:
                            pass
        except OSError:
            return DEFAULT_COLOR_THRESHOLDS
        if legacy_dock is not None:
            if legacy_dock > 0:
                return ((Color.YELLOW, 0), (Color.GREEN, legacy_dock))
            return ((Color.GREEN, 0),)
        return DEFAULT_COLOR_THRESHOLDS

    def set_text_size(self, new_text_size):
        if new_text_size is None:
            return
        self._text_size = _clamp_setting(Config.TEXT_SIZE, new_text_size)
        if self._root:
            self._set_config()

    def set_settings(self, new_settings, color_thresholds=None):
        self.config_params = new_settings
        if color_thresholds is not None:
            self.color_thresholds = color_thresholds
        try:
            with open(SETTINGS_FILE, 'w+', encoding='utf-8') as my_file:
                lines = [f'{key}={value}' for key, value in self.config_params.items()]
                lines.append(f'{COLOR_THRESHOLDS_KEY}={_format_color_thresholds(self._color_thresholds)}')
                my_file.write('\n'.join(lines))
        except OSError:
            pass

    def reset_settings(self):
        self.set_settings(dict(DEFAULT_SETTINGS), color_thresholds=DEFAULT_COLOR_THRESHOLDS)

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
    def dock_time(self):
        for color_hex, min_thresh in self._color_thresholds:
            if color_hex == Color.GREEN:
                return min_thresh
        return Default.DOCK_TIME

    @property
    def color_thresholds(self) -> List[Tuple[str, int]]:
        return list(self._color_thresholds)

    @color_thresholds.setter
    def color_thresholds(self, value):
        self._color_thresholds = _sanitize_color_thresholds(value)

    def get_color_for_rtt(self, rtt) -> str:
        if rtt is None:
            return Color.RED
        thresholds = self._color_thresholds
        if not thresholds:
            return Color.GREEN
        assigned = thresholds[0][0]
        for color_hex, min_thresh in thresholds:
            if rtt >= min_thresh:
                assigned = color_hex
            else:
                break
        return assigned

    @property
    def log_save(self):
        return self._log_save

    @property
    def log_ignore_dock(self):
        return self._log_ignore_dock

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
                Config.LOG_SAVE: self._log_save,
                Config.LOG_IGNORE_DOCK: self._log_ignore_dock,
                Config.MAX_MISS_THRESHOLD: self.max_miss_threshold}

    @config_params.setter
    def config_params(self, config_params):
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
        self._log_ignore_dock = _clamp_setting(Config.LOG_IGNORE_DOCK, config_params.get(Config.LOG_IGNORE_DOCK))
        self._max_miss_threshold = _clamp_setting(
            Config.MAX_MISS_THRESHOLD, config_params.get(Config.MAX_MISS_THRESHOLD)
        )
        self._table_adder %= self._num_of_tables
        if self._root:
            self._set_config()

    def add_root(self, root):
        self._root = root
        self._set_config()


settings = Settings()
