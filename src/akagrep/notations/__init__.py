"""The notations that akagrep knows. Every file in this folder is found automatically."""

import importlib
import pkgutil
from typing import Any

from akagrep.notation import Kind, Notation


def load_notations() -> dict[str, Notation[Any]]:
    """Import every module in this folder and return their notations by module name."""
    notations: dict[str, Notation[Any]] = {}
    kinds: dict[str, Kind[Any]] = {}
    for info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f"{__name__}.{info.name}")
        notation = getattr(module, "NOTATION", None)
        if not isinstance(notation, Notation):
            raise TypeError(f"{module.__file__} has to define NOTATION = Notation(...)")
        if kinds.setdefault(notation.kind.name, notation.kind) is not notation.kind:
            raise TypeError(
                f"{module.__file__} defines the kind {notation.kind.name!r} a second time, "
                "import the existing one instead"
            )
        notations[info.name] = notation
    return notations
