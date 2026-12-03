from __future__ import annotations

import importlib
import pkgutil
import re
import runpy
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

import superqt

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot

DOCS = Path(__file__).parent.parent / "docs"
MODULES = ["superqt"] + [
    f"superqt.{m.name}"
    for m in pkgutil.iter_modules(superqt.__path__)
    if not m.name.startswith("_") and m.name != "qtcompat"  # (deprecated)
]
# objects that get an mkdocstrings section (and so an anchor, and an inventory entry)
MACROS = runpy.run_path(str(DOCS / "_macros.py")) if DOCS.exists() else {}
DIRECTIVE = re.compile(r"^::: *([\w.]+)|show_members\(['\"]([\w.]+)['\"]\)", re.M)


def _resolve(path: str) -> Any:
    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        with suppress(ModuleNotFoundError):
            obj = importlib.import_module(".".join(parts[:i]))
            for part in parts[i:]:
                obj = getattr(obj, part)
            return obj
    raise ImportError(path)


def _documented() -> list[Any]:
    objects = []
    for md in DOCS.rglob("*.md"):
        for path in filter(None, sum(DIRECTIVE.findall(md.read_text()), ())):
            with suppress(ImportError):  # (optional dependencies)
                objects.append(_resolve(path))
    return objects


@pytest.mark.skipif(not DOCS.exists(), reason="docs/ not available")
@pytest.mark.parametrize("module", MODULES)
def test_public_names_have_api_docs(module: str) -> None:
    mod = pytest.importorskip(module)
    documented = _documented()
    missing = [
        name
        for name in mod.__all__
        if not any(getattr(mod, name) is obj for obj in documented)
    ]
    assert not missing, f"no `:::` or `show_members` in docs/ for {module}: {missing}"

    # ... and is listed: in the widget gallery or the utilities index
    pages = ("widgets/index.md", "utilities/index.md")
    lists = "".join((DOCS / page).read_text() for page in pages)
    unlisted = [name for name in mod.__all__ if not re.search(rf"\b{name}\b", lists)]
    assert not unlisted, f"not listed in the widget or utilities index: {unlisted}"


SLIDERS = ["QDoubleSlider", "QRangeSlider", "QDoubleRangeSlider"]
SLIDERS += [f"QLabeled{name[1:]}" for name in SLIDERS]


@pytest.mark.skipif(not DOCS.exists(), reason="docs/ not available")
@pytest.mark.parametrize("name", SLIDERS)
def test_slider_signals_as_documented(qtbot: QtBot, name: str) -> None:
    """The signals that the API docs list (see `_public_signals`) emit those types."""
    cls = getattr(superqt, name)
    listed = MACROS["_public_signals"](cls)
    unused = MACROS["_renames"](cls)[1]  # (not listed: never emitted)
    slider = cls()
    qtbot.addWidget(slider)
    emitted: dict[str, tuple] = {}
    aliases = [alias for *_, alias in listed.values() if alias]
    for sig in [*listed, *aliases, *unused]:
        getattr(slider, sig).connect(lambda *a, s=sig: emitted.setdefault(s, a))

    slider.setRange(0, 200)
    slider.setValue((5, 50) if "Range" in name else 5)
    slider.setSliderDown(True)
    slider.setSliderPosition((6, 60) if "Range" in name else 6)

    for sig in ("valueChanged", "sliderMoved", "rangeChanged"):
        args, _, alias = listed[sig]
        assert [type(a).__name__ for a in emitted[sig]] == args.split(", ")
        assert not alias or emitted[alias] == emitted[sig]
    assert not emitted.keys() & unused
