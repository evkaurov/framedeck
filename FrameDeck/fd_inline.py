"""Text entry state for the inline timeline editors."""
import math
import fd_time
from fd_lang import tr


class NumberEdit:
    chars = '0123456789.-'

    def __init__(self, ch, index, value):
        self.ch = ch
        self.index = index
        self.text = str(value)
        self.caret = len(self.text)
        self.selected = True

    def key(self, name, ascii_text, ctrl, shift):
        """Apply a key and return commit, cancel, or None."""
        name = str(name or '').upper().replace(' ', '').replace('_', '')
        if name in ('ENTER', 'RETURN', 'NUMENTER', 'NUMPADENTER'):
            return 'commit'
        if name in ('ESC', 'ESCAPE'):
            return 'cancel'
        if ctrl:
            if name == 'A' or ascii_text in ('a', 'A', 1, '\x01'):
                self.selected = True
                self.caret = len(self.text)
            return None
        if name in ('LEFT', 'RIGHT', 'HOME', 'END'):
            if name == 'HOME':
                self.caret = 0
            elif name == 'END':
                self.caret = len(self.text)
            elif self.selected:
                self.caret = 0 if name == 'LEFT' else len(self.text)
            else:
                self.caret = max(0, min(len(self.text), self.caret + (-1 if name == 'LEFT' else 1)))
            self.selected = False
            return None
        if name in ('BACKSPACE', 'BACK', 'DELETE', 'DEL'):
            if self.selected:
                self.text, self.caret, self.selected = '', 0, False
            elif name in ('BACKSPACE', 'BACK'):
                if self.caret:
                    self.text = self.text[:self.caret-1] + self.text[self.caret:]
                    self.caret -= 1
            else:
                self.text = self.text[:self.caret] + self.text[self.caret+1:]
            return None
        if isinstance(ascii_text, int):
            ascii_text = chr(ascii_text) if 32 <= ascii_text <= 126 else ''
        char = ascii_text if isinstance(ascii_text, str) and len(ascii_text) == 1 else ''
        char = self.alias(char)
        if char and char not in self.chars:
            char = ''
        if not char:
            key = name
            for prefix in ('NUMPAD', 'NUM', 'KP'):
                if key.startswith(prefix):
                    key = key[len(prefix):]
                    break
            if len(key) == 1 and key in '0123456789':
                char = key
            else:
                char = {'DECIMAL': '.', 'DOT': '.', 'COMMA': '.', 'SUBTRACT': '-',
                        'MINUS': '-', 'PERIOD': '.', 'ADD': '+', 'PLUS': '+'}.get(key, '')
                char = self.alias(char)
        if not char or char not in self.chars:
            return None
        text = '' if self.selected else self.text
        caret = 0 if self.selected else self.caret
        candidate = text[:caret] + char + text[caret:]
        if not self.allowed(candidate):
            return None
        self.text = candidate
        self.caret = caret + 1
        self.selected = False
        return None

    @staticmethod
    def alias(char):
        return '.' if char == ',' else char

    def allowed(self, text):
        # Allow incomplete numbers while typing.
        return text.count('.') <= 1 and '-' not in text[1:]

    def value(self):
        try:
            value = float(self.text.replace(',', '.'))
        except (TypeError, ValueError):
            raise ValueError(tr('Enter a valid number.')) from None
        if not math.isfinite(value):
            raise ValueError(tr('The number must be finite.'))
        return value


class TimeEdit(NumberEdit):
    """Current time field. Accepts a frame, a timecode or a signed offset."""
    chars = '0123456789:+-'

    def __init__(self, text):
        super().__init__(None, 0, text)
        self.initial = self.text

    @staticmethod
    def alias(char):
        return ':' if char in (';', '.', ',') else char

    def allowed(self, text):
        return text.count(':') <= 3 and not any(sign in text[1:] for sign in '+-')

    def frame(self, fps, now):
        """Return the entered frame, or None when nothing was changed."""
        if self.text in ('', self.initial):
            return None
        try:
            return fd_time.parse(self.text, fps, now)
        except ValueError:
            raise ValueError(tr('Enter a frame, a timecode or an offset such as +10.')) from None
