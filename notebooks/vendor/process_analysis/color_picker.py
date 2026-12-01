"""Visual activity color editor, embedded in Marimo via AnyWidget."""

from pathlib import Path

import anywidget
import traitlets


class ColorPicker(anywidget.AnyWidget):
    """Keep each activity's applied color when its editor is hidden."""

    _esm = Path(__file__).with_suffix(".js")
    _css = Path(__file__).with_suffix(".css")

    color = traitlets.Unicode("#000000").tag(sync=True)
    default_color = traitlets.Unicode("#000000").tag(sync=True)

    def __deepcopy__(self, memo):
        # Marimo dictionaries clone their children; widgets need fresh comms.
        clone = type(self)(color=self.color, default_color=self.default_color)
        memo[id(self)] = clone
        return clone
