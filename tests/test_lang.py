"""Both panel languages are complete and switch without a restart."""
import ast
from pathlib import Path
import re

import fd_lang


def _sources():
    root = Path(fd_lang.__file__).resolve().parent
    for path in [*root.glob('fd_*.py'), root/'FrameDeck.pyp']:
        if path.name != 'fd_lang.py':
            yield path.name, ast.parse(path.read_text(encoding='utf8'))


def run():
    texts = set()
    for name, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                texts.add(node.value)
                # The menu entry that turns Russian on is the only Russian text in the code.
                if re.search('[А-Яа-яЁё]', node.value):
                    assert node.value == 'Русские подсказки', (name, node.value)
    assert not set(fd_lang.RUSSIAN)-texts, set(fd_lang.RUSSIAN)-texts
    saved = fd_lang.russian
    try:
        fd_lang.russian = False
        assert fd_lang.tr('Marker') == 'Marker' and fd_lang.tr(None) is None
        fd_lang.russian = True
        assert fd_lang.tr('Marker') == 'Маркер' and fd_lang.tr('Solo') == 'Solo'
        import fd_draw
        latin = {k for k, v in fd_draw.TIPS.items() if fd_lang.tr(v) == v}
        assert latin <= {'solo', 'graph', 'left', 'right', 'label', 'work', 'ease', 'ease_in', 'ease_out',
                         'hold', 'linear', *fd_draw.PRESETS}, latin
    finally:
        fd_lang.russian = saved


if __name__ == '__main__':
    run()
