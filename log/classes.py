from .constants import *
from settings import *
import datetime
import os
import re
import tempfile
import threading


LOG_LINE_PATTERN = re.compile(r'^(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}) - (.*?) - (.*)$')


class LogFile:
    def __init__(self, file_name=LOG_FILE):
        self._file_name = file_name
        self._lock = threading.RLock()
        self._changed = False
        self._times: List[datetime.datetime] = []
        self._lines: List[Tuple[str, str]] = []
        self._read_log()
        self._start = None
        self._get_start_from_log()
        self.add('מערכת', 'מתחיל')

    @property
    def changed(self):
        with self._lock:
            value = self._changed
            self._changed = False
            return value

    @property
    def hostnames(self):
        with self._lock:
            return sorted({sub.strip() for sub, _ in self._lines})

    @property
    def start_pos(self):
        with self._lock:
            return dict(self._start) if self._start else {}

    def add(self, subject, content):
        with self._lock:
            self._times.append(datetime.datetime.now())
            self._lines.append((subject.ljust(MAX_SUBJECT_LENGTH), content))
            self._changed = True
        return self

    def update(self):
        data = None
        with self._lock:
            current_time = datetime.datetime.now()
            while self._times and (current_time - self._times[0]).total_seconds() / 3600 > settings.log_save:
                self._times.pop(0)
                self._lines.pop(0)
                self._changed = True
            if self._changed:
                data = self.get_string().encode('utf-8')
                self._changed = False

        if data is not None:
            target_dir = os.path.dirname(os.path.abspath(self._file_name)) or '.'
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(mode='wb', dir=target_dir, delete=False) as tmp_file:
                    tmp_path = tmp_file.name
                    tmp_file.write(data)
                os.replace(tmp_path, self._file_name)
                tmp_path = None
            except OSError:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                with self._lock:
                    self._changed = True

    def _read_log(self):
        with self._lock:
            if os.path.exists(self._file_name):
                try:
                    with open(self._file_name, 'rb') as log_file:
                        content = log_file.read().decode('utf-8', errors='replace')
                except OSError:
                    return
                for raw_line in content.splitlines():
                    match = LOG_LINE_PATTERN.match(raw_line)
                    if not match:
                        continue
                    line_time_str, line_subject, line_content = match.group(1), match.group(2), match.group(3)
                    try:
                        line_time = datetime.datetime.strptime(line_time_str, '%d.%m.%Y %H:%M:%S')
                    except ValueError:
                        continue
                    self._times.append(line_time)
                    self._lines.append((line_subject, line_content))
            else:
                try:
                    with open(self._file_name, 'w', encoding='utf-8'):
                        pass
                except OSError:
                    pass

    def get_string(self):
        with self._lock:
            parts = []
            for t, (sub, con) in zip(self._times, self._lines):
                parts.append(f'{t.strftime("%d.%m.%Y %H:%M:%S")} - {sub} - {con}\n')
            return ''.join(parts)

    def get_string_rtl(self):
        with self._lock:
            parts = []
            for t, (sub, con) in zip(self._times, self._lines):
                parts.append(f'זמן: {t.strftime("%d.%m.%Y %H:%M:%S")} - {sub} - {con}\n')
            return hebrew_reshaper(''.join(parts))

    def get_filtered_lines_rtl(self, allowed_hostnames):
        with self._lock:
            filtered = []
            for t, (sub, con) in zip(self._times, self._lines):
                if sub.strip() in allowed_hostnames:
                    line = f'זמן: {t.strftime("%d.%m.%Y %H:%M:%S")} - {sub} - {con}'
                    filtered.append(hebrew_reshaper(line) + '\n')
            return filtered

    def _get_start_from_log(self):
        with self._lock:
            log_content = {}
            for line_time, (sub, value) in zip(self._times, self._lines):
                name = sub.strip()
                if value in [LOG_MODE_R2G, LOG_MODE_Y2G, LOG_MODE_G2R, LOG_MODE_G2Y]:
                    log_content[name] = (line_time, value)
            self._start = log_content


log = LogFile()
