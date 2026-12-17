from basic import *


class Config(BaseEnum):
    TEXT_SIZE = 'text size'
    SLEEP_TIMER = 'ping sleep timer (ms)'
    TIMEOUT = 'ping timeout (ms)'
    BUFFER_SIZE = 'ping buffer size (bytes)'
    TTL = 'ping ttl'
    STATISTICS_CAPACITY = 'statistics capacity (packets)'
    NUM_OF_TABLES = 'number of tables'
    MIN_THRESHOLD = 'min threshold (ms)'
    MAX_THRESHOLD = 'max threshold (ms)'
    LOG_SAVE = 'save log (hours)'
    MAX_MISS_THRESHOLD = 'max miss threshold'


class Default(BaseEnum):
    STATISTICS_CAPACITY = 100
    TEXT_SIZE = 12
    PING_SLEEP_TIMER = 1000
    PING_TIMEOUT = 4000
    PING_BUFFER_SIZE = 32
    PING_TTL = 128
    NUM_OF_TABLES = 1
    MIN_THRESHOLD = 400
    MAX_THRESHOLD = 1000
    LOG_SAVE = 72
    MAX_MISS_THRESHOLD = 2


class RangeOf(BaseEnum):
    STATISTICS_CAPACITY = (1, 500)
    TEXT_SIZE = (1, 40)
    PING_SLEEP_TIMER = (500, 10000)
    PING_TIMEOUT = (500, 10000)
    PING_BUFFER_SIZE = (32, 65500)
    PING_TTL = (1, 255)
    NUM_OF_TABLES = (1, 5)
    MIN_THRESHOLD = (0, 1000)
    MAX_THRESHOLD = (0, 2500)
    LOG_SAVE = (0, 168)
    MAX_MISS_THRESHOLD = (0, 10)


DEFAULT_SETTINGS = {Config.TEXT_SIZE: Default.TEXT_SIZE,
                    Config.SLEEP_TIMER: Default.PING_SLEEP_TIMER,
                    Config.TIMEOUT: Default.PING_TIMEOUT,
                    Config.BUFFER_SIZE: Default.PING_BUFFER_SIZE,
                    Config.TTL: Default.PING_TTL,
                    Config.STATISTICS_CAPACITY: Default.STATISTICS_CAPACITY,
                    Config.NUM_OF_TABLES: Default.NUM_OF_TABLES,
<<<<<<< HEAD
=======
                    Config.MIN_THRESHOLD: Default.MIN_THRESHOLD,
                    Config.MAX_THRESHOLD: Default.MAX_THRESHOLD,
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
                    Config.LOG_SAVE: Default.LOG_SAVE,
                    Config.MAX_MISS_THRESHOLD: Default.MAX_MISS_THRESHOLD}

RANGE_OF_SETTINGS = {Config.TEXT_SIZE: RangeOf.TEXT_SIZE,
                     Config.SLEEP_TIMER: RangeOf.PING_SLEEP_TIMER,
                     Config.TIMEOUT: RangeOf.PING_TIMEOUT,
                     Config.BUFFER_SIZE: RangeOf.PING_BUFFER_SIZE,
                     Config.TTL: RangeOf.PING_TTL,
                     Config.STATISTICS_CAPACITY: RangeOf.STATISTICS_CAPACITY,
                     Config.NUM_OF_TABLES: RangeOf.NUM_OF_TABLES,
<<<<<<< HEAD
=======
                     Config.MIN_THRESHOLD: RangeOf.MIN_THRESHOLD,
                     Config.MAX_THRESHOLD: RangeOf.MAX_THRESHOLD,
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
                     Config.LOG_SAVE: RangeOf.LOG_SAVE,
                     Config.MAX_MISS_THRESHOLD: RangeOf.MAX_MISS_THRESHOLD}

COLOR_THRESHOLDS_KEY = 'color thresholds'
COLOR_THRESHOLD_RANGE = (0, 10000)
DEFAULT_COLOR_THRESHOLDS = (
    (Color.YELLOW, 0, HEX_TO_HEBREW_COLOR_NAME[Color.YELLOW]),
    (Color.GREEN, Default.DOCK_TIME, HEX_TO_HEBREW_COLOR_NAME[Color.GREEN]),
)

PNGR_SETTINGS_SECTION = '[settings]'
PNGR_HOSTS_SECTION = '[hosts]'
TEXT_HEAD_RATIO = 1
DEF_TEXT_FONT = 'Helvetica'
