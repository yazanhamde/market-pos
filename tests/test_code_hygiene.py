import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCES = [p for p in ROOT.rglob("*.py") if not {"tests", "build", "dist", ".venv"} & set(p.parts)]


def tree(path):
    return ast.parse(path.read_text(encoding="utf-8"))


def test_no_function_is_defined_twice():
    for path in SOURCES:
        names = [n.name for n in tree(path).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
        assert len(names) == len(set(names)), path


def test_no_unused_imports():
    for path in SOURCES:
        module = tree(path)
        used = {n.id for n in ast.walk(module) if isinstance(n, ast.Name)}
        exported = set()
        for node in module.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "__all__" for t in node.targets):
                exported = set(ast.literal_eval(node.value))
        for node in ast.walk(module):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    name = (alias.asname or alias.name).split(".")[0]
                    assert name in used | exported, f"{path.name}: {name}"
