import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_every_python_file_named_in_readme_exists():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    existing = {p.name for p in ROOT.rglob("*.py")}
    named = set(re.findall(r"\b(\w+\.py)\b", text))
    assert named and named <= existing, named - existing
