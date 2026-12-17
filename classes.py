from collections import deque
import ipaddress
import os
import threading
import time
from tkinter import colorchooser, filedialog as fd, messagebox as msgbox, ttk
from font import *
from ping import PingMultiplexer, PingSocket

MAX_HOST_WINDOW_LINES = 1000


TABLE_COLORS = [Color.RED, Color.YELLOW, Color.GREEN, Color.ORANGE, Color.GRAY]
TABLE_HEADERS = ['(%) סטטיסטיקה', 'סטטוס', 'כתובת היעד', 'שם היעד']


class PingTable(Table):
    def __init__(self, master: tk.PanedWindow, pos, tables, table_index):
<<<<<<< HEAD
        super(PingTable, self).__init__(master, ('(%) סטטיסטיקה', 'סטטוס', 'כתובת היעד', 'שם היעד'), pos)
        self._alive = True
=======
        super(PingTable, self).__init__(master, TABLE_HEADERS, pos)
        self._master.after(0, self._check_pingers)
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
        self._tables: List[PingTable] = tables
        self._table_index = table_index
        self._ping_threads: List[threading.Thread] = []
        self._item_indexes: Dict[str, PingTableLine] = {}
        self._dirty_lock = threading.Lock()
        self._dirty_lines: Set[PingTableLine] = set()
        self._window_dirty_lines: Set[PingTableLine] = set()

<<<<<<< HEAD
        self._configured_tags = set()
        for base_color in (Color.GREEN, Color.YELLOW, Color.RED, Color.GRAY):
            self._ensure_color_tag(base_color)
=======
        for color in TABLE_COLORS:
            self._tree.tag_configure(color, background=color)
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
        self._tree.bind('<Double-Button-1>', self._open_sub_window)
        self._tree.bind('<KeyPress>', self._check_keypress)

        self._menu.add_command(label='pause/resume', command=self._pause_cmd)
        self._menu.add_command(label='edit', command=self._edit_cmd)
        self._menu.add_command(label='move table', command=self._move_table_cmd)
        self._after_id = self._master.after(0, self._check_pingers)

    def mark_line_dirty(self, line: 'PingTableLine') -> None:
        if not self._alive:
            return
        with self._dirty_lock:
            self._dirty_lines.add(line)

    def mark_window_dirty(self, line: 'PingTableLine') -> None:
        if not self._alive:
            return
        with self._dirty_lock:
            self._window_dirty_lines.add(line)

    def _popup_menu(self, event):
        clicked = self._tree.identify_row(event.y)
        if clicked and clicked not in self.selection:
            self._tree.selection_set((clicked,))
        iids = self.selection
        if not self.children or not iids:
            return
        self._menu.entryconfig('edit', state='disable' if len(iids) != 1 else 'normal')
        self._menu.entryconfig('move table', state='disable' if len(self._tables) <= 1 else 'normal')
        super(PingTable, self)._popup_menu(event)

    def _pause_cmd(self):
        paused_now = []
        resumed_now = []
        for iid in self.selection:
            line = self._item_indexes.get(iid)
            if line is None:
                continue
            new_state = not line.pause
            if line.set_pause_local(new_state):
                if new_state:
                    paused_now.append(line)
                else:
                    resumed_now.append(line)
        if paused_now:
            ping_multiplexer.set_paused_many(paused_now, True)
        if resumed_now:
            ping_multiplexer.set_paused_many(resumed_now, False)

    def _mark_changed(self):
        self._have_changed = True

    def _edit_cmd(self):
        if len(self.selection) == 1 and self.selection[0] in self._item_indexes:
            EditRow(self._master, self._item_indexes[self.selection[0]], on_save=self._mark_changed)

    def _move_table_cmd(self):
        if len(self._tables) <= 1 or not self.selection:
            return
        target_table = self._tables[(self._table_index + 1) % len(self._tables)]
        entries = [
            (self._item_indexes[item].host_name, self._item_indexes[item].ip_address)
            for item in self.selection
            if item in self._item_indexes
        ]
        if entries:
            target_table.add_many(entries)
        self._remove_cmd()

    def _remove_cmd(self):
        selection = self.selection
        if not selection:
            return
        existing_iids = [iid for iid in selection if self._tree.exists(iid)]
        if existing_iids:
            self._tree.delete(*existing_iids)
        removed_lines = []
        for iid in selection:
            line = self._item_indexes.pop(iid, None)
            if line is not None:
                line.close_window()
                line.kill()
                removed_lines.append(line)
        if removed_lines:
            with self._dirty_lock:
                self._dirty_lines.difference_update(removed_lines)
                self._window_dirty_lines.difference_update(removed_lines)
            ping_multiplexer.unregister_many(removed_lines)
        self._ping_threads = [t for t in self._ping_threads if t.is_alive()]
        self._have_changed = True

    def _switch_pos(self, first, second):
        super(PingTable, self)._switch_pos(first, second)
        first_row, second_row = self._item_indexes[first], self._item_indexes[second]
        first_row.iid, second_row.iid = second_row.iid, first_row.iid
        self._item_indexes[first], self._item_indexes[second] = second_row, first_row
        first_row._last_rendered = None
        second_row._last_rendered = None
        self.mark_line_dirty(first_row)
        self.mark_line_dirty(second_row)

    def _open_sub_window(self, event: tk.Event):
        pressed_keys = check_keyboard(event)
        if not pressed_keys[Modifiers.CTRL]:
            iids = self.selection
            if len(iids) == 1 and iids[0] in self._item_indexes:
                line = self._item_indexes[iids[0]]
                line.create_window()

    def _check_keypress(self, event: tk.Event):
        pressed_keys = check_keyboard(event)
        key_code = event.keycode
        if key_code == Keycodes.A and pressed_keys[Modifiers.CTRL]:
            self._tree.selection_set(self.children)
            return 'break'
        if key_code == Keycodes.ESCAPE:
            self._tree.selection_set([])
            return 'break'
        if key_code == Keycodes.DELETE:
            self._remove_cmd()
            return 'break'
        if key_code in (Keycodes.UP, Keycodes.DOWN):
            children = self.children
            if not children:
                return 'break'
            selection = [item for item in self.selection]
            if selection:
                if pressed_keys[Modifiers.SHIFT]:
                    if key_code == Keycodes.UP and children[0] not in selection:
                        self._forward_cmd()
                    elif key_code == Keycodes.DOWN and children[-1] not in selection:
                        self._backward_cmd()
                else:
                    top_most = selection[0]
                    try:
                        idx = children.index(top_most)
                    except ValueError:
                        return 'break'
                    direction = -1 if key_code == Keycodes.UP else 1
                    new_selection = children[(idx + direction) % len(children)]
                    self._tree.selection_set(new_selection)
                    self._tree.see(new_selection)
            return 'break'

    def add_many(self, entries: Iterable[Tuple[str, str]]) -> None:
        valid = [(name, ip) for name, ip in entries if name and ip]
        if not valid:
            return
        start_map = log.start_pos if len(valid) > 1 else None
        new_lines = []
        for name, ip in valid:
            if start_map is not None:
                start_entry = start_map.get(name)
            else:
                start_entry = log.get_start_entry(name)
            new_line = PingTableLine(
                self._master, self, name, ip, '', start_entry=start_entry, use_start_entry=True
            )
            _, init_color, reshaped_name, ip_val, init_status, init_stats = new_line.render_snapshot
            iid = super(PingTable, self).add([init_stats, init_status, ip_val, reshaped_name])
            new_line.iid = iid
            new_line._last_rendered = (init_color, reshaped_name, ip_val, init_status, init_stats)
            self._item_indexes[iid] = new_line
            new_lines.append(new_line)
        self._have_changed = True
        ping_multiplexer.register_many(new_lines, stagger=len(new_lines) > 1)

    def add(self, host_and_ip_address):
        self.add_many([host_and_ip_address])

    def join(self):
        for thread in list(self._ping_threads):
            thread.join()
        self._ping_threads.clear()

    def reset(self):
        lines = list(self._item_indexes.values())
        for line in lines:
            line.close_window()
            line.kill()
        if lines:
            ping_multiplexer.unregister_many(lines)
        with self._dirty_lock:
            self._dirty_lines.clear()
            self._window_dirty_lines.clear()
        children = self.children
        if children:
            self._tree.delete(*children)
        self._item_indexes = {}
        self._ping_threads = [t for t in self._ping_threads if t.is_alive()]

    def delete(self):
        self._alive = False
        if self._after_id is not None:
            try:
                self._master.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        self.reset()
        self.join()
        if not settings.running:
            ping_multiplexer.stop()
        super(PingTable, self).delete()

    def _ensure_color_tag(self, color):
        if color and color not in self._configured_tags:
            self._tree.tag_configure(color, background=color, foreground=text_fg_for_bg(color))
            self._configured_tags.add(color)

    def _submit_updates(self, line: 'PingTableLine'):
        iid, color, reshaped_name, ip, status, statistics = line.render_snapshot
        if self._item_indexes.get(iid) is not line:
            return
        render_state = (color, reshaped_name, ip, status, statistics)
        if render_state == line._last_rendered:
            return
        line._last_rendered = render_state
        if color:
            self._ensure_color_tag(color)
        tags = (color,) if color else ()
        self._tree.item(iid, values=(statistics, status, ip, reshaped_name), tags=tags)

    def _check_pingers(self):
        if not self._alive or not self._tree.winfo_exists():
            return
        log.schedule_update()
        with self._dirty_lock:
            if self._dirty_lines:
                dirty_lines = self._dirty_lines
                self._dirty_lines = set()
            else:
                dirty_lines = None
            if self._window_dirty_lines:
                window_lines = self._window_dirty_lines
                self._window_dirty_lines = set()
            else:
                window_lines = None
        if dirty_lines:
            for line in dirty_lines:
                self._submit_updates(line)
        if window_lines:
            for line in window_lines:
                line.add_data_to_window()
        self._after_id = self._master.after(min(settings.ping_sleep_timer, 200), self._check_pingers)

    @property
    def items(self):
        return [
            (self._item_indexes[iid].host_name, self._item_indexes[iid].ip_address)
            for iid in self.children
            if iid in self._item_indexes
        ]

    def move_table_cmd(self):
        self._tree.selection_set(self.children)
        self._move_table_cmd()


class Statistics:
    def __init__(self):
        self._capacity = settings.statistics_capacity
        self._values = deque(maxlen=self._capacity)
        self._running_sum = 0
        self._formatted = '???%'

    def __iadd__(self, other):
        value = 1 if other else 0
        if self._capacity_changed:
            self._values = deque(self._values, maxlen=self._capacity)
            self._running_sum = sum(self._values)
        elif len(self._values) == self._capacity and self._capacity > 0:
            self._running_sum -= self._values[0]
        self._values.append(value)
        self._running_sum += value
        if self._values:
            self._formatted = f'{round((self._running_sum / len(self._values)) * 100):03d}%'
        else:
            self._formatted = '???%'
        return self

    def __float__(self):
        if not self._values:
            return 0.0
        return round(self._running_sum / len(self._values), 2)

    @property
    def value(self):
        return self._formatted

    @property
    def _capacity_changed(self):
        value = self._capacity != settings.statistics_capacity
        self._capacity = settings.statistics_capacity
        return value


class ColorMaster:
    def __init__(self):
        self._current_color = None
        self._last_change_color = None
        self._last_change_name = None
        self._streak_color = None
        self._streak_count = 0

    def update(self, color, color_name=None):
        self._current_color = color
        if color == Color.GRAY or color is None:
            return None

        resolved_name = settings.get_color_name(color, fallback_name=color_name)
        if color == self._streak_color:
            self._streak_count += 1
        else:
            self._streak_color = color
            self._streak_count = 1

        required = settings.max_miss_threshold + 1
        log_line = None

        if self._last_change_color is None:
            if color != Color.RED:
                self._last_change_color = color
                self._last_change_name = resolved_name
            elif self._streak_count >= required:
                self._last_change_color = Color.RED
                self._last_change_name = RED_COLOR_NAME
        elif self._last_change_color == Color.RED:
            if color != Color.RED:
                log_line = get_log_transition(
                    Color.RED,
                    color,
                    from_name=RED_COLOR_NAME,
                    to_name=resolved_name,
                )
                self._last_change_color = color
                self._last_change_name = resolved_name
        elif color == self._last_change_color:
            self._last_change_name = resolved_name
        elif self._streak_count >= required:
            log_line = get_log_transition(
                self._last_change_color,
                color,
                from_name=self._last_change_name,
                to_name=resolved_name,
            )
            self._last_change_color = color
            self._last_change_name = resolved_name

        return log_line

    @property
    def color(self):
        return self._current_color

    @property
    def last_change_color(self):
        return self._last_change_color


class PingTableLine:
    def __init__(self, root, table, host_name, ip_address, iid, start_entry=None, use_start_entry=False):
        self._root = root
        self._table = table
        self._host_name = host_name
        self._reshaped_host_name = hebrew_reshaper(host_name)
        self._ip_address = ip_address
        self._iid = iid
        self._lock = threading.RLock()
        self._wake_event = threading.Event()

        self._my_window: Optional[tk.Toplevel] = None
        self._text: Optional[tk.Text] = None
        self._vsb = None
        self._check_btn_v = None
        self._check_button = None
        self._data = deque(maxlen=MAX_HOST_WINDOW_LINES)
        self._configured_text_tags = set()
        self._last_rendered = None

        self._color = ColorMaster()
        self._statistics = Statistics()
        self._status = Status.CALCULATING
        self._last_status_change = None
        self._formatted_status_time: Optional[str] = None
        self._is_alive = True
        self._pause = False
        self._read_start_pos(start_entry=start_entry, use_start_entry=use_start_entry)

    @property
    def _have_window(self):
        with self._lock:
            return self._my_window is not None

    @property
    def has_window(self) -> bool:
        return self._my_window is not None

    @property
    def _have_data(self):
        with self._lock:
            return bool(self._data)

    @property
    def host_name(self):
        with self._lock:
            return self._host_name

    @host_name.setter
    def host_name(self, value):
        reshaped = hebrew_reshaper(value)
        with self._lock:
            self._host_name = value
            self._reshaped_host_name = reshaped
            win = self._my_window
            ip = self._ip_address
        if win is not None and win.winfo_exists():
            win.title(f'({ip}) {reshaped}')
        self._table.mark_line_dirty(self)

    @property
    def ip_address(self):
        with self._lock:
            return self._ip_address

    @ip_address.setter
    def ip_address(self, value):
        with self._lock:
            if value == self._ip_address:
                return
            self._ip_address = value
            self._color = ColorMaster()
            self._statistics = Statistics()
            self._status = Status.CALCULATING
            self._last_status_change = None
            self._formatted_status_time = None
            win = self._my_window
            host = self._reshaped_host_name
        if win is not None and win.winfo_exists():
            win.title(f'({value}) {host}')
        self._table.mark_line_dirty(self)
        ping_multiplexer.reschedule(self)

    def _status_str_locked(self) -> str:
        if self._pause:
            return Status.PAUSED
        if self._status == Status.CALCULATING:
            return Status.CALCULATING
        if not self._formatted_status_time:
            return '--.-- --:--'
        return self._formatted_status_time

    @property
    def status(self):
        with self._lock:
            return self._status_str_locked()

    @status.setter
    def status(self, status):
        with self._lock:
            if not self._last_status_change and status == Status.OFFLINE:
                self._status = Status.OFFLINE
                return
            if self._status != status:
                self._status = status
                now = datetime.datetime.now()
                self._last_status_change = now
                self._formatted_status_time = now.strftime('%d.%m %H:%M')

    @property
    def statistics(self):
        with self._lock:
            return self._statistics.value

    @property
    def is_alive(self):
        with self._lock:
            return self._is_alive

    @property
    def values(self):
        with self._lock:
            return (
                self._iid,
                self._color.color,
                self._host_name,
                self._ip_address,
                self._status_str_locked(),
                self._statistics.value,
            )

    @property
    def render_snapshot(self):
        with self._lock:
            return (
                self._iid,
                self._color.color,
                self._reshaped_host_name,
                self._ip_address,
                self._status_str_locked(),
                self._statistics.value,
            )

    @property
    def pause(self):
        with self._lock:
            return self._pause

    def set_pause_local(self, pause: bool) -> bool:
        target_state = bool(pause)
        with self._lock:
            if self._pause == target_state:
                return False
            self._pause = target_state
        if target_state:
            self.update_line(Color.GRAY)
        else:
            self._table.mark_line_dirty(self)
        self._wake_event.set()
        return True

    @pause.setter
    def pause(self, pause):
        if self.set_pause_local(pause):
            ping_multiplexer.set_paused(self, bool(pause))

    @property
    def iid(self):
        with self._lock:
            return self._iid

    @iid.setter
    def iid(self, iid):
        with self._lock:
            self._iid = iid

    def wait_interruptible(self, seconds):
        deadline = time.monotonic() + max(0.0, seconds)
        while settings.running and self.is_alive:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if self._wake_event.wait(min(0.05, remaining)):
                self._wake_event.clear()
                break

    def add_data(self, data, color):
        notify = False
        with self._lock:
            if self._my_window is not None:
                self._data.append((data, color))
                notify = True
        if notify:
            self._table.mark_window_dirty(self)

<<<<<<< HEAD
    def update_line(self, color, color_name=None):
        with self._lock:
            if not self._is_alive:
                return
            log_mode = self._color.update(color, color_name=color_name)
            confirmed_color = self._color.last_change_color
            host_name = self._host_name
            if color in (Color.RED, Color.YELLOW):
                if self._status == Status.CALCULATING or (
                    self._status == Status.ONLINE and confirmed_color in (Color.RED, Color.YELLOW)
                ):
                    self.status = Status.OFFLINE
                self._statistics += False
            elif color not in (Color.GRAY, None):
                if confirmed_color not in (Color.RED, Color.YELLOW, Color.GRAY, None) and self._status in (
                    Status.OFFLINE,
                    Status.CALCULATING,
                ):
                    self.status = Status.ONLINE
                self._statistics += True
        self._table.mark_line_dirty(self)
        if log_mode:
            log.add(host_name, log_mode)
=======
    def update_line(self, color):
        # add line to log
        log_mode = self._color.update(color)
        if log_mode and not (settings.log_ignore_dock and log_mode in [LOG_MODE_Y2R, LOG_MODE_R2Y]):
            log.add(self.host_name, log_mode)
        # change color and status
        if color in [Color.GREEN, Color.ORANGE]:
            if self._status == Status.OFFLINE or Status.CALCULATING:
                self.status = Status.ONLINE
            self._statistics += True
        elif color in [Color.RED, Color.YELLOW]:
            if self._status == Status.ONLINE or Status.CALCULATING:
                self.status = Status.OFFLINE
            self._statistics += False
        else:
            self.status = Status.PAUSED
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6

    def create_window(self):
        with self._lock:
            win = self._my_window
            ip = self._ip_address
            host = self._reshaped_host_name
        if win is None or not win.winfo_exists():
            win = tk.Toplevel(self._root)
            win.geometry('750x250')
            win.title(f'({ip}) {host}')
            win.protocol('WM_DELETE_WINDOW', self.close_window)

<<<<<<< HEAD
            text_widget = tk.Text(win, height=6, width=40, state='disabled')
            configured = set()
            for base_color in (Color.RED, Color.YELLOW, Color.GREEN):
                text_widget.tag_config(base_color, background=base_color, foreground=text_fg_for_bg(base_color))
                configured.add(base_color)
            vsb = tk.Scrollbar(win, orient='vertical', command=text_widget.yview)
            text_widget.configure(yscrollcommand=vsb.set)
            vsb.pack(side='right', fill='y')
            text_widget.pack(side='left', fill='both', expand=True)
            check_btn_v = tk.IntVar()
            check_button = tk.Checkbutton(win, text='auto scroll', variable=check_btn_v)
            check_button.select()
            check_button.pack(side=tk.TOP)

            with self._lock:
                self._my_window = win
                self._text = text_widget
                self._vsb = vsb
                self._check_btn_v = check_btn_v
                self._check_button = check_button
                self._configured_text_tags = configured
        win.focus_set()
=======
            self._text = tk.Text(self._my_window, height=6, width=40)
            for color in TABLE_COLORS:
                self._text.tag_config(color, background=color)
            self._vsb = tk.Scrollbar(self._my_window, orient='vertical', command=self._text.yview)
            self._text.configure(yscrollcommand=self._vsb.set)
            self._vsb.pack(side='right', fill='y')
            self._text.pack(side='left', fill='both', expand=True)
            self._check_btn_v = tk.IntVar()
            self._check_button = tk.Checkbutton(self._my_window, text='auto scroll', variable=self._check_btn_v)
            self._check_button.select()
            self._check_button.pack(side=tk.TOP)
        self._my_window.focus_set()
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6

    def close_window(self):
        with self._lock:
            win = self._my_window
            self._my_window = None
            self._text = None
            self._vsb = None
            self._check_btn_v = None
            self._check_button = None
            self._data.clear()
            self._configured_text_tags = set()
        if win is not None and win.winfo_exists():
            win.destroy()

    def add_data_to_window(self):
        with self._lock:
            if self._my_window is None or self._text is None or not self._data:
                if self._my_window is None:
                    self._data.clear()
                return
            pending = list(self._data)
            self._data.clear()
            text_widget = self._text
            auto_scroll_var = self._check_btn_v
            configured = self._configured_text_tags
        if text_widget.winfo_exists():
            text_widget.config(state='normal')
            run_color = pending[0][1]
            run_lines = []
            for data, color in pending:
                if color != run_color:
                    if run_color and run_color not in configured:
                        text_widget.tag_config(
                            run_color, background=run_color, foreground=text_fg_for_bg(run_color)
                        )
                        configured.add(run_color)
                    text_widget.insert(tk.END, '\n'.join(run_lines) + '\n', run_color)
                    run_color = color
                    run_lines = [data]
                else:
                    run_lines.append(data)
            if run_lines:
                if run_color and run_color not in configured:
                    text_widget.tag_config(
                        run_color, background=run_color, foreground=text_fg_for_bg(run_color)
                    )
                    configured.add(run_color)
                text_widget.insert(tk.END, '\n'.join(run_lines) + '\n', run_color)
            total_lines = int(text_widget.index('end-1c').split('.')[0]) - 1
            if total_lines > MAX_HOST_WINDOW_LINES:
                text_widget.delete('1.0', f'{total_lines - MAX_HOST_WINDOW_LINES + 1}.0')
            text_widget.config(state='disabled')
            if auto_scroll_var is not None and auto_scroll_var.get():
                text_widget.see(tk.END)

    def kill(self):
        with self._lock:
            self._is_alive = False
        self._wake_event.set()

    def _read_start_pos(self, start_entry=None, use_start_entry=False):
        entry = start_entry if use_start_entry else log.get_start_entry(self._host_name)
        if entry is not None:
            time_stamp, value = entry
            is_online = is_online_log_entry(value)
            if is_online is not None:
                self._status = Status.ONLINE if is_online else Status.OFFLINE
                self._last_status_change = time_stamp
                self._formatted_status_time = time_stamp.strftime('%d.%m %H:%M')


def _on_ping_result(table_line: PingTableLine, answer: str, rtt: Optional[float]) -> None:
    if not settings.running or not table_line.is_alive:
        return
    color, color_name = settings.get_color_entry_for_rtt(rtt)
    if table_line.has_window:
        time_str = datetime.datetime.now().strftime('%d.%m.%Y %H:%M:%S')
        table_line.add_data(f'{time_str} -> {answer}', color)
    table_line.update_line(color, color_name=color_name)


ping_multiplexer = PingMultiplexer(
    get_config=lambda: (
        settings.ping_buffer_size,
        settings.ping_ttl,
        settings.ping_timeout,
        settings.ping_sleep_timer,
    ),
    on_result=_on_ping_result,
    is_running=lambda: settings.running,
)


def _validate_host_and_ip(name: str, ip: str, name_changed=True, ip_changed=True):
    if not name_changed or name == '':
        msgbox.showerror('Error!', 'No Host Name Provided!')
        return False
    if len(name) > MAX_SUBJECT_LENGTH - 2:
        msgbox.showerror('Error!', f'Host Name is longer than {MAX_SUBJECT_LENGTH - 2} chars!')
        return False
    if '->' in name or '\n' in name or '\r' in name:
        msgbox.showerror('Error!', 'Host Name cannot contain "->" or newline characters!')
        return False
    if not ip_changed or ip == '':
        msgbox.showerror('Error!', 'No IP Address Provided!')
        return False
    if not valid_ip(ip):
        msgbox.showerror('Error!', 'Invalid IP Address!')
        return False
    return True


class EditRow:
    def __init__(self, master, line: PingTableLine, on_save=None):
        self._master = master
        self._line = line
        self._on_save = on_save

        self._my_window = tk.Toplevel(self._master)
        self._my_window.title(f'edit {line.host_name}, ({line.ip_address})')
        self._my_window.wm_minsize(150, 50)
        self._my_window.grid_rowconfigure(0, weight=1)
        self._my_window.grid_rowconfigure(1, weight=1)
        self._my_window.grid_columnconfigure(0, weight=1)
        self._my_window.grid_columnconfigure(1, weight=1)
        self._my_window.bind('<Return>', self._edit_cmd)
        self._my_window.bind('<Escape>', lambda *_: self._my_window.destroy())

        self._name_input = Inputbox(self._my_window, 'Host Name', (0, 0))
        self._name_input.set_value(line.host_name)
        self._name_input.draw(sticky=tk.NSEW)
        self._ip_input = Inputbox(self._my_window, 'Ip Address', (0, 1))
        self._ip_input.set_value(line.ip_address)
        self._ip_input.draw(sticky=tk.NSEW)
        self._submit_btn = Button(self._my_window, 'submit', (1, 0), self._edit_cmd)
        self._submit_btn.draw(columnspan=2, sticky=tk.NSEW)

    @property
    def _valid_data(self):
        return _validate_host_and_ip(
            self._name_input.value,
            self._ip_input.value,
            self._name_input.changed,
            self._ip_input.changed,
        )

    def _edit_cmd(self, *_):
        if self._valid_data:
            self._line.host_name = self._name_input.value
            self._line.ip_address = self._ip_input.value
            if self._on_save:
                self._on_save()
            self._my_window.destroy()


class SettingsWindow:
    def __init__(self, master, menu):
        self._master = master
        self._menu = menu

        self._my_window = tk.Toplevel(master)
        self._my_window.resizable(True, True)
        self._my_window.title('Settings')
        self._my_window.grid_columnconfigure(0, weight=1)
        self._my_window.grid_columnconfigure(1, weight=1)
        self._my_window.grid_rowconfigure(0, weight=1)
        self._my_window.protocol('WM_DELETE_WINDOW', self._close_cmd)
        self._my_window.bind('<Return>', self._on_return_key)
        self._my_window.bind('<Escape>', self._close_cmd)

        self._start_values = settings.config_params
        self._start_color_thresholds = settings.color_thresholds
        self._start_have_changed = settings.have_changed

        self._notebook = ttk.Notebook(self._my_window)
        self._notebook.grid(row=0, column=0, columnspan=2, sticky=tk.NSEW)

        # Tab 1: General settings
        self._general_tab = tk.Frame(self._notebook)
        self._general_tab.grid_columnconfigure(0, weight=1)
        self._general_tab.grid_columnconfigure(1, weight=1)
        self._general_tab.grid_rowconfigure(0, weight=1)
        self._notebook.add(self._general_tab, text='General')

        self._param_frame = tk.Frame(self._general_tab, bg=Color.BLACK)
        self._param_frame.grid(row=0, column=0, sticky=tk.NSEW)
        self._param_frame.grid_columnconfigure(0, weight=1)

        self._value_frame = tk.Frame(self._general_tab, bg=Color.BLACK)
        self._value_frame.grid(row=0, column=1, sticky=tk.NSEW)
        self._value_frame.grid_columnconfigure(0, weight=1)

        self._items: Dict[str, FloatInputBox] = {}
        for i, (key, value) in enumerate(settings.config_params.items()):
            self._param_frame.grid_rowconfigure(i, weight=1)
            self._value_frame.grid_rowconfigure(i, weight=1)

            param_label = Text(self._param_frame, key, (i, 0))
            param_label.widget.config(width=25)
            param_label.draw(padx=2, pady=2, sticky=tk.NSEW)
            from_, to = RANGE_OF_SETTINGS[key]
            if key in [Config.TEXT_SIZE]:
                param_value = IntInputBox(self._value_frame, value, (i, 0), from_, to,
                                          on_change=self._set_text_size)
            else:
                param_value = IntInputBox(self._value_frame, value, (i, 0), from_, to)
            param_value.widget.config(width=10)
            param_value.draw(padx=2, pady=2, sticky=tk.NSEW)
            self._items[key] = param_value

        # Tab 2: Dynamic color thresholds
        self._colors_tab = tk.Frame(self._notebook)
        self._colors_tab.grid_columnconfigure(0, weight=1)
        self._colors_tab.grid_rowconfigure(1, weight=1)
        self._notebook.add(self._colors_tab, text='Colors')

        tk.Label(
            self._colors_tab,
            text=f'Red ("{RED_COLOR_NAME}") is hardcoded for missed pings (no response).',
            anchor='w',
        ).grid(row=0, column=0, padx=4, pady=(4, 2), sticky=tk.EW)

        tree_frame = tk.Frame(self._colors_tab)
        tree_frame.grid(row=1, column=0, padx=4, pady=2, sticky=tk.NSEW)
        tree_frame.grid_columnconfigure(0, weight=1)
        tree_frame.grid_rowconfigure(0, weight=1)

        self._color_tree = ttk.Treeview(
            tree_frame, columns=('Color', 'min threshold', 'name'), show='headings', height=6
        )
        self._color_tree.heading('Color', text='Color')
        self._color_tree.heading('min threshold', text='min threshold')
        self._color_tree.heading('name', text='name')
        self._color_tree.column('Color', anchor='center', width=120)
        self._color_tree.column('min threshold', anchor='center', width=120)
        self._color_tree.column('name', anchor='center', width=140)
        self._color_tree.grid(row=0, column=0, sticky=tk.NSEW)
        self._color_tree.bind('<<TreeviewSelect>>', self._on_color_select)

        color_vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self._color_tree.yview)
        self._color_tree.configure(yscrollcommand=color_vsb.set)
        color_vsb.grid(row=0, column=1, sticky='ns')

        editor_frame = tk.Frame(self._colors_tab)
        editor_frame.grid(row=2, column=0, padx=4, pady=4, sticky=tk.EW)
        editor_frame.grid_columnconfigure(1, weight=1)
        editor_frame.grid_columnconfigure(4, weight=1)

        tk.Label(editor_frame, text='Color:').grid(row=0, column=0, padx=(0, 4), sticky=tk.W)
        self._color_entry = tk.Entry(editor_frame, font=(DEF_TEXT_FONT, Default.TEXT_SIZE), width=12)
        self._color_entry.grid(row=0, column=1, padx=2, sticky=tk.EW)
        self._pick_color_btn = tk.Button(editor_frame, text='pick...', command=self._pick_color_cmd)
        self._pick_color_btn.grid(row=0, column=2, padx=(2, 8))

        tk.Label(editor_frame, text='min threshold:').grid(row=0, column=3, padx=(0, 4), sticky=tk.W)
        min_t, max_t = COLOR_THRESHOLD_RANGE
        self._threshold_input = IntInputBox(editor_frame, '0', (0, 4), min_t, max_t)
        self._threshold_input.widget.config(width=8)
        self._threshold_input.draw(padx=2, sticky=tk.EW)

        tk.Label(editor_frame, text='name:').grid(row=1, column=0, padx=(0, 4), pady=(4, 0), sticky=tk.W)
        self._color_name_entry = tk.Entry(editor_frame, font=(DEF_TEXT_FONT, Default.TEXT_SIZE), width=20)
        self._color_name_entry.grid(row=1, column=1, columnspan=4, padx=2, pady=(4, 0), sticky=tk.EW)

        color_btns = tk.Frame(editor_frame)
        color_btns.grid(row=2, column=0, columnspan=5, pady=(6, 0), sticky=tk.EW)
        for col_idx in range(3):
            color_btns.grid_columnconfigure(col_idx, weight=1)
        tk.Button(color_btns, text='add', command=self._add_color_cmd).grid(row=0, column=0, padx=2, sticky=tk.EW)
        tk.Button(color_btns, text='update', command=self._update_color_cmd).grid(row=0, column=1, padx=2, sticky=tk.EW)
        tk.Button(color_btns, text='remove', command=self._remove_color_cmd).grid(row=0, column=2, padx=2, sticky=tk.EW)

        self._working_colors: List[Tuple[str, int, str]] = list(settings.color_thresholds)
        self._color_tree_tags = set()
        self._refresh_color_tree()

        self._buttons_frame = tk.Frame(self._my_window)
        self._buttons_frame.grid(row=1, column=0, columnspan=2, sticky=tk.NSEW)
        self._buttons_frame.grid_columnconfigure(0, weight=1)
        self._buttons_frame.grid_columnconfigure(1, weight=1)
        self._buttons_frame.grid_columnconfigure(2, weight=1)

        self._cancel_btn = Button(self._buttons_frame, 'cancel', (0, 0), self._close_cmd)
        self._cancel_btn.draw(sticky=tk.EW)
        self._submit_btn = Button(self._buttons_frame, 'submit', (0, 1), self._submit_cmd)
        self._submit_btn.draw(sticky=tk.EW)
        self._reset_btn = Button(self._buttons_frame, 'reset', (0, 2), self._reset_cmd)
        self._reset_btn.draw(sticky=tk.EW)

        self._notebook.bind('<<NotebookTabChanged>>', self._adjust_window_to_tab)
        self._adjust_window_to_tab()

    def _adjust_window_to_tab(self, _=None):
        if not self._my_window.winfo_exists():
            return
        self._my_window.update_idletasks()
        tab_idx = self._notebook.index(self._notebook.select())
        active_tab = self._general_tab if tab_idx == 0 else self._colors_tab
        max_tab_w = max(self._general_tab.winfo_reqwidth(), self._colors_tab.winfo_reqwidth())
        max_tab_h = max(self._general_tab.winfo_reqheight(), self._colors_tab.winfo_reqheight())
        nb_extra_w = max(0, self._notebook.winfo_reqwidth() - max_tab_w)
        nb_extra_h = max(0, self._notebook.winfo_reqheight() - max_tab_h)
        req_w = max(active_tab.winfo_reqwidth() + nb_extra_w, self._buttons_frame.winfo_reqwidth())
        req_h = active_tab.winfo_reqheight() + nb_extra_h + self._buttons_frame.winfo_reqheight()
        self._my_window.resizable(True, True)
        self._my_window.minsize(req_w, req_h)
        self._my_window.geometry(f'{req_w}x{req_h}')
        if tab_idx == 0:
            self._my_window.resizable(True, False)

    def _on_return_key(self, event=None):
        if self._notebook.index(self._notebook.select()) == 0:
            self._submit_cmd(event)

    def _refresh_color_tree(self):
        self._working_colors.sort(key=lambda item: item[1])
        for item_id in self._color_tree.get_children():
            self._color_tree.delete(item_id)
        for idx, (color_hex, min_thresh, name) in enumerate(self._working_colors):
            if color_hex not in self._color_tree_tags:
                self._color_tree.tag_configure(
                    color_hex, background=color_hex, foreground=text_fg_for_bg(color_hex)
                )
                self._color_tree_tags.add(color_hex)
            self._color_tree.insert(
                '', tk.END, iid=str(idx), values=(color_display_name(color_hex), min_thresh, name), tags=(color_hex,)
            )

    def _on_color_select(self, _=None):
        sel = self._color_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._working_colors):
            color_hex, min_thresh, name = self._working_colors[idx]
            self._color_entry.delete(0, tk.END)
            self._color_entry.insert(0, color_display_name(color_hex))
            self._threshold_input._set_text(str(min_thresh))
            self._color_name_entry.delete(0, tk.END)
            self._color_name_entry.insert(0, name)

    def _pick_color_cmd(self):
        current = normalize_color(self._color_entry.get(), tk_widget=self._my_window)
        _, hex_color = colorchooser.askcolor(color=current, parent=self._my_window)
        if hex_color:
            self._color_entry.delete(0, tk.END)
            self._color_entry.insert(0, color_display_name(hex_color))
            if not self._color_name_entry.get().strip():
                self._color_name_entry.insert(0, default_color_name(hex_color))

    def _validate_color_entry(self, exclude_idx=None) -> Optional[Tuple[str, int, str]]:
        norm_color = normalize_color(self._color_entry.get(), tk_widget=self._my_window)
        if norm_color is None:
            msgbox.showerror('Error!', 'Invalid color! Enter a color name (e.g. orange) or #RRGGBB hex.', parent=self._my_window)
            return None
        if norm_color == Color.RED:
            msgbox.showerror('Error!', 'Red is hardcoded for missed pings!', parent=self._my_window)
            return None
        if norm_color == Color.GRAY:
            msgbox.showerror('Error!', 'Gray is reserved for paused hosts!', parent=self._my_window)
            return None
        thresh = self._threshold_input.value
        if thresh is None:
            msgbox.showerror('Error!', 'Please provide a min threshold!', parent=self._my_window)
            return None
        color_name = self._color_name_entry.get().strip()
        if not color_name:
            msgbox.showerror('Error!', 'Please provide a color name!', parent=self._my_window)
            return None
        if any(ch in color_name for ch in (',', ':', '\n', '\r')):
            msgbox.showerror(
                'Error!',
                'Color name cannot contain ":", "," or newline characters!',
                parent=self._my_window,
            )
            return None
        for i, (_, existing_thresh, _) in enumerate(self._working_colors):
            if i != exclude_idx and existing_thresh == thresh:
                msgbox.showerror('Error!', f'A color with min threshold {thresh} already exists!', parent=self._my_window)
                return None
        return norm_color, thresh, color_name

    def _add_color_cmd(self):
        validated = self._validate_color_entry()
        if validated is None:
            return
        self._working_colors.append(validated)
        self._refresh_color_tree()

    def _update_color_cmd(self):
        sel = self._color_tree.selection()
        if not sel:
            msgbox.showerror('Error!', 'Select a color row to update!', parent=self._my_window)
            return
        idx = int(sel[0])
        validated = self._validate_color_entry(exclude_idx=idx)
        if validated is None:
            return
        self._working_colors[idx] = validated
        self._refresh_color_tree()

    def _remove_color_cmd(self):
        sel = self._color_tree.selection()
        if not sel:
            return
        if len(self._working_colors) <= 1:
            msgbox.showerror('Error!', 'At least one color threshold is required!', parent=self._my_window)
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._working_colors):
            self._working_colors.pop(idx)
            self._refresh_color_tree()

    def _close_cmd(self, *_):
        settings.config_params = self._start_values
        settings.color_thresholds = self._start_color_thresholds
        settings.have_changed = self._start_have_changed
        self._on_exit()

    def _submit_cmd(self, *_):
        new_settings = {key: value.value for key, value in self._items.items()}
        for key in new_settings:
            if new_settings[key] is None:
                new_settings[key] = DEFAULT_SETTINGS[key]
        settings.set_settings(new_settings, color_thresholds=self._working_colors, mark_changed=False)
        changed = (
            settings.config_params != self._start_values
            or settings.color_thresholds != self._start_color_thresholds
        )
        settings.have_changed = self._start_have_changed or changed
        self._menu.set_num_of_table(settings.num_of_tables)
        ping_multiplexer.notify_settings_changed()
        self._on_exit()

    def _reset_cmd(self, *_):
        settings.reset_settings(mark_changed=False)
        changed = (
            settings.config_params != self._start_values
            or settings.color_thresholds != self._start_color_thresholds
        )
        settings.have_changed = self._start_have_changed or changed
        self._menu.set_num_of_table(settings.num_of_tables)
        ping_multiplexer.notify_settings_changed()
        self._on_exit()

    def _on_exit(self):
        self._menu.settings_closed()
        if self._my_window.winfo_exists():
            self._my_window.destroy()

    def _set_text_size(self):
        val = self._items[Config.TEXT_SIZE].value
        if val is not None:
            settings.set_text_size(val)

    def focus_set(self):
        self._my_window.focus_set()


class AutoInsertWin:
    def __init__(self, master, menu, num_of_tables):
        self._master = master
        self._menu = menu

        self._my_window = tk.Toplevel(master)
        self._my_window.resizable(True, False)
        self._my_window.title('Auto Insert')
        self._my_window.protocol('WM_DELETE_WINDOW', self._close_cmd)
        self._my_window.grid_columnconfigure(0, weight=1)
        self._my_window.grid_rowconfigure(0, weight=1)

        self._main_frame = tk.Frame(self._my_window, bg=Color.BLACK)
        self._main_frame.grid(row=0, column=0, sticky=tk.NSEW)
        for i in range(4):
            self._main_frame.grid_columnconfigure(i, weight=1)

        self._title = Text(self._main_frame, 'Enter IP Range:', (0, 0))
        self._title.draw(sticky=tk.EW, columnspan=4)

        self._start_ip = [IntInputBox(self._main_frame, '0', (1, i), 0, 255) for i in range(4)]
        for box in self._start_ip:
            box.draw(sticky=tk.EW, padx=2, pady=2)

        self._end_ip = [IntInputBox(self._main_frame, '255', (2, i), 0, 255) for i in range(4)]
        for box in self._end_ip:
            box.draw(sticky=tk.EW, padx=2, pady=2)

        self._buttons_frame = tk.Frame(self._my_window)
        self._buttons_frame.grid(row=1, column=0, sticky=tk.NSEW)
        self._buttons_frame.grid_columnconfigure(0, weight=1)
        self._buttons_frame.grid_columnconfigure(1, weight=1)
        self._buttons_frame.grid_columnconfigure(2, weight=1)

        self._cancel_btn = Button(self._buttons_frame, 'cancel', (0, 0), self._close_cmd)
        self._cancel_btn.draw(sticky=tk.EW)
        self._submit_btn = Button(self._buttons_frame, 'submit', (0, 1), self._submit_cmd)
        self._submit_btn.draw(sticky=tk.EW)

        self._table_menu_options = [f'table {i + 1}' for i in range(num_of_tables)]
        self._table_menu = ttk.Combobox(self._buttons_frame, values=self._table_menu_options, state='readonly')
        self._table_menu.current(0)
        self._table_menu.grid(row=0, column=2, sticky=tk.NSEW)

    def focus_set(self):
        self._my_window.focus_set()

    def _close_cmd(self, *_):
        self._menu.auto_insert_closed()
        if self._my_window.winfo_exists():
            self._my_window.destroy()

    def _submit_cmd(self, *_):
        start_octets = [item.value for item in self._start_ip]
        end_octets = [item.value for item in self._end_ip]
        if any(x is None for x in start_octets) or any(x is None for x in end_octets):
            msgbox.showerror('Error!', 'All IP octets must be provided!')
            return
        start_addr = ipaddress.IPv4Address('.'.join(str(x) for x in start_octets))
        end_addr = ipaddress.IPv4Address('.'.join(str(x) for x in end_octets))
        if start_addr > end_addr:
            msgbox.showerror('Error!', 'Start IP must be less than or equal to End IP!')
            return
        if int(end_addr) - int(start_addr) + 1 > MAX_AUTO_INSERT_IPS:
            msgbox.showerror(
                'Error!',
                f'IP range too large (maximum {MAX_AUTO_INSERT_IPS} addresses at once).',
                parent=self._my_window,
            )
            return
        self._menu.auto_insert(start_addr, end_addr, self._index)
        self._close_cmd()

    def set_num_of_table(self, num_of_tables):
        self._table_menu_options = [f'table {i + 1}' for i in range(num_of_tables)]
        self._table_menu.config(values=self._table_menu_options)
        if self._table_menu.get() not in self._table_menu_options:
            self._table_menu.current(0)

    @property
    def _index(self):
        return self._table_menu_options.index(self._table_menu.get())


class LogWin:
    def __init__(self, master, menu):
        self._master = master
        self._menu = menu

        self._my_window = tk.Toplevel(master)
        self._my_window.geometry('750x250')
        self._my_window.resizable(True, True)
        self._my_window.title('Log')
        self._my_window.protocol('WM_DELETE_WINDOW', self._close_cmd)

        self._main_menu = tk.Menu(self._my_window, tearoff=False)
        self._filter_menu = tk.Menu(self._main_menu, tearoff=False)
        self._main_menu.add_cascade(label='filter', menu=self._filter_menu)
        self._filters_value = {}
        self._set_filters()
        self._last_hostnames_ver = log.hostnames_version

        self._text = tk.Text(self._my_window, height=6, width=40, font=('Courier New', 8), state='disabled')
        self._text.tag_config('rtl', justify=tk.RIGHT)
        self._vsb = tk.Scrollbar(self._my_window, orient='vertical', command=self._text.yview)
        self._text.configure(yscrollcommand=self._vsb.set)
        self._vsb.pack(side='right', fill='y')
        self._text.pack(side='left', fill='both', expand=True)
        self._check_btn_v = tk.IntVar()
        self._check_button = tk.Checkbutton(self._my_window, text='auto scroll', variable=self._check_btn_v)
        self._check_button.select()
        self._check_button.pack(side=tk.TOP)

        self._last_reset_ver = -1
        self._last_seq = -1
        self._last_checked = None

        self._after_id = self._my_window.after(0, self._update)
        self._my_window.config(menu=self._main_menu)

    @property
    def checked_filters(self):
        return {key for key in self._filters_value if self._filters_value[key].get()}

    def focus_set(self):
        self._my_window.focus_set()

    def _close_cmd(self, *_):
        if self._after_id is not None:
            try:
                self._my_window.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        self._menu.log_win_closed()
        if self._my_window.winfo_exists():
            self._my_window.destroy()

    def _update(self):
        if not self._my_window.winfo_exists():
            return
        hostnames_ver = log.hostnames_version
        if hostnames_ver != self._last_hostnames_ver:
            self._set_filters()
            self._last_hostnames_ver = hostnames_ver
        checked = self.checked_filters
        req_reset = self._last_reset_ver if checked == self._last_checked else -1
        is_inc, reset_ver, newest_seq, lines = log.get_ui_delta(checked, req_reset, self._last_seq)
        self._last_checked = checked
        self._last_reset_ver = reset_ver
        self._last_seq = newest_seq
        if is_inc:
            if lines:
                self._text.config(state='normal')
                self._text.insert(tk.END, ''.join(lines), 'rtl')
                self._text.config(state='disabled')
                if self._check_btn_v.get():
                    self._text.see(tk.END)
        else:
            current_pos = self._text.yview()[0]
            self._text.config(state='normal')
            self._text.delete('1.0', tk.END)
            if lines:
                self._text.insert(tk.END, ''.join(lines), 'rtl')
            self._text.config(state='disabled')
            self._text.yview_moveto(current_pos)
            if self._check_btn_v.get():
                self._text.see(tk.END)
        self._after_id = self._my_window.after(min(settings.ping_sleep_timer, 200), self._update)

    def _set_filters(self):
        current_hostnames = log.hostnames
        current_set = set(current_hostnames)
        if any(h not in current_set for h in self._filters_value):
            old_states = {h: var.get() for h, var in self._filters_value.items() if h in current_set}
            self._filter_menu.delete(0, tk.END)
            self._filters_value = {}
            for hostname in current_hostnames:
                value = tk.IntVar(value=old_states.get(hostname, 1))
                self._filters_value[hostname] = value
                self._filter_menu.add_checkbutton(label=hebrew_reshaper(hostname).strip(), variable=value)
            return
        for hostname in current_hostnames:
            if hostname not in self._filters_value:
                value = tk.IntVar()
                value.set(1)
                self._filters_value[hostname] = value
                self._filter_menu.add_checkbutton(label=hebrew_reshaper(hostname).strip(), variable=value)


class AddDataFrame:
    def __init__(self, master: tk.Misc, pos, tables: List[PingTable]):
        self._master = master
        self._pos = pos
        self._tables = tables
        self._frame = tk.Frame(self._master)
        self._name_input = Inputbox(self._frame, 'Host Name', (0, 0))
        self._ip_input = Inputbox(self._frame, 'Ip Address', (0, 1))
        self._submit_button = Button(self._frame, 'Submit', (0, 2), self._submit_func)

        self._table_menu_options = [f'table {i + 1}' for i in range(len(self._tables))]
        self._table_menu = ttk.Combobox(self._frame, values=self._table_menu_options, state='readonly')
        self._table_menu.current(0)

        for i in range(4):
            self._frame.grid_columnconfigure(i, weight=1)
        row, column = self._pos
        self._frame.grid(row=row, column=column, sticky=tk.EW)
        self._name_input.draw(sticky=tk.EW)
        self._ip_input.draw(sticky=tk.EW)
        self._submit_button.draw(sticky=tk.EW)
        self._table_menu.grid(row=0, column=3, sticky=tk.NSEW)
        self._name_input.bind('<Return>', self._submit_func)
        self._ip_input.bind('<Return>', self._submit_func)

    def _submit_func(self, *_):
        if self._valid_data:
            self._tables[self._index].add((self._name_input.value, self._ip_input.value))
            self._master.focus_set()
            self._name_input.reset_text()
            self._ip_input.reset_text()

    @property
    def _valid_data(self):
        return _validate_host_and_ip(
            self._name_input.value,
            self._ip_input.value,
            self._name_input.changed,
            self._ip_input.changed,
        )

    @property
    def _index(self):
        return self._table_menu_options.index(self._table_menu.get())

    def set_num_of_table(self):
        self._table_menu_options = [f'table {i + 1}' for i in range(len(self._tables))]
        self._table_menu.config(values=self._table_menu_options)
        self._table_menu.current(0)


class Menu:
    def __init__(self, master, tables: List[PingTable], tables_pd: tk.PanedWindow, add_data_frame: AddDataFrame):
        self._master = master
        self._tables = tables
        self._tables_pd = tables_pd
        self._add_data_frame = add_data_frame

        self._file_name = ''
        self._settings_win: Optional[SettingsWindow] = None
        self._auto_insert_win: Optional[AutoInsertWin] = None
        self._log_win: Optional[LogWin] = None

        self._main_menu = tk.Menu(master, tearoff=False)
        self._file_menu = tk.Menu(self._main_menu, tearoff=False)
        self._log_menu = tk.Menu(self._main_menu, tearoff=False)

        self._main_menu.add_cascade(label='file', menu=self._file_menu)

        self._file_menu.add_command(label='open', command=self.open_file_cmd)
        self._file_menu.add_command(label='new', command=self.new_file_cmd)
        self._file_menu.add_separator()
        self._file_menu.add_command(label='save', command=self.save_file_cmd)
        self._file_menu.entryconfig('save', state='normal' if self._file_name else 'disable')
        self._file_menu.add_command(label='save as', command=self.save_as_file_cmd)

        self._main_menu.add_command(label='settings', command=self._open_settings_cmd)

        self._main_menu.add_command(label='auto insert', command=self._auto_insert_cmd)

        self._main_menu.add_cascade(label='log', menu=self._log_menu)
        self._log_menu.add_command(label='open', command=self._open_log_cmd)

        master.config(menu=self._main_menu)

    @property
    def file_name(self):
        return self._file_name

    def new_file_cmd(self):
        if ask_for_save(self._tables, self):
            self._file_name = ''
            for table in self._tables:
                table.reset()
            log.set_file(None)
            settings.reset_settings(mark_changed=False)
            self.set_num_of_table(settings.num_of_tables)
            for table in self._tables:
                table.have_changed = False
            settings.have_changed = False
            settings.reset_adder()
            self._file_menu.entryconfig('save', state='disable')
            self._master.title(DEF_SCREEN_TITLE)

    def open_file_cmd(self, filename=''):
        if ask_for_save(self._tables, self):
            chosen_file = filename or fd.askopenfilename(
                title='Open File', filetypes=FILE_TYPES, defaultextension='.pngr'
            )
            if chosen_file:
                try:
                    try:
                        with open(chosen_file, 'r', encoding='utf-8-sig') as my_file:
                            content = my_file.read()
                    except UnicodeDecodeError:
                        with open(chosen_file, 'r') as my_file:
                            content = my_file.read()

                    raw_lines = [line.strip('\r') for line in content.splitlines()]
                    has_sections = any(
                        line.strip() in (PNGR_SETTINGS_SECTION, PNGR_HOSTS_SECTION) for line in raw_lines
                    )
                    if has_sections:
                        settings_lines = []
                        host_lines = []
                        section = None
                        for line in raw_lines:
                            stripped = line.strip()
                            if not stripped:
                                continue
                            if stripped == PNGR_SETTINGS_SECTION:
                                section = 'settings'
                                continue
                            if stripped == PNGR_HOSTS_SECTION:
                                section = 'hosts'
                                continue
                            if section == 'settings':
                                settings_lines.append(stripped)
                            elif section == 'hosts':
                                host_lines.append(line)
                            else:
                                raise ValueError(f'Unexpected line outside section: {line}')
                    else:
                        settings_lines = []
                        host_lines = [line for line in raw_lines if line]

                    loaded_params, loaded_colors = Settings.parse_settings_lines(settings_lines)
                    parsed = []
                    for item in host_lines:
                        if '->' not in item:
                            raise ValueError(f'Missing "->" separator in line: {item}')
                        host, ip = item.split('->', 1)
                        if host == '' and ip == '':
                            parsed.append((host, ip))
                            continue
                        if not host or len(host) > MAX_SUBJECT_LENGTH - 2 or '->' in host or not valid_ip(ip):
                            raise ValueError(f'Invalid entry: {host}->{ip}')
                        parsed.append((host, ip))

                    for table in self._tables:
                        table.reset()
                    settings.set_settings(loaded_params, color_thresholds=loaded_colors, mark_changed=False)
                    log.set_file(log_path_for_pngr(chosen_file))
                    self.set_num_of_table(settings.num_of_tables)
                    settings.reset_adder()
                    per_table = [[] for _ in self._tables]
                    for host, ip in parsed:
                        tbl_idx = settings.table_adder
                        if host and ip:
                            per_table[tbl_idx].append((host, ip))
                    for table, batch in zip(self._tables, per_table):
                        if batch:
                            table.add_many(batch)
                    for table in self._tables:
                        table.have_changed = False
                    settings.have_changed = False
                    self._file_name = chosen_file
                    self._file_menu.entryconfig('save', state='normal')
                    self._set_title()
                    return True
                except Exception as e:
                    msgbox.showerror('Error!', f'can\'t open file! {e}')
        return False

    def _write_to_file(self, file_path):
        try:
            with open(file_path, 'w+', encoding='utf-8') as my_file:
                my_file.write(settings.serialize_settings())
                my_file.write(f'{PNGR_HOSTS_SECTION}\n')
                table_items = [table.items for table in self._tables]
                if table_items:
                    max_len = len(max(table_items, key=len))
                    for items in table_items:
                        while len(items) != max_len:
                            items.append(('', ''))
                    for item_group in zip(*table_items):
                        for host, ip in item_group:
                            my_file.write(f'{host}->{ip}\n')
            for table in self._tables:
                table.have_changed = False
            settings.have_changed = False
            return True
        except OSError as e:
            msgbox.showerror('Error!', f'can\'t save file! {e}')
            return False

    def save_file_cmd(self):
        if self._file_name:
            return self._write_to_file(self._file_name)
        return False

    def save_as_file_cmd(self):
        chosen_file = fd.asksaveasfilename(title='Save File', filetypes=FILE_TYPES, defaultextension='.pngr')
        if chosen_file and self._write_to_file(chosen_file):
            was_unattached = not self._file_name
            self._file_name = chosen_file
            log.set_file(log_path_for_pngr(chosen_file), preserve_unattached=was_unattached)
            self._set_title()
            self._file_menu.entryconfig('save', state='normal')
            return True
        return False

    def _set_title(self):
        self._master.title(os.path.basename(self._file_name))

    def settings_closed(self):
        self._settings_win = None

    def _open_settings_cmd(self):
        if not self._settings_win:
            self._settings_win = SettingsWindow(self._master, self)
        self._settings_win.focus_set()

    def auto_insert_closed(self):
        self._auto_insert_win = None

    def _auto_insert_cmd(self):
        if not self._auto_insert_win:
            self._auto_insert_win = AutoInsertWin(self._master, self, len(self._tables))
        self._auto_insert_win.focus_set()

    def auto_insert(self, start_ip, end_ip, table_index):
        if not (0 <= table_index < len(self._tables)):
            return
        start_int = int(start_ip)
        end_int = int(end_ip)
        if start_int > end_int or (end_int - start_int + 1) > MAX_AUTO_INSERT_IPS:
            msgbox.showerror(
                'Error!',
                f'IP range too large (maximum {MAX_AUTO_INSERT_IPS} addresses at once).',
            )
            return
        entries = []
        for ip_int in range(start_int, end_int + 1):
            ip_str = str(ipaddress.IPv4Address(ip_int))
            entries.append((f'auto {ip_str}', ip_str))
        self._tables[table_index].add_many(entries)

    def log_win_closed(self):
        self._log_win = None

    def _open_log_cmd(self):
        if not self._log_win:
            self._log_win = LogWin(self._master, self)
        self._log_win.focus_set()

    def close_child_windows(self):
        if self._log_win is not None:
            self._log_win._close_cmd()
        if self._settings_win is not None:
            self._settings_win._close_cmd()
        if self._auto_insert_win is not None:
            self._auto_insert_win._close_cmd()

    def set_num_of_table(self, num_of_tables):
        if num_of_tables != len(self._tables):
            while len(self._tables) > num_of_tables:
                table = self._tables[-1]
                table.move_table_cmd()
                table.delete()
                self._tables.pop()
            while len(self._tables) < num_of_tables:
                self._tables.append(PingTable(self._tables_pd, (1, len(self._tables)), self._tables, len(self._tables)))
            for table in self._tables:
                self._master.after(0, table.set_size)
        self._add_data_frame.set_num_of_table()
        if self._auto_insert_win is not None:
            self._auto_insert_win.set_num_of_table(len(self._tables))


def valid_ip(ip):
    if not isinstance(ip, str) or ip != ip.strip():
        return False
    try:
        ipaddress.IPv4Address(ip)
        return True
    except (ipaddress.AddressValueError, ValueError):
        return False


<<<<<<< HEAD
def pinger_thread(table_line: PingTableLine, identifier=None):
    try:
        ping_socket = PingSocket(table_line.ip_address, identifier)
    except OSError as e:
=======
def pinger_thread(table_line: PingTableLine, identifier):
    ip = table_line.ip_address
    ping_socket = PingSocket(ip, identifier)
    while settings.running and table_line.is_alive:
        start_time = datetime.datetime.now()
        if table_line.pause:
            time.sleep(settings.ping_sleep_timer / 1000)
            table_line.update_line(Color.GRAY)
            continue
        ping_socket.ip = table_line.ip_address
        ping_socket.send(settings.ping_buffer_size, settings.ping_ttl, settings.ping_timeout)
        answer, rtt = ping_socket.receive()
        if rtt:
            if rtt < settings.min_threshold:
                color = Color.YELLOW
            elif rtt < settings.max_threshold:
                color = Color.GREEN
            else:
                color = Color.ORANGE
            # color = Color.YELLOW if rtt < settings.min_threshold else Color.GREEN
        else:
            color = Color.RED
>>>>>>> 734b11659249d57cfee8e38580df5e8e541ad7f6
        time_str = datetime.datetime.now().strftime('%d.%m.%Y %H:%M:%S')
        table_line.add_data(f'{time_str} -> Socket error: {e}', Color.RED)
        table_line.update_line(Color.RED)
        return

    try:
        while settings.running and table_line.is_alive:
            if table_line.pause:
                table_line.update_line(Color.GRAY)
                table_line.wait_interruptible(settings.ping_sleep_timer / 1000.0)
                continue
            start_time = time.monotonic()
            ping_socket.ip = table_line.ip_address
            try:
                ping_socket.send(settings.ping_buffer_size, settings.ping_ttl, settings.ping_timeout)
                answer, rtt = ping_socket.receive(
                    stop_check=lambda: not (settings.running and table_line.is_alive) or table_line.pause
                )
            except OSError as e:
                answer, rtt = f'Socket error: {e}', None
            if answer is None:
                continue
            color, color_name = settings.get_color_entry_for_rtt(rtt)
            time_str = datetime.datetime.now().strftime('%d.%m.%Y %H:%M:%S')
            table_line.add_data(f'{time_str} -> {answer}', color)
            table_line.update_line(color, color_name=color_name)
            to_sleep = max(settings.ping_sleep_timer / 1000.0 - (time.monotonic() - start_time), 0.0)
            table_line.wait_interruptible(to_sleep)
    finally:
        ping_socket.close()


def ask_for_save(tables, main_menu):
    if settings.have_changed or [table for table in tables if table.have_changed]:
        msg_box = msgbox.askyesnocancel('Save Changes', 'Do you want to save changes?')
        if msg_box in [True, False]:
            if msg_box is True:
                if main_menu.file_name:
                    if not main_menu.save_file_cmd():
                        return False
                else:
                    if not main_menu.save_as_file_cmd():
                        return False
        else:
            return False
    return True


def check_keyboard(key_event: tk.Event):
    state = key_event.state
    active_keys = {item: False for item in MODIFIER_KEYS}
    for key, value in MODIFIER_KEYS.items():
        if (state & value) != 0:
            active_keys[key] = True
    return active_keys
