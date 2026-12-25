"""Test reveal without Cinema 4D."""
import ast
from pathlib import Path
import unittest


def load_reveal():
    path = Path(__file__).resolve().parents[1] / 'FrameDeck' / 'fd_model.py'
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    model = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Model')
    method = next(n for n in model.body if isinstance(n, ast.FunctionDef) and n.name == 'reveal')
    scope = {'uid': lambda obj: obj, 'NAMES': {'P': 'Position'}, 'FROZEN': ('A',)}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                 str(path), 'exec'), scope)
    return scope['reveal']


class Channel:
    def __init__(self, animated=False, value=0):
        self.animated, self.value = animated, value

    def tracks(self):
        return [self.animated]

    def values(self):
        return [self.value]

    def visible(self):
        return True


class Model:
    reveal = load_reveal()

    def __init__(self):
        self.expanded = {}
        self.data = {
            'animated': {'P': Channel(True), 'R': Channel()},
            'still': {'P': Channel(), 'R': Channel()},
            'changed': {'P': Channel(), 'R': Channel(value=2)},
        }
        self.focus = None

    def active(self, all_if_none=False):
        return list(self.data) if all_if_none else []

    def chans(self, obj):
        return self.data[obj]

    def opened(self, obj):
        return self.expanded.get(obj, set())

    def refresh(self):
        pass


class RevealTests(unittest.TestCase):
    def test_u_toggles_with_unanimated_objects(self):
        m = Model()
        m.reveal('U')
        self.assertEqual(m.expanded['animated'], {'P'})
        m.reveal('U')
        self.assertFalse(m.expanded['animated'])
        m.reveal('U')
        self.assertEqual(m.expanded['animated'], {'P'})

    def test_uu_and_position(self):
        m = Model()
        m.reveal('UU')
        self.assertEqual(m.expanded['changed'], {'R'})
        m.reveal('UU')
        self.assertFalse(m.expanded['changed'])
        m.reveal('P')
        self.assertTrue(all(groups == {'P'} for groups in m.expanded.values()))
        m.reveal('P')
        self.assertTrue(all(not groups for groups in m.expanded.values()))

    def test_force_and_add(self):
        m = Model()
        m.reveal('P', force=True)
        m.reveal('U', add=True, force=True)
        self.assertEqual(m.expanded['still'], {'P'})
        self.assertEqual(m.expanded['animated'], {'P'})


if __name__ == '__main__':
    unittest.main()
