import threading
from tkinter import ttk
from .constants import *


def _clamp_setting(key, value):
    if value is None:
        return DEFAULT_SETTINGS[key]
    min_val, max_val = RANGE_OF_SETTINGS[key]
    return max(min(int(value), max_val), min_val)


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
        self._dock_time = None
        self._log_save = None
        self._log_ignore_dock = None
        self._max_miss_threshold = None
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
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as my_file:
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

    def set_text_size(self, new_text_size):
        if new_text_size is None:
            return
        self._text_size = _clamp_setting(Config.TEXT_SIZE, new_text_size)
        if self._root:
            self._set_config()

    def set_settings(self, new_settings):
        self.config_params = new_settings
        try:
            with open(SETTINGS_FILE, 'w+', encoding='utf-8') as my_file:
                text = '\n'.join([f'{key}={value}' for key, value in self.config_params.items()])
                my_file.write(text)
        except OSError:
            pass

    def reset_settings(self):
        self.set_settings(dict(DEFAULT_SETTINGS))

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
        return self._dock_time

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
                Config.DOCK_TIME: self.dock_time,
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
        self._dock_time = _clamp_setting(Config.DOCK_TIME, config_params.get(Config.DOCK_TIME))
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
