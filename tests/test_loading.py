import sys
import types

import pytest

from akagrep import notations
from akagrep.notation import Kind, Notation


@pytest.fixture
def folder(monkeypatch):
    """Replace the folder of notations with modules that a test provides."""

    def replace(**modules):
        for name, content in modules.items():
            module = types.ModuleType(f"akagrep.notations.{name}")
            module.__file__ = f"{name}.py"
            module.__dict__.update(content)
            monkeypatch.setitem(sys.modules, module.__name__, module)
        found = [types.SimpleNamespace(name=name) for name in modules]
        monkeypatch.setattr("pkgutil.iter_modules", lambda path: found)

    return replace


def toy(kind):
    return {"NOTATION": Notation(kind, lambda string: [], {}, pattern="toy")}


def test_a_file_without_a_notation_is_an_error(folder):
    folder(broken={})
    with pytest.raises(TypeError, match=r"broken\.py has to define NOTATION"):
        notations.load_notations()


def test_two_files_cannot_define_the_same_kind(folder):
    path = Kind[str]("path")
    folder(first=toy(path), second=toy(path))
    assert list(notations.load_notations()) == ["first", "second"]
    folder(first=toy(path), second=toy(Kind[str]("path")))
    with pytest.raises(TypeError, match=r"second\.py defines the kind 'path' a second time"):
        notations.load_notations()
