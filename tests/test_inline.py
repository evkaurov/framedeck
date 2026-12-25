"""Standalone tests for numeric inline editing."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'FrameDeck'))
from fd_inline import NumberEdit, TimeEdit


class InlineTests(unittest.TestCase):
    def test_typing_and_commit(self):
        ch = object()
        e = NumberEdit(ch, 2, 12)
        self.assertIs(e.ch, ch)
        self.assertEqual(e.index, 2)
        self.assertTrue(e.selected)
        for key, char in [('SUBTRACT', 0), ('NUMPAD1', 0), ('COMMA', ','),
                          ('NUMPAD5', 0)]:
            self.assertIsNone(e.key(key, char, False, False))
        self.assertEqual(e.value(), -1.5)
        self.assertEqual(e.key('ENTER', '', False, False), 'commit')
        self.assertEqual(e.key('ESC', '', False, False), 'cancel')

    def test_caret_and_deletion(self):
        e = NumberEdit(None, 0, 123)
        e.key('LEFT', '', False, False)
        self.assertEqual(e.caret, 0)
        e.key('DELETE', '', False, False)
        self.assertEqual(e.text, '23')
        e.key('RIGHT', '', False, False)
        e.key('BACKSPACE', '', False, False)
        self.assertEqual((e.text, e.caret), ('3', 0))
        e.key('A', '', True, False)
        self.assertTrue(e.selected)
        e.key('NUMPAD9', 0, False, False)
        self.assertEqual(e.value(), 9)

    def test_invalid_and_nonfinite(self):
        e = NumberEdit(None, 0, 1)
        e.key('MINUS', '-', False, False)
        with self.assertRaises(ValueError):
            e.value()
        e.text = 'nan'
        with self.assertRaises(ValueError):
            e.value()
        e.text = '1e999'
        with self.assertRaises(ValueError):
            e.value()

    def test_duplicate_decimal_rejected(self):
        e = NumberEdit(None, 0, 1)
        for char in '1.2.3':
            e.key(char, char, False, False)
        self.assertTrue(math.isclose(e.value(), 1.23))


class TimeInlineTests(unittest.TestCase):
    def typed(self, text, start='0:00:01:00'):
        e = TimeEdit(start)
        for char in text:
            e.key(char, char, False, char in ':+')
        return e

    def test_initial_text_is_selected_and_means_no_change(self):
        e = TimeEdit('-0:00:01:00')
        self.assertTrue(e.selected)
        self.assertIsNone(e.frame(25, -25))
        e.key('DELETE', '', False, False)
        self.assertIsNone(e.frame(25, -25))

    def test_frame_timecode_and_offsets(self):
        self.assertEqual(self.typed('48').frame(25, 10), 48)
        self.assertEqual(self.typed('00048').frame(25, 10), 48)
        self.assertEqual(self.typed('0:00:02:05').frame(25, 10), 55)
        self.assertEqual(self.typed('2;05').frame(25, 10), 55)
        self.assertEqual(self.typed('+10').frame(25, 40), 50)
        self.assertEqual(self.typed('-10').frame(25, 40), 30)
        e = TimeEdit('00000')
        e.key('ADD', '', False, False)
        e.key('NUMPAD7', '', False, False)
        self.assertEqual(e.frame(25, 1), 8)

    def test_invalid_input(self):
        self.assertEqual(self.typed('1a2').text, '12')
        self.assertEqual(self.typed('1+2').text, '12')
        for text in ('0:99', '+', '1::2'):
            with self.assertRaises(ValueError):
                self.typed(text).frame(25, 0)

    def test_commit_and_cancel(self):
        e = self.typed('9')
        self.assertEqual(e.key('ENTER', '', False, False), 'commit')
        self.assertEqual(e.key('ESC', '', False, False), 'cancel')


if __name__ == '__main__':
    unittest.main()
