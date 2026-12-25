"""tr() translates text. A local variable with that name breaks the whole function."""
import ast
from pathlib import Path


def run():
    for path in sorted((Path(__file__).resolve().parents[1]/'FrameDeck').glob('*.py*')):
        if path.suffix not in ('.py', '.pyp'): continue
        tree = ast.parse(path.read_text(encoding='utf8'))
        for function in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Lambda))):
            nodes = list(ast.walk(function))
            called = any(isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'tr' for n in nodes)
            stored = [n.lineno for n in nodes if isinstance(n, ast.Name) and n.id == 'tr' and isinstance(n.ctx, ast.Store)]
            stored += [n.lineno for n in nodes if isinstance(n, ast.arg) and n.arg == 'tr']
            assert not (called and stored), (path.name, stored)


if __name__ == '__main__':
    run()
