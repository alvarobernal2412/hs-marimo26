"""Searchable activity checkboxes with explicit submission."""

from pathlib import Path

import anywidget
import traitlets


class ActivityPicker(anywidget.AnyWidget):
    _esm = Path(__file__).with_suffix(".js")
    _css = Path(__file__).with_suffix(".css")

    options = traitlets.List(traitlets.Tuple(traitlets.Unicode(), traitlets.Unicode())).tag(sync=True)
    selected = traitlets.List(traitlets.Unicode()).tag(sync=True)
    selection_targets = traitlets.List(traitlets.Unicode()).tag(sync=True)
