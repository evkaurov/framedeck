"""Exercise Area pointer methods without importing Cinema 4D."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


C = SimpleNamespace(**{name: name for name in (
    'BFM_INPUT_X', 'BFM_INPUT_Y', 'BFM_INPUT_CHANNEL', 'BFM_INPUT_VALUE',
    'BFM_INPUT_MOUSE', 'BFM_INPUT_MOUSELEFT', 'MOUSEDRAGFLAGS_DONTHIDEMOUSE',
    'MOUSEDRAGRESULT_CONTINUE', 'MOUSEDRAGRESULT_FINISHED', 'MOUSEDRAGRESULT_ESCAPE'
)})


class Container(dict):
    def GetInt32(self, key):
        return self.get(key, 0)

    def SetInt32(self, key, value):
        self[key] = value


C.BaseContainer = Container


def load_methods():
    source = Path(__file__).resolve().parents[1] / 'FrameDeck' / 'fd_panel.py'
    tree = ast.parse(source.read_text(encoding='utf-8-sig'), filename=str(source))
    area = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Area')
    methods = [node for node in area.body if isinstance(node, ast.FunctionDef)
               and node.name in ('point', 'drag')]
    if len(methods) != 2:
        raise AssertionError('Area must define point and drag')
    module = ast.fix_missing_locations(ast.Module(body=methods, type_ignores=[]))
    namespace = {'c': C}
    exec(compile(module, str(source), 'exec'), namespace)
    return namespace


METHODS = load_methods()


class FakeArea:
    point = METHODS['point']
    drag = METHODS['drag']

    def __init__(self, offset, states=(), relative=(), end=None):
        self.offset = offset
        self.states = iter(states)
        self.relative = iter(relative)
        self.end = end or C.MOUSEDRAGRESULT_FINISHED
        self.start = None
        self.redraws = 0

    def Global2Local(self, *args):
        return dict(zip(('x', 'y'), self.offset))

    def MouseDragStart(self, *args):
        self.start = args
        return True

    def MouseDrag(self):
        return next(self.relative)

    def MouseDragEnd(self):
        return self.end

    def GetInputState(self, device, channel, bc):
        assert device == C.BFM_INPUT_MOUSE
        assert channel == C.BFM_INPUT_MOUSELEFT
        x, y, value = next(self.states)
        bc.update({C.BFM_INPUT_X: x, C.BFM_INPUT_Y: y, C.BFM_INPUT_VALUE: value})
        return True

    def Redraw(self):
        self.redraws += 1


def message(x, y):
    return Container({C.BFM_INPUT_X: x, C.BFM_INPUT_Y: y,
                      C.BFM_INPUT_CHANNEL: C.BFM_INPUT_MOUSELEFT})


class PointerTests(unittest.TestCase):
    def test_stationary_click_and_one_pixel_jitter(self):
        for offset in ((-40, -554), (-3, -24), (-210, -83)):
            with self.subTest(offset=offset):
                area = FakeArea(offset, states=[(100, 600, 1), (101, 599, 0)],
                                relative=[(C.MOUSEDRAGRESULT_CONTINUE, *offset, Container()),
                                          (C.MOUSEDRAGRESULT_FINISHED, 0, 0, Container())])
                self.assertEqual(area.drag(message(100, 600), self.fail), (0, 0))
                self.assertEqual(area.redraws, 0)

    def test_local_coordinates(self):
        self.assertEqual(FakeArea((-40, -554)).point(message(100, 600)), (60, 46))
        self.assertEqual(FakeArea((0, 0)).point(message(100, 600)), (100, 600))
        self.assertEqual(FakeArea((-3, -24)).point(message(100, 600)), (97, 576))

    def test_absolute_drag_ignores_relative_noise(self):
        cont, done = C.MOUSEDRAGRESULT_CONTINUE, C.MOUSEDRAGRESULT_FINISHED
        area = FakeArea((-40, -554),
                        states=[(105, 603, 1), (120, 595, 1), (125, 590, 0)],
                        relative=[(cont, -900, 700, Container()),
                                  (cont, -15, 8, Container()), (done, 0, 0, Container())])
        updates = []
        result = area.drag(message(100, 600), lambda x, y: updates.append((x, y)))
        self.assertEqual(area.start[:3], (C.BFM_INPUT_MOUSELEFT, 60, 46))
        self.assertIn((5, 3), updates)
        self.assertIn((20, -5), updates)
        self.assertEqual(result, (25, -10))

    def test_escape_cancels(self):
        escape = C.MOUSEDRAGRESULT_ESCAPE
        area = FakeArea((0, 0), relative=[(escape, 0, 0, Container())], end=escape,
                        states=[(100, 600, 0)])
        self.assertIsNone(area.drag(message(100, 600), lambda x, y: None))


if __name__ == '__main__':
    unittest.main()
