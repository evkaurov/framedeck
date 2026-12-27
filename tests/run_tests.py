"""All tests. Run this file from the Cinema 4D 2027 Script Manager."""
import importlib
from pathlib import Path
import sys

SUITES = ('time', 'keys', 'range', 'model', 'controls', 'retime', 'props', 'render', 'windows', 'hierarchy', 'presets', 'colors', 'draw', 'graph', 'lang', 'names', 'link', 'regressions')

def main():
    root = Path(__file__).resolve().parents[1]
    original = sys.path[:]
    try:
        sys.path[:0] = [str(root / 'tests'), str(root / 'FrameDeck')]
        for name in SUITES:
            mod = importlib.import_module('test_' + name)
            mod.run()
            print('PASS', name)
    finally:
        sys.path[:] = original

if __name__ == '__main__':
    main()
