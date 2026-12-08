from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Literal, overload

from ._labeled import QLabeledDoubleSlider

if TYPE_CHECKING:
    from qtpy.QtCore import Qt
    from qtpy.QtWidgets import QWidget

# A string representing the slider position to value transfer function.
# Currently "log", "log_zero" and "power" are supported.
Mapping = Literal["log", "log_zero", "power"]


def _check_mapping(mapping: str) -> None:
    if mapping not in ("log", "log_zero", "power"):
        raise ValueError(
            f"mapping must be 'log', 'log_zero' or 'power', not {mapping!r}"
        )


def _check_exponent(exponent: float) -> None:
    if exponent <= 0:
        raise ValueError("exponent must be greater than 0")


def _check_minimum(mapping: str, minimum: float) -> None:
    if mapping == "log" and minimum <= 0:
        raise ValueError("with 'log' mapping the minimum must be greater than 0")
    if mapping == "log_zero" and minimum != 0:
        raise ValueError(
            "with 'log_zero' mapping the minimum must be 0 "
            "(setLogStart sets where the log part starts)"
        )


class QLabeledMappedSlider(QLabeledDoubleSlider):
    """A labeled float slider whose value follows a non-linear curve.

    The handle moves evenly along the slider, while the value it represents
    follows ``mapping``. Below, ``p`` is the handle position, from 0 at the
    left to 1 at the right.

    ``"log"``: ``value = minimum * (maximum / minimum) ** p``

    Each decade gets the same room on the slider. With a range of 1 to 100,
    the middle of the slider is 10. The minimum must be greater than 0.

    ``"log_zero"``: like ``"log"``, but the far left of the slider is 0

    For settings where 0 means "off". The minimum must be 0, and ``setLogStart``
    sets where the log part starts (default: maximum / 1000). With a range of
    0 to 1 and a log start of 0.001, the far left is 0 and the rest of the
    slider runs from 0.001 to 1 as with ``"log"``. Values between 0 and the log
    start become the log start. Switching a ``"log"`` slider to ``"log_zero"``
    keeps its range as the log part and adds 0 at the far left.

    ``"power"``: ``value = minimum + (maximum - minimum) * p ** exponent``

    With a range of 0 to 1000, the middle of the slider is 500 for
    ``exponent=1`` (a normal linear slider) and 250 for ``exponent=2``.
    Larger exponents give finer control near the minimum, which can be 0.

    With ``"log"`` and ``"log_zero"`` the label shows the low end of the log
    part to 2 significant digits (4 decimals for 0.001), until ``setDecimals``
    is called.
    """

    # Set here, not in __init__: the parent's __init__ already calls our methods,
    # and missing attributes would be looked up on the inner slider instead.
    _mapping: Mapping = "log"
    _exponent: float = 3.0
    _mapped_minimum: float = 0.01
    _mapped_maximum: float = 1.0
    _mapped_value: float = 0.01
    _log_start: float | None = None  # None: maximum / 1000
    _auto_decimals: bool = True  # decimals follow the minimum until setDecimals

    @overload
    def __init__(self, parent: QWidget | None = ...) -> None: ...

    @overload
    def __init__(
        self, orientation: Qt.Orientation, parent: QWidget | None = ...
    ) -> None: ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # The parent forwards the inner slider's sliderMoved, which carries the
        # handle position (0 to 1). Emit the mapped value instead.
        self._slider.sliderMoved.disconnect()
        self._slider.sliderMoved.connect(self._on_slider_moved)
        self._auto_decimals = True  # the parent's __init__ called setDecimals(2)
        self._slider.setRange(0, 1)
        self._slider.setSingleStep(0.01)
        self._slider.setPageStep(0.1)
        self.setRange(0.01, 1.0)

    def mapping(self) -> Mapping:
        """The mapping: "log", "log_zero" or "power"."""
        return self._mapping

    def setMapping(self, mapping: Mapping) -> None:
        """Set the mapping: "log", "log_zero" or "power"."""
        _check_mapping(mapping)
        minimum = self._mapped_minimum
        if mapping == "log_zero" and minimum != 0:
            # 0 goes at the far left; a minimum above 0 becomes the log start
            if minimum > 0 and self._log_start is None:
                self._log_start = minimum
            minimum = 0.0
        elif mapping == "log" and self._mapping == "log_zero":
            minimum = self.logStart()  # drop the 0, keep the log part
        _check_minimum(mapping, minimum)
        self._mapping = mapping
        # sets the label, and clamps the value to what the mapping allows
        self.setRange(minimum, self._mapped_maximum)

    def logStart(self) -> float:
        """Where the log part of a ``"log_zero"`` slider starts."""
        if self._log_start is None:
            return self._mapped_maximum / 1000
        return min(self._log_start, self._mapped_maximum)

    def setLogStart(self, start: float) -> None:
        """Set where the log part of a ``"log_zero"`` slider starts."""
        if start <= 0:
            raise ValueError("the log start must be greater than 0")
        self._log_start = float(start)
        self.setRange(self._mapped_minimum, self._mapped_maximum)

    def exponent(self) -> float:
        """The exponent of the "power" mapping (default 3)."""
        return self._exponent

    def setExponent(self, exponent: float) -> None:
        """Set the exponent of the "power" mapping; it must be greater than 0."""
        _check_exponent(exponent)
        self._exponent = float(exponent)
        self._moveHandleToValue()

    def minimum(self) -> float:  # type: ignore[override]
        return self._mapped_minimum

    def maximum(self) -> float:  # type: ignore[override]
        return self._mapped_maximum

    def setMinimum(self, minimum: float) -> None:
        self.setRange(minimum, max(minimum, self._mapped_maximum))

    def setMaximum(self, maximum: float) -> None:
        self.setRange(min(self._mapped_minimum, maximum), maximum)

    def setRange(self, minimum: float, maximum: float) -> None:
        _check_minimum(self._mapping, minimum)
        self._mapped_minimum = float(minimum)
        self._mapped_maximum = float(max(minimum, maximum))
        self._updateDecimals()
        self._label.setRange(self._mapped_minimum, self._mapped_maximum)
        old_value = self._mapped_value
        self._mapped_value = self._clamp(old_value)
        self._moveHandleToValue()
        self.rangeChanged.emit(self._mapped_minimum, self._mapped_maximum)
        if self._mapped_value != old_value:
            self.valueChanged.emit(self._mapped_value)

    def setDecimals(self, prec: int) -> None:
        self._auto_decimals = False
        super().setDecimals(prec)

    def value(self) -> float:
        return self._mapped_value

    def setValue(self, value: float) -> None:
        value = self._clamp(value)
        if value == self._mapped_value:
            return
        self._mapped_value = value
        self._moveHandleToValue()
        self.valueChanged.emit(value)

    def _updateDecimals(self) -> None:
        # With a log mapping small values need more than the default 2 decimals,
        # or the label shows 0.00 and pressing Enter in it changes the value.
        if self._auto_decimals and self._mapping != "power" and self._low() > 0:
            decimals = max(2, 1 - math.floor(math.log10(self._low())))
            super().setDecimals(decimals)

    def _low(self) -> float:
        # the low end of the curve: the log start for "log_zero", else the minimum
        return self.logStart() if self._mapping == "log_zero" else self._mapped_minimum

    def _clamp(self, value: float) -> float:
        value = float(value)
        if self._mapping == "log_zero" and value <= 0:
            return 0.0
        return min(max(value, self._low()), self._mapped_maximum)

    def _toValue(self, position: float) -> float:
        lo, hi = self._low(), self._mapped_maximum
        if self._mapping == "power":
            return float(lo + (hi - lo) * position**self._exponent)
        if self._mapping == "log_zero" and position <= 0:
            return 0.0
        if hi <= lo:
            return hi
        return float(lo * (hi / lo) ** position)

    def _toPosition(self, value: float) -> float:
        lo, hi = self._low(), self._mapped_maximum
        if hi <= lo or (self._mapping == "log_zero" and value <= 0):
            return 0.0
        if self._mapping == "power":
            return float(((value - lo) / (hi - lo)) ** (1 / self._exponent))
        return math.log(value / lo) / math.log(hi / lo)

    def _moveHandleToValue(self) -> None:
        self._label.setValue(self._mapped_value)
        # Move the handle without triggering _on_slider_value_changed, which
        # would replace the exact value with one recomputed from the position.
        blocked = self._slider.blockSignals(True)
        self._slider.setValue(self._toPosition(self._mapped_value))
        self._slider.blockSignals(blocked)
        self._slider.update()

    def _on_slider_value_changed(self, position: Any) -> None:
        self._mapped_value = self._toValue(position)
        self._label.setValue(self._mapped_value)
        self.valueChanged.emit(self._mapped_value)

    def _on_slider_moved(self, position: float) -> None:
        self.sliderMoved.emit(self._toValue(position))

    def _on_slider_range_changed(self, min_: float, max_: float) -> None:
        # The inner slider's range is always 0 to 1; setRange emits the real one.
        pass

    def _setValue(self, value: float) -> None:
        self.setValue(value)
