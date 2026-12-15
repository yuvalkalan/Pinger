from .constants import *
from log import *
import tkinter as tk


class Text:
    def __init__(self, master: tk.Misc, text: str, pos, color=DEF_TEXT_COLOR, bg_color=DEF_TEXT_BG_COLOR,
                 size=Default.TEXT_SIZE, create_widget=True):
        self._text = text
        self._color = color
        self._pos = pos
        self._bg_color = bg_color
        self._bg_color_changed = False
        self._font = (DEF_TEXT_FONT, size)
        self._widget = None
        if create_widget:
            self._widget = tk.Entry(master, fg=color, readonlybackground=bg_color, font=self._font, bd=0)
            self._widget.insert(0, text)
            self._widget.config(state='readonly')
        self._is_dead = False

    def draw(self, **kwargs):
        row, column = self._pos
        self._widget.grid(row=row, column=column, **kwargs)

    def pack(self, *args, **kwargs):
        self._widget.pack(*args, **kwargs)

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, text):
        self._text = text

    @property
    def bg_color(self):
        return self._bg_color

    @bg_color.setter
    def bg_color(self, bg_color):
        self._bg_color_changed = self._bg_color != bg_color or self._bg_color_changed
        self._bg_color = bg_color

    @property
    def bg_color_changed(self):
        res = self._bg_color_changed
        self._bg_color_changed = False
        return res

    @property
    def widget(self):
        return self._widget

    def change_background(self):
        self._widget.config(readonlybackground=self._bg_color)

    def destroy(self):
        self._widget.destroy()

    def bind(self, event, handler):
        self._widget.bind(event, handler)


class Button(Text):
    def __init__(self, master: tk.Misc, text: str, pos, func, color=DEF_TEXT_COLOR, bg_color=DEF_TEXT_BG_COLOR,
                 size=Default.TEXT_SIZE):
        super(Button, self).__init__(master, text, pos, color, bg_color, size, create_widget=False)
        self._func = func
        self._widget = tk.Button(master, text=text, fg=color, bg=bg_color, command=func, font=self._font)


class Inputbox(Text):
    def __init__(self, master: tk.Misc, text: str, pos, color=Color.BLACK, bg_color=DEF_TEXT_BG_COLOR,
                 size=Default.TEXT_SIZE):
        super(Inputbox, self).__init__(master, text, pos, color, bg_color, size, create_widget=False)
        self._widget = tk.Entry(master, fg=Color.GRAY, bg=bg_color, font=self._font)
        self._widget.insert(0, text)
        self._changed = False
        self._widget.bind('<FocusIn>', self._got_focus)

    def _got_focus(self, _):
        if not self._changed:
            self._changed = True
            self._widget.delete(0, tk.END)
            self._widget.config(foreground=self._color)

    def reset_text(self):
        self._widget.delete(0, tk.END)
        self._widget.insert(0, self._text)
        self._widget.config(foreground=Color.GRAY)
        self._changed = False

    def set_value(self, value: str):
        self._widget.delete(0, tk.END)
        self._widget.insert(0, value)
        self._widget.config(foreground=self._color)
        self._changed = True

    @property
    def value(self):
        return self._widget.get()

    @property
    def changed(self):
        return self._changed


class Table:
    def __init__(self, master: tk.PanedWindow, titles, pos):
        row, column = pos
        # make table resizable
        master.grid_rowconfigure(row, weight=1)
        master.grid_columnconfigure(column, weight=1)
        self._master = master
        self._frame = tk.Frame(master)
        master.add(self._frame, stretch='always')
        self._frame.grid_columnconfigure(0, weight=1)
        self._frame.grid_rowconfigure(0, weight=1)
        # create tree
        self._titles = titles
        self._tree = ttk.Treeview(self._frame, columns=titles, show='headings')
        for column in titles:
            self._tree.heading(column, text=column)
            self._tree.column(column, anchor='e', minwidth=1)
        self._tree.grid(row=0, column=0, sticky=tk.NSEW)
        # add a scrollbar
        self._scrollbar = ttk.Scrollbar(self._frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=self._scrollbar.set)
        self._scrollbar.grid(row=0, column=1, sticky='ns')
        self._menu = tk.Menu(self._frame, tearoff=False)
        self._menu.add_command(label='remove', command=self._remove_cmd)
        self._menu.add_command(label='forward', command=self._forward_cmd)
        self._menu.add_command(label='backward', command=self._backward_cmd)
        self._tree.bind('<Button-3>', self._popup_menu)
        self._tree.bind('<FocusOut>', lambda e: self._tree.selection_set([]))
        self._have_changed = False
        self._size_after_id = self._tree.after(0, self.set_size)

    def set_size(self):
        self._size_after_id = None
        if not self._tree.winfo_exists():
            return
        length = self._tree.winfo_width()
        if length <= 1:
            self._size_after_id = self._tree.after(50, self.set_size)
            return
        col_width = max(length // len(self._titles), 20)
        for title in self._titles:
            self._tree.column(title, width=col_width)

    @property
    def have_changed(self):
        return self._have_changed

    @have_changed.setter
    def have_changed(self, value):
        self._have_changed = value

    @property
    def children(self):
        return self._tree.get_children()

    @property
    def selection(self):
        return self._tree.selection()

    def _popup_menu(self, event):
        clicked = self._tree.identify_row(event.y)
        if clicked and clicked not in self.selection:
            self._tree.selection_set((clicked,))
        iids = self.selection
        children = self.children
        if not children or not iids:
            return
        first, last = children[0], children[-1]
        self._menu.entryconfig('forward', state='disable' if first in iids else 'normal')
        self._menu.entryconfig('backward', state='disable' if last in iids else 'normal')
        self._menu.tk_popup(event.x_root, event.y_root)

    def _remove_cmd(self):
        sel = self.selection
        if sel:
            self._tree.delete(*sel)

    def _switch_pos(self, first, second):
        first_row, second_row = self._tree.item(first), self._tree.item(second)
        first_value, first_tag = first_row['values'], first_row['tags']
        second_value, second_tag = second_row['values'], second_row['tags']
        self._tree.item(first, values=second_value, tags=second_tag)
        self._tree.item(second, values=first_value, tags=first_tag)

    def _forward_cmd(self):
        children = self.children
        selected = set(self.selection)
        iids = [c for c in children if c in selected]
        if not iids or not children or children[0] in iids:
            return
        index_by_iid = {c: idx for idx, c in enumerate(children)}
        new = []
        self._have_changed = True
        for iid in iids:
            i = index_by_iid[iid]
            prev_iid = children[i - 1]
            new.append(prev_iid)
            self._switch_pos(iid, prev_iid)
        self._tree.selection_set(new)

    def _backward_cmd(self):
        children = self.children
        selected = set(self.selection)
        iids = [c for c in reversed(children) if c in selected]
        if not iids or not children or children[-1] in iids:
            return
        index_by_iid = {c: idx for idx, c in enumerate(children)}
        new = []
        self._have_changed = True
        for iid in iids:
            i = index_by_iid[iid]
            next_iid = children[i + 1]
            new.append(next_iid)
            self._switch_pos(iid, next_iid)
        self._tree.selection_set(new)

    def add(self, line):
        return self._tree.insert('', tk.END, values=line)

    def delete(self):
        if self._size_after_id is not None:
            try:
                self._tree.after_cancel(self._size_after_id)
            except tk.TclError:
                pass
            self._size_after_id = None
        self._master.remove(self._frame)
        self._frame.destroy()


class FloatInputBox(Text):
    def __init__(self, master: tk.Misc, text: str, pos, from_, to, jump_by=1, color=Color.BLACK,
                 bg_color=DEF_TEXT_BG_COLOR, size=Default.TEXT_SIZE, on_change: Optional[Callable] = None,
                 create_widget=True):
        super(FloatInputBox, self).__init__(master, text, pos, color, bg_color, size, create_widget=False)
        self._from = from_
        self._to = to
        if create_widget:
            validate_cmd = (master.register(self.validate), '%d', '%i', '%P', '%s', '%S', '%v', '%V', '%W')
            self._widget = tk.Spinbox(master, from_=from_, to=to, increment=jump_by, fg=color, font=self._font, bd=0,
                                      bg=bg_color, validate='key', validatecommand=validate_cmd, wrap=True,
                                      command=on_change)
            self._set_text(text)

    def validate(self, action, index, value_if_allowed: str, prior_value, text, validation_type, trigger_type,
                 widget_name):
        if value_if_allowed:
            try:
                float(value_if_allowed)
            except ValueError:
                return False
        return True

    @property
    def value(self):
        v = self._widget.get()
        if v:
            return max(min(float(v), self._to), self._from)
        return None

    def _set_text(self, text: str):
        self._widget.delete(0, tk.END)
        self._widget.insert(0, text)


class IntInputBox(FloatInputBox):
    def __init__(self, master: tk.Misc, text: str, pos, from_, to, jump_by=1, color=Color.BLACK,
                 bg_color=DEF_TEXT_BG_COLOR, size=Default.TEXT_SIZE, on_change=None, create_widget=True):
        super(IntInputBox, self).__init__(master, text, pos, from_, to, jump_by, color, bg_color, size, on_change,
                                          create_widget=create_widget)

    def validate(self, action, index, value_if_allowed: str, prior_value, text, validation_type, trigger_type,
                 widget_name):
        if value_if_allowed:
            if value_if_allowed != value_if_allowed.strip() or value_if_allowed.startswith('+') or '_' in value_if_allowed:
                return False
            try:
                parsed = int(value_if_allowed)
            except ValueError:
                return False
            if self._from is not None and self._from >= 0 and parsed < 0:
                return False
            if self._to is not None and parsed > self._to:
                return False
        return True

    @property
    def value(self):
        v = self._widget.get()
        if v:
            return max(min(int(v), self._to), self._from)
        return None


class BoolInputBox(IntInputBox):
    def __init__(self, master: tk.Misc, text: str, pos, color=Color.BLACK, bg_color=DEF_TEXT_BG_COLOR,
                 size=Default.TEXT_SIZE, on_change=None):
        super(BoolInputBox, self).__init__(master, text, pos, None, None, 1, color, bg_color, size, on_change,
                                           create_widget=False)
        self._values = ('True', 'False')
        self._widget = tk.Spinbox(master, values=self._values, fg=color, font=self._font, bd=0,
                                  bg=bg_color, wrap=True, command=on_change)
        self._set_text(text)

    def _set_text(self, text: str):
        self._widget.config(state='normal')
        self._widget.delete(0, tk.END)
        self._widget.insert(0, text if text in self._values else 'False')
        self._widget.config(state='readonly')

    def validate(self, action, index, value_if_allowed: str, prior_value, text, validation_type, trigger_type,
                 widget_name):
        return value_if_allowed in self._values

    @property
    def value(self):
        v = self._widget.get()
        if v:
            return 1 if v == 'True' else 0
        return None
