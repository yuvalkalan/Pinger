from collections import deque
from .constants import *
from settings import *
import datetime
import os
import re
import tempfile
import threading
import time


LOG_LINE_PATTERN = re.compile(r'^(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}) - (.*?) - (.*)$')
COMPACTION_INTERVAL_SEC = 30.0


class _LogEntry:
    __slots__ = ('seq', 'time', 'time_str', 'subject', 'subject_stripped', 'content', '_rtl_line')

    def __init__(self, seq: int, line_time: datetime.datetime, time_str: str, subject: str, content: str):
        self.seq = seq
        self.time = line_time
        self.time_str = time_str
        self.subject = subject
        self.subject_stripped = subject.strip()
        self.content = content
        self._rtl_line: Optional[str] = None

    @property
    def raw_line(self) -> str:
        return f'{self.time_str} - {self.subject} - {self.content}\n'

    @property
    def rtl_line(self) -> str:
        if self._rtl_line is None:
            self._rtl_line = hebrew_reshaper(f'זמן: {self.time_str} - {self.subject} - {self.content}') + '\n'
        return self._rtl_line


class LogFile:
    def __init__(self, file_name: Optional[str] = None):
        self._file_name: Optional[str] = file_name or None
        self._lock = threading.RLock()
        self._io_lock = threading.Lock()
        self._changed = False
        self._entries: deque[_LogEntry] = deque()
        self._next_seq: int = 1
        self._hostname_counts: Dict[str, int] = {}
        self._sorted_hostnames: Optional[List[str]] = None
        self._hostnames_version: int = 0
        self._append_version: int = 0
        self._reset_version: int = 0
        self._start = {}

        self._flushed_seq: int = 0
        self._dirty_disk: bool = False
        self._needs_full_rewrite: bool = True
        self._force_initial_rewrite: bool = True
        self._last_full_rewrite_mono: float = 0.0
        self._write_event = threading.Event()
        self._writer_thread: Optional[threading.Thread] = None

        if self._file_name:
            self._read_log(create_if_missing=True)
            self._get_start_from_log()
        self.add('מערכת', 'מתחיל')

    def _clear_entries_locked(self) -> None:
        self._entries.clear()
        self._hostname_counts.clear()
        self._sorted_hostnames = None
        self._hostnames_version += 1
        self._reset_version += 1
        self._flushed_seq = 0
        self._needs_full_rewrite = True
        self._force_initial_rewrite = True

    def _append_entry_locked(
        self, line_time: datetime.datetime, time_str: str, subject: str, content: str
    ) -> _LogEntry:
        entry = _LogEntry(self._next_seq, line_time, time_str, subject, content)
        self._next_seq += 1
        self._entries.append(entry)
        key = entry.subject_stripped
        new_count = self._hostname_counts.get(key, 0) + 1
        self._hostname_counts[key] = new_count
        if new_count == 1:
            self._sorted_hostnames = None
            self._hostnames_version += 1
        self._append_version += 1
        return entry

    def _prune_expired_locked(self) -> bool:
        if not self._entries:
            return False
        cutoff = datetime.datetime.now() - datetime.timedelta(hours=settings.log_save)
        pruned = False
        while self._entries and self._entries[0].time < cutoff:
            old = self._entries.popleft()
            key = old.subject_stripped
            rem = self._hostname_counts.get(key, 0) - 1
            if rem <= 0:
                self._hostname_counts.pop(key, None)
                self._sorted_hostnames = None
                self._hostnames_version += 1
            else:
                self._hostname_counts[key] = rem
            pruned = True
        if pruned:
            self._reset_version += 1
            self._changed = True
            self._dirty_disk = True
            self._needs_full_rewrite = True
        return pruned

    @property
    def file_name(self) -> Optional[str]:
        with self._lock:
            return self._file_name

    @property
    def changed(self):
        with self._lock:
            value = self._changed
            self._changed = False
            return value

    @property
    def hostnames(self) -> List[str]:
        with self._lock:
            if self._sorted_hostnames is None:
                self._sorted_hostnames = sorted(self._hostname_counts.keys())
            return list(self._sorted_hostnames)

    @property
    def hostnames_version(self) -> int:
        with self._lock:
            return self._hostnames_version

    @property
    def start_pos(self):
        with self._lock:
            return dict(self._start) if self._start else {}

    def get_start_entry(self, hostname: str):
        with self._lock:
            return self._start.get(hostname)

    def set_file(self, new_file_name: Optional[str], preserve_unattached: bool = False):
        target = new_file_name or None
        with self._lock:
            old_file = self._file_name
        if old_file and (not target or os.path.abspath(old_file) != os.path.abspath(target)):
            self.update()

        with self._lock:
            if self._file_name and target and os.path.abspath(self._file_name) == os.path.abspath(target):
                pass
            elif target is None:
                self._file_name = None
                self._clear_entries_locked()
                self._start = {}
                self._changed = False
                self._dirty_disk = False
                self.add('מערכת', 'מתחיל')
                return
            elif preserve_unattached and self._file_name is None:
                session_entries = [(e.time, e.time_str, e.subject, e.content) for e in self._entries]
                self._file_name = target
                self._clear_entries_locked()
                self._read_log(create_if_missing=False)
                for l_time, l_str, sub, con in session_entries:
                    self._append_entry_locked(l_time, l_str, sub, con)
                self._get_start_from_log()
                self._changed = True
                self._dirty_disk = True
            else:
                self._file_name = target
                self._clear_entries_locked()
                self._read_log(create_if_missing=False)
                self._get_start_from_log()
                self.add('מערכת', 'מתחיל')
        self.update()

    def add(self, subject, content):
        now = datetime.datetime.now()
        time_str = now.strftime('%d.%m.%Y %H:%M:%S')
        padded_subject = subject.ljust(MAX_SUBJECT_LENGTH)
        with self._lock:
            self._append_entry_locked(now, time_str, padded_subject, content)
            self._changed = True
            self._dirty_disk = True
        return self

    def schedule_update(self) -> None:
        with self._lock:
            self._prune_expired_locked()
            if not self._file_name or not self._dirty_disk:
                return
            newest_seq = self._entries[-1].seq if self._entries else 0
            has_unflushed = newest_seq > self._flushed_seq
            compact_ready = self._force_initial_rewrite or (
                self._needs_full_rewrite and (time.monotonic() - self._last_full_rewrite_mono >= COMPACTION_INTERVAL_SEC)
            )
            if not has_unflushed and not compact_ready:
                return
            if self._writer_thread is None or not self._writer_thread.is_alive():
                self._writer_thread = threading.Thread(target=self._writer_loop, daemon=True)
                self._writer_thread.start()
        self._write_event.set()

    def _writer_loop(self) -> None:
        while True:
            self._write_event.wait()
            self._write_event.clear()
            self._flush_to_disk(force_compact=False)

    def _flush_to_disk(self, force_compact: bool = False) -> None:
        with self._io_lock:
            data = None
            append_bytes = None
            file_name = None
            do_full = False
            target_seq = 0

            with self._lock:
                self._prune_expired_locked()
                if not self._file_name or not self._dirty_disk:
                    return
                file_name = self._file_name
                newest_seq = self._entries[-1].seq if self._entries else 0
                has_unflushed = newest_seq > self._flushed_seq
                now_mono = time.monotonic()
                do_full = (
                    force_compact
                    or self._force_initial_rewrite
                    or not os.path.exists(file_name)
                    or (self._needs_full_rewrite and (now_mono - self._last_full_rewrite_mono >= COMPACTION_INTERVAL_SEC))
                )
                if do_full:
                    data = ''.join(e.raw_line for e in self._entries).encode('utf-8')
                    target_seq = newest_seq
                else:
                    if not has_unflushed:
                        return
                    tail = []
                    for entry in reversed(self._entries):
                        if entry.seq <= self._flushed_seq:
                            break
                        tail.append(entry.raw_line)
                    tail.reverse()
                    append_bytes = ''.join(tail).encode('utf-8')
                    target_seq = newest_seq

            tmp_path = None
            try:
                if do_full:
                    target_dir = os.path.dirname(os.path.abspath(file_name)) or '.'
                    with tempfile.NamedTemporaryFile(mode='wb', dir=target_dir, delete=False) as tmp_file:
                        tmp_path = tmp_file.name
                        tmp_file.write(data)
                    os.replace(tmp_path, file_name)
                    tmp_path = None
                else:
                    with open(file_name, 'ab') as log_file:
                        log_file.write(append_bytes)

                with self._lock:
                    if self._file_name == file_name:
                        if target_seq > self._flushed_seq:
                            self._flushed_seq = target_seq
                        if do_full:
                            self._needs_full_rewrite = False
                            self._force_initial_rewrite = False
                            self._last_full_rewrite_mono = time.monotonic()
                        newest_now = self._entries[-1].seq if self._entries else 0
                        has_more = newest_now > self._flushed_seq
                        self._dirty_disk = has_more or self._needs_full_rewrite or self._force_initial_rewrite
                        if not has_more:
                            self._changed = False
            except OSError:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                with self._lock:
                    if self._file_name == file_name:
                        self._changed = True
                        self._dirty_disk = True
                        self._needs_full_rewrite = True
                        self._force_initial_rewrite = True

    def update(self):
        self._flush_to_disk(force_compact=True)

    def _read_log(self, create_if_missing=True):
        with self._lock:
            if not self._file_name:
                return
            if os.path.exists(self._file_name):
                try:
                    with open(self._file_name, 'rb') as log_file:
                        content = log_file.read().decode('utf-8-sig', errors='replace')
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
                    self._append_entry_locked(line_time, line_time_str, line_subject, line_content)
            elif create_if_missing:
                try:
                    with open(self._file_name, 'w', encoding='utf-8'):
                        pass
                except OSError:
                    pass

    def get_string(self):
        with self._lock:
            return ''.join(e.raw_line for e in self._entries)

    def get_string_rtl(self):
        with self._lock:
            return hebrew_reshaper(''.join(f'זמן: {e.raw_line}' for e in self._entries))

    def get_filtered_lines_rtl(self, allowed_hostnames):
        with self._lock:
            return [e.rtl_line for e in self._entries if e.subject_stripped in allowed_hostnames]

    def get_ui_delta(
        self, allowed_hostnames, last_reset_version: int, last_seq: int
    ) -> Tuple[bool, int, int, List[str]]:
        with self._lock:
            newest_seq = self._entries[-1].seq if self._entries else 0
            if last_reset_version == self._reset_version:
                if newest_seq == last_seq:
                    return True, self._reset_version, newest_seq, []
                delta = []
                for entry in reversed(self._entries):
                    if entry.seq <= last_seq:
                        break
                    if entry.subject_stripped in allowed_hostnames:
                        delta.append(entry.rtl_line)
                delta.reverse()
                return True, self._reset_version, newest_seq, delta
            full_lines = [e.rtl_line for e in self._entries if e.subject_stripped in allowed_hostnames]
            return False, self._reset_version, newest_seq, full_lines

    def _get_start_from_log(self):
        with self._lock:
            log_content = {}
            for entry in self._entries:
                if is_online_log_entry(entry.content) is not None:
                    log_content[entry.subject_stripped] = (entry.time, entry.content)
            self._start = log_content


log = LogFile()
