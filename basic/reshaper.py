import functools
import string
import tkinter as tk


def is_both(char):
    return char == ' ' or '0' <= char <= '9' or char in string.punctuation


def is_hebrew(char):
    return 'א' <= char <= 'ת' or is_both(char)


def is_english(char):
    return 'a' <= char <= 'z' or 'A' <= char <= 'Z' or is_both(char)


def move_punctuations(s: str):
    if not s:
        return s
    punct_and_space = string.punctuation + ' '
    start_spaces = ''
    for char in s:
        if char in punct_and_space:
            start_spaces += char
        else:
            break
    if len(start_spaces) == len(s):
        return s[::-1]
    end_spaces = ''
    for char in reversed(s):
        if char in punct_and_space:
            end_spaces += char
        else:
            break
    middle = s[len(start_spaces):len(s) - len(end_spaces)]
    return end_spaces + middle + start_spaces


@functools.lru_cache(maxsize=8192)
def _reshape_single_line(text: str) -> str:
    breaks = []
    is_current_hebrew = not is_english(text[0])
    contain_hebrew = is_current_hebrew
    current_text = ''

    for char in text:
        if is_current_hebrew:
            if is_hebrew(char):
                current_text += char
            else:
                breaks.append((current_text, is_current_hebrew))
                current_text = char
                is_current_hebrew = False
        else:
            if is_english(char):
                current_text += char
            else:
                breaks.append((current_text, is_current_hebrew))
                current_text = char
                is_current_hebrew = True
                contain_hebrew = True
    breaks.append((current_text, is_current_hebrew))
    breaks = breaks[::-1]

    if contain_hebrew:
        for i in range(len(breaks)):
            part, is_heb = breaks[i]
            part = move_punctuations(part)
            breaks[i] = (part, is_heb)
    return ''.join([part for part, _ in breaks])


def hebrew_reshaper(text: str) -> str:
    if '\n' not in text:
        if not text or (text.isascii() and text.isprintable()):
            return text
        return _reshape_single_line(text)

    new_strings = []
    for part in text.split('\n'):
        if not part or (part.isascii() and part.isprintable()):
            new_strings.append(part)
        else:
            new_strings.append(_reshape_single_line(part))
    return '\n'.join(new_strings)


def main():
    root = tk.Tk()
    text = '-=-=asdf82this is full english!@#'
    text = hebrew_reshaper(text)
    label = tk.Label(root, text=text)
    label.pack(fill=tk.BOTH)
    root.mainloop()


if __name__ == '__main__':
    main()
