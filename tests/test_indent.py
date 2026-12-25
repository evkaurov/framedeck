"""Check hierarchy indentation without importing Cinema 4D."""
import ast
from pathlib import Path
import unittest


def load_indent():
    path = Path(__file__).resolve().parents[1] / 'FrameDeck' / 'fd_draw.py'
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    method = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                  and n.name == 'hierarchy_indent')
    scope = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                 str(path), 'exec'), scope)
    return scope['hierarchy_indent']


class IndentTests(unittest.TestCase):
    def test_depth(self):
        indent = load_indent()
        for depth, expected in ((-1, 0), (0, 0), (1, 16), (2, 32), (3, 48)):
            with self.subTest(depth=depth):
                self.assertEqual(indent(depth, 300), expected)

    def test_available_width(self):
        indent = load_indent()
        for width, expected in ((180, 0), (206, 0), (210, 4), (230, 24), (254, 48)):
            with self.subTest(width=width):
                self.assertEqual(indent(3, width), expected)


if __name__ == '__main__':
    unittest.main()
