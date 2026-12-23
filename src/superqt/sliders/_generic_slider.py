"""Generic Sliders with internal python-based models.

This module reimplements most of the logic from qslider.cpp in python:
https://code.woboq.org/qt5/qtbase/src/widgets/widgets/qslider.cpp.html

This probably looks like tremendous overkill at first (and it may be!),
since a it's possible to achieve a very reasonable "float slider" by
scaling input float values to some internal integer range for the QSlider,
and converting back to float when getting `value()`.  However, one still
runs into overflow limitations due to the internal integer model.

In order to circumvent them, one needs to reimplement more and more of
the attributes from QSliderPrivate in order to have the slider behave
like a native slider (with all of the proper signals and options).
So that's what `_GenericSlider` is below.

`_GenericRangeSlider` is a variant that expects `value()` and
`sliderPosition()` to be a sequence of scalars rather than a single
scalar (with one handle per item), and it forms the basis of
QRangeSlider.
"""

import math
import os
import platform
import warnings
from enum import Enum
from typing import Any

from qtpy import QT_VERSION, QtGui
from qtpy.QtCore import QEvent, QPoint, QPointF, QRect, Qt, Signal
from qtpy.QtWidgets import (
    QApplication,
    QSlider,
    QStyle,
    QStyleOptionSlider,
    QStylePainter,
)


class Scale(Enum):
    Linear = "linear"
    Log = "log"
    Symlog = "symlog"


def _check_log_minimum(scale: Scale, minimum: float) -> None:
    if scale is Scale.Log and minimum <= 0:
        raise ValueError(
            f"A log scale needs a minimum greater than 0, not {minimum}. "
            "Use Scale.Symlog to include 0."
        )


SC_NONE = QStyle.SubControl.SC_None
SC_HANDLE = QStyle.SubControl.SC_SliderHandle
SC_GROOVE = QStyle.SubControl.SC_SliderGroove
SC_TICKMARKS = QStyle.SubControl.SC_SliderTickmarks

CC_SLIDER = QStyle.ComplexControl.CC_Slider
QOVERFLOW = 2**31 - 1

# Qt properties whose state these sliders keep in python.  Constructor keyword
# arguments for these (e.g. `minimum=10`) are taken out of the kwargs and applied
# with the python setters once that state is set up: in this order, so that the
# value is bounded by the final range.  Otherwise, PyQt would apply them with the
# C++ setters (bypassing that state), and PySide would call the python setters
# from inside `QSlider.__init__` (before that state exists).
_PY_PROPERTIES = (
    "minimum",
    "maximum",
    "singleStep",
    "pageStep",
    "tickInterval",
    "invertedAppearance",
    "sliderPosition",
    "value",
)


def _pop_py_properties(kwargs: dict[str, Any]) -> dict[str, Any]:
    """Remove the properties in `_PY_PROPERTIES` from `kwargs`, and return them."""
    return {name: kwargs.pop(name) for name in _PY_PROPERTIES if name in kwargs}


def _mac_patch_unneeded() -> bool:
    """Whether Qt is 6, which fixed QTBUG-98093 (in 6.2.3): if so, warn."""
    if not QT_VERSION or int(QT_VERSION.split(".")[0]) < 6:
        return False
    warnings.warn(
        "applyMacStylePatch() does nothing with Qt 6, which fixed the bug that it "
        "works around (QTBUG-98093). It will be removed with support for Qt 5.",
        DeprecationWarning,
        stacklevel=3,
    )
    return True


# a fix for https://bugreports.qt.io/browse/QTBUG-98093

MONTEREY_SLIDER_STYLES_FIX = """
/* MONTEREY_SLIDER_STYLES_FIX */

QSlider::groove {
    background: #DFDFDF;
    border: 1px solid #DBDBDB;
    border-radius: 2px;
}
QSlider::groove:horizontal {
    height: 2px;
    margin: 2px;
}
QSlider::groove:vertical {
    width: 2px;
    margin: 2px 0 6px 0;
}


QSlider::handle {
    background: white;
    border: 0.5px solid #DADADA;
    width: 19.5px;
    height: 19.5px;
    border-radius: 10.5px;
}
QSlider::handle:horizontal {
    margin: -10px -2px;
}
QSlider::handle:vertical {
    margin: -2px -10px;
}

QSlider::handle:pressed {
    background: #F0F0F0;
}

QSlider::sub-page:horizontal {
    background: #0981FE;
    border-radius: 2px;
    margin: 2px;
    height: 2px;
}
QSlider::add-page:vertical {
    background: #0981FE;
    border-radius: 2px;
    margin: 2px 0 6px 0;
    width: 2px;
}
""".strip()

# whether to use the MONTEREY_SLIDER_STYLES_FIX QSS hack
# for fixing sliders on macos>=12 with QT < 6
# https://bugreports.qt.io/browse/QTBUG-98093
# https://github.com/pyapp-kit/superqt/issues/74
USE_MAC_SLIDER_PATCH = (
    QT_VERSION
    and int(QT_VERSION.split(".")[0]) < 6
    and platform.system() == "Darwin"
    and int(platform.mac_ver()[0].split(".", maxsplit=1)[0]) >= 12
    and os.getenv("USE_MAC_SLIDER_PATCH", "0") not in ("0", "False", "false")
)


class _GenericSlider(QSlider):
    fvalueChanged = Signal(float)
    fsliderMoved = Signal(float)
    frangeChanged = Signal(float, float)

    MAX_DISPLAY = 5000

    Scale = Scale

    # default steps (class attributes, so that subclasses can change them without
    # overriding those set by `__init__`)
    _singleStep: float = 1.0
    _pageStep: float = 10.0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # (cast to the slider's type: int or float)
        self._minimum = self._type_cast(0)
        self._maximum = self._type_cast(99)
        self._value: float = self._type_cast(0)
        self._position: float = self._type_cast(0)
        self._offsetAccumulated = 0.0
        self._inverted_appearance = False
        self._blocktracking = False
        self._tickInterval = self._type_cast(0)
        self._pressedControl = SC_NONE
        self._hoverControl = SC_NONE
        self._hoverRect = QRect()
        self._clickOffset = 0.0

        # for keyboard nav
        self._repeatMultiplier = 1  # TODO
        # for wheel nav
        self._offset_accum = 0.0
        # fraction of total range to scroll when holding Ctrl while scrolling
        self._control_fraction = 0.04

        # initialize scale to linear, can also be log or symlog
        self._scale = Scale.Linear
        # set by setSymlogThreshold; if None, symlogThreshold() uses
        # max(|min|, |max|) / 1000
        self._symlog_threshold: float | None = None

        properties = _pop_py_properties(kwargs)
        super().__init__(*args, **kwargs)
        self._rename_signals()

        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setStyleSheet("")
        if USE_MAC_SLIDER_PATCH:
            self.applyMacStylePatch()
        self._setPyProperties(properties)

    def _setPyProperties(self, properties: dict[str, Any]) -> None:
        """Apply properties popped from the constructor kwargs with their setters."""
        for name, value in properties.items():
            getattr(self, f"set{name[0].upper()}{name[1:]}")(value)

    def _rename_signals(self) -> None:
        self.valueChanged = self.fvalueChanged
        self.sliderMoved = self.fsliderMoved
        self.rangeChanged = self.frangeChanged

    def applyMacStylePatch(self) -> None:
        """Apply a QSS patch to fix sliders on macos>=12 with QT < 6.

        see [FAQ](../faq.md#sliders-not-dragging-properly-on-macos-12) for more details.
        With Qt 6, which fixed that bug, it does nothing (and is deprecated).
        """
        if _mac_patch_unneeded():
            return
        self.setStyleSheet(MONTEREY_SLIDER_STYLES_FIX)

    # ###############  QtOverrides  #######################

    def value(self) -> float:  # type: ignore
        return self._value

    def setValue(self, value: float) -> None:
        value = self._bound(value)
        if self._value == value and self._position == value:
            return
        self._value = value
        if self._position != value:
            self._setPosition(value)
            if self.isSliderDown():
                self.sliderMoved.emit(self.sliderPosition())
        self.sliderChange(self.SliderChange.SliderValueChange)
        self.valueChanged.emit(self.value())

    def sliderPosition(self) -> float:  # type: ignore
        return self._position

    def setSliderPosition(self, pos: float) -> None:
        position = self._bound(pos)
        if position == self._position:
            return
        self._setPosition(position)
        self._doSliderMove()

    def singleStep(self) -> float:  # type: ignore
        return self._singleStep

    def setSingleStep(self, step: float) -> None:
        if step != self._singleStep:
            self._setSteps(step, self._pageStep)

    def pageStep(self) -> float:  # type: ignore
        return self._pageStep

    def setPageStep(self, step: float) -> None:
        if step != self._pageStep:
            self._setSteps(self._singleStep, step)

    def minimum(self) -> float:  # type: ignore
        return self._minimum

    def setMinimum(self, min: float) -> None:
        self.setRange(min, max(self._maximum, min))

    def maximum(self) -> float:  # type: ignore
        return self._maximum

    def setMaximum(self, max: float) -> None:
        self.setRange(min(self._minimum, max), max)

    def setRange(self, min: float, max_: float) -> None:
        _check_log_minimum(self._scale, min)
        oldMin, self._minimum = self._minimum, self._type_cast(min)
        oldMax, self._maximum = self._maximum, self._type_cast(max(min, max_))

        if oldMin != self._minimum or oldMax != self._maximum:
            self.sliderChange(self.SliderChange.SliderRangeChange)
            # Cast to float: rangeChanged is rebound to frangeChanged
            # (Signal(float, float)). On Windows + older PySide6, emitting a
            # Python int larger than C long (e.g. 10**11) raises OverflowError
            # even though the signal is typed as double. See #308.
            self.rangeChanged.emit(float(self._minimum), float(self._maximum))
            self.setValue(self._value)  # re-bound

    def scale(self) -> Scale:
        return self._scale

    def setScale(self, scale: Scale) -> None:
        scale = Scale(scale)
        _check_log_minimum(scale, self._minimum)
        self._scale = scale
        self.update()

    def symlogThreshold(self) -> float:
        """Symlog is about linear between -threshold and +threshold, and log outside."""
        if self._symlog_threshold is not None:
            return self._symlog_threshold
        return max(abs(self._minimum), abs(self._maximum)) / 1000 or 1.0

    def setSymlogThreshold(self, threshold: float | None) -> None:
        """Set the symlog threshold; None for the default, max(|min|, |max|) / 1000."""
        if threshold is not None and threshold <= 0:
            raise ValueError(f"The symlog threshold must be > 0, not {threshold}")
        self._symlog_threshold = threshold
        self.update()

    def tickInterval(self) -> float:  # type: ignore
        return self._tickInterval

    def setTickInterval(self, ts: float) -> None:
        self._tickInterval = max(0.0, ts)
        self.update()

    def invertedAppearance(self) -> bool:
        return self._inverted_appearance

    def setInvertedAppearance(self, inverted: bool) -> None:
        self._inverted_appearance = inverted
        self.update()

    def triggerAction(self, action: QSlider.SliderAction) -> None:
        self._blocktracking = True
        # other actions here
        # self.actionTriggered.emit(action)  # FIXME: type not working for all Qt
        self._blocktracking = False
        self.setValue(self._position)

    def initStyleOption(self, option: QStyleOptionSlider) -> None:
        option.initFrom(self)
        option.subControls = SC_NONE
        option.activeSubControls = SC_NONE
        option.orientation = self.orientation()
        option.tickPosition = self.tickPosition()
        option.upsideDown = (
            self.invertedAppearance()
            != (option.direction == Qt.LayoutDirection.RightToLeft)
            if self.orientation() == Qt.Orientation.Horizontal
            else not self.invertedAppearance()
        )
        # we use the upsideDown option instead
        option.direction = Qt.LayoutDirection.LeftToRight
        # option.sliderValue = self._value  # type: ignore
        # option.singleStep = self._singleStep  # type: ignore
        if self.orientation() == Qt.Orientation.Horizontal:
            option.state |= QStyle.StateFlag.State_Horizontal

        # scale style option to integer space
        option.minimum = 0
        option.maximum = self.MAX_DISPLAY
        option.tickInterval = self._to_qinteger_space(self._tickInterval)
        option.pageStep = self._to_qinteger_space(self._pageStep)
        option.singleStep = self._to_qinteger_space(self._singleStep)
        self._fixStyleOption(option)

    def event(self, ev: QEvent) -> bool:
        if ev.type() == QEvent.Type.WindowActivate:
            self.update()
        elif ev.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverMove):
            self._updateHoverControl(_event_position(ev))
        elif ev.type() == QEvent.Type.HoverLeave:
            self._hoverControl = SC_NONE
            lastHoverRect, self._hoverRect = self._hoverRect, QRect()
            self.update(lastHoverRect)
        return super().event(ev)

    def mousePressEvent(self, ev: QtGui.QMouseEvent) -> None:
        if self._minimum == self._maximum or ev.buttons() ^ ev.button():
            ev.ignore()
            return

        ev.accept()

        pos = _event_position(ev)

        # If the mouse button used is allowed to set the value
        if ev.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._updatePressedControl(pos)
            if self._pressedControl == SC_HANDLE:
                opt = self._styleOption
                sr = self.style().subControlRect(CC_SLIDER, opt, SC_HANDLE, self)
                offset = sr.center() - sr.topLeft()
                new_pos = self._pixelPosToRangeValue(self._pick(pos - offset))
                self.setSliderPosition(new_pos)
                self.triggerAction(QSlider.SliderAction.SliderMove)
                self.setRepeatAction(QSlider.SliderAction.SliderNoAction)

            self.update()
        # elif: deal with PageSetButtons
        else:
            ev.ignore()

        if self._pressedControl != SC_NONE:
            self.setRepeatAction(QSlider.SliderAction.SliderNoAction)
            self._setClickOffset(pos)
            self.update()
            self.setSliderDown(True)

    def mouseMoveEvent(self, ev: QtGui.QMouseEvent) -> None:
        # TODO: add pixelMetric(QStyle::PM_MaximumDragDistance, &opt, this);
        if self._pressedControl == SC_NONE:
            ev.ignore()
            return
        ev.accept()
        pos = self._pick(_event_position(ev))
        newPosition = self._pixelPosToRangeValue(pos - self._clickOffset)
        self.setSliderPosition(newPosition)

    def mouseReleaseEvent(self, ev: QtGui.QMouseEvent) -> None:
        if self._pressedControl == SC_NONE or ev.buttons():
            ev.ignore()
            return

        ev.accept()
        oldPressed = self._pressedControl
        self._pressedControl = SC_NONE
        self.setRepeatAction(QSlider.SliderAction.SliderNoAction)
        if oldPressed != SC_NONE:
            self.setSliderDown(False)
        self.update()

    def wheelEvent(self, e: QtGui.QWheelEvent) -> None:
        e.ignore()
        vertical = bool(e.angleDelta().y())
        delta = e.angleDelta().y() if vertical else e.angleDelta().x()
        if e.inverted():
            delta *= -1

        orientation = Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal
        if self._scrollByDelta(orientation, e.modifiers(), delta):
            e.accept()

    def paintEvent(self, ev: QtGui.QPaintEvent) -> None:
        painter = QStylePainter(self)
        opt = self._styleOption

        self._draw_groove_and_ticks(painter, opt, handle=True)

    # ###############  Implementation Details  #######################

    def _type_cast(self, val):
        return val

    def _setPosition(self, val):
        self._position = val

    def _bound(self, value: float) -> float:
        return self._type_cast(max(self._minimum, min(self._maximum, value)))

    def _fixStyleOption(self, option):
        option.sliderPosition = self._value_to_qinteger(self._position)
        option.sliderValue = self._value_to_qinteger(self._value)

    def _value_to_qinteger(self, value: float) -> int:
        """Where value is drawn, in the style option's integer space."""
        fraction = self._value_to_fraction(value)
        return int(max(-QOVERFLOW, min(QOVERFLOW, fraction * self.MAX_DISPLAY)))

    def _to_qinteger_space(self, val, _max=None):
        """Converts a value to the internal integer space."""
        _max = _max or self.MAX_DISPLAY
        range_ = self._maximum - self._minimum
        if range_ == 0:
            return 0
        return int(max(-QOVERFLOW, min(QOVERFLOW, val / range_ * _max)))

    def _value_to_fraction(self, value: float) -> float:
        """Fraction (0 to 1) along the slider, after applying the scale (e.g. log)."""
        range_ = self._maximum - self._minimum
        if range_ == 0:
            return 0.0
        if self._scale is Scale.Linear:
            return (value - self._minimum) / range_
        lo, hi = self._forward(self._minimum), self._forward(self._maximum)
        # percentage across slider range 0 to 1
        return (self._forward(value) - lo) / (hi - lo)

    def _fraction_to_value(self, fraction: float) -> float:
        """Inverse of _value_to_fraction: the value at a fraction of the way along."""
        if self._scale is Scale.Linear:
            return self._minimum + fraction * (self._maximum - self._minimum)
        if fraction <= 0:  # the ends map exactly to min and max
            return self._minimum
        if fraction >= 1:
            return self._maximum
        lo, hi = self._forward(self._minimum), self._forward(self._maximum)
        return self._inverse(lo + fraction * (hi - lo))

    def _forward(self, value: float) -> float:
        """The scale's transform: log for Log, symmetric log for Symlog."""
        if self._scale is Scale.Log:
            # a handle can be below the minimum for a moment while the range changes
            return math.log(max(value, self._minimum))
        c = self.symlogThreshold()
        return math.copysign(math.log1p(abs(value) / c), value)

    def _inverse(self, y: float) -> float:
        """Inverse of _forward."""
        if self._scale is Scale.Log:
            return math.exp(y)
        c = self.symlogThreshold()
        return math.copysign(c * math.expm1(abs(y)), y)

    def _pick(self, pt: QPoint) -> int:
        return pt.x() if self.orientation() == Qt.Orientation.Horizontal else pt.y()

    def _setSteps(self, single: float, page: float):
        self._singleStep = single
        self._pageStep = page
        self.sliderChange(QSlider.SliderChange.SliderStepsChange)

    def _doSliderMove(self):
        if not self.hasTracking():
            self.update()
        if self.isSliderDown():
            self.sliderMoved.emit(self.sliderPosition())
        if self.hasTracking() and not self._blocktracking:
            self.triggerAction(QSlider.SliderAction.SliderMove)

    @property
    def _styleOption(self):
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        return opt

    def _updateHoverControl(self, pos: QPoint) -> bool:
        lastHoverRect = self._hoverRect
        lastHoverControl = self._hoverControl
        doesHover = self.testAttribute(Qt.WidgetAttribute.WA_Hover)
        if lastHoverControl != self._newHoverControl(pos) and doesHover:
            self.update(lastHoverRect)
            self.update(self._hoverRect)
            return True
        return not doesHover

    def _newHoverControl(self, pos: QPoint) -> QStyle.SubControl:
        opt = self._styleOption
        opt.subControls = QStyle.SubControl.SC_All

        handleRect = self.style().subControlRect(CC_SLIDER, opt, SC_HANDLE, self)
        grooveRect = self.style().subControlRect(CC_SLIDER, opt, SC_GROOVE, self)
        tickmarksRect = self.style().subControlRect(CC_SLIDER, opt, SC_TICKMARKS, self)

        if handleRect.contains(pos):
            self._hoverRect = handleRect
            self._hoverControl = SC_HANDLE
        elif grooveRect.contains(pos):
            self._hoverRect = grooveRect
            self._hoverControl = SC_GROOVE
        elif tickmarksRect.contains(pos):
            self._hoverRect = tickmarksRect
            self._hoverControl = SC_TICKMARKS
        else:
            self._hoverRect = QRect()
            self._hoverControl = SC_NONE
        return self._hoverControl

    def _setClickOffset(self, pos: QPoint):
        hr = self.style().subControlRect(CC_SLIDER, self._styleOption, SC_HANDLE, self)
        self._clickOffset = self._pick(pos - hr.topLeft())

    def _updatePressedControl(self, pos: QPoint):
        self._pressedControl = SC_HANDLE

    def _draw_groove_and_ticks(self, painter, opt, handle=True):
        if handle:
            # draw handle in one pass if possible, which preserves native
            # styles in more cases
            opt.subControls = SC_GROOVE | SC_HANDLE
        else:
            # some cases will draw the handle separately with _draw_handle()
            opt.subControls = SC_GROOVE

        if opt.tickPosition != QSlider.TickPosition.NoTicks:
            opt.subControls |= SC_TICKMARKS
        painter.drawComplexControl(CC_SLIDER, opt)
        self._draw_qss_ticks(painter, opt)

    def _draw_qss_ticks(self, painter, opt):
        if (
            opt.tickPosition != QSlider.TickPosition.NoTicks
            and "MONTEREY_SLIDER_STYLES_FIX" in self.styleSheet()
        ):
            # draw tick marks manually because they are badly behaved with style sheets
            interval = opt.tickInterval or int(self._pageStep)
            _range = self._maximum - self._minimum
            nticks = (_range + interval) // interval

            painter.setPen(QtGui.QColor("#C7C7C7"))
            half_height = 3
            for i in range(int(nticks)):
                if self.orientation() == Qt.Orientation.Vertical:
                    y = int((self.height() - 8) * i / (nticks - 1)) + 1
                    x = self.rect().center().x()
                    painter.drawRect(x - half_height, y, 6, 1)
                else:
                    x = int((self.width() - 3) * i / (nticks - 1)) + 1
                    y = self.rect().center().y()
                    painter.drawRect(x, y - half_height, 1, 6)

    # from QSliderPrivate.pixelPosToRangeValue
    def _pixelPosToRangeValue(self, pos: int) -> float:
        opt = self._styleOption

        gr = self.style().subControlRect(CC_SLIDER, opt, SC_GROOVE, self)
        sr = self.style().subControlRect(CC_SLIDER, opt, SC_HANDLE, self)

        if self.orientation() == Qt.Orientation.Horizontal:
            sliderLength = sr.width()
            sliderMin = gr.x()
            sliderMax = gr.right() - sliderLength + 1
        else:
            sliderLength = sr.height()
            sliderMin = gr.y()
            sliderMax = gr.bottom() - sliderLength + 1
        fraction = _sliderValueFromPosition(
            0.0, 1.0, pos - sliderMin, sliderMax - sliderMin, opt.upsideDown
        )
        return self._fraction_to_value(fraction)

    def _scrollByDelta(self, orientation, modifiers, delta: int) -> bool:
        steps_to_scroll = 0.0
        pg_step = self._pageStep

        # in Qt scrolling to the right gives negative values.
        if orientation == Qt.Orientation.Horizontal:
            delta *= -1
        offset = delta / 120
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            # Scroll one page regardless of delta:
            steps_to_scroll = max(-pg_step, min(pg_step, offset * pg_step))
            self._offset_accum = 0
        elif modifiers & Qt.KeyboardModifier.ControlModifier:
            _range = self._maximum - self._minimum
            steps_to_scroll = offset * _range * self._control_fraction
            self._offset_accum = 0
        else:
            # Calculate how many lines to scroll. Depending on what delta is (and
            # offset), we might end up with a fraction (e.g. scroll 1.3 lines). We can
            # only scroll whole lines, so we keep the reminder until next event.
            wheel_scroll_lines = QApplication.wheelScrollLines()
            steps_to_scrollF = wheel_scroll_lines * offset * self._effectiveSingleStep()
            # Check if wheel changed direction since last event:
            if self._offset_accum != 0 and (offset / self._offset_accum) < 0:
                self._offset_accum = 0

            self._offset_accum += steps_to_scrollF

            # Don't scroll more than one page in any case:
            steps_to_scroll = max(-pg_step, min(pg_step, self._offset_accum))
            self._offset_accum -= self._offset_accum

            if steps_to_scroll == 0:
                # We moved less than a line, but might still have accumulated partial
                # scroll, unless we already are at one of the ends.
                effective_offset = self._offset_accum
                if self.invertedControls():
                    effective_offset *= -1
                if self._has_scroll_space_left(effective_offset):
                    return True
                self._offset_accum = 0
                return False

        if self.invertedControls():
            steps_to_scroll *= -1

        prevValue = self._value
        self._execute_scroll(steps_to_scroll, modifiers)
        if prevValue == self._value:
            self._offset_accum = 0
            return False
        return True

    def _has_scroll_space_left(self, offset):
        return (offset > 0 and self._value < self._maximum) or (
            offset < 0 and self._value < self._minimum
        )

    def _execute_scroll(self, steps_to_scroll, modifiers):
        self._setPosition(self._bound(self._step(steps_to_scroll)))
        self.triggerAction(QSlider.SliderAction.SliderMove)

    def _step(self, step: float) -> float:
        if self._scale is Scale.Linear:
            return self._overflowSafeAdd(step)
        # on log and symlog, a step moves the handle the same distance anywhere
        fraction = self._value_to_fraction(self._value)
        range_ = (self._maximum - self._minimum) or 1
        return self._fraction_to_value(fraction + step / range_)

    def _effectiveSingleStep(self) -> float:
        return self._singleStep * self._repeatMultiplier

    def _overflowSafeAdd(self, add: float) -> float:
        newValue = self._value + add
        if add > 0 and newValue < self._value:
            newValue = self._maximum
        elif add < 0 and newValue > self._value:
            newValue = self._minimum
        return newValue

    # def keyPressEvent(self, ev: QtGui.QKeyEvent) -> None:
    #     return  # TODO


def _event_position(ev: QEvent) -> QPoint:
    # safe for Qt6, Qt5, and hoverEvent
    evp = getattr(ev, "position", getattr(ev, "pos", None))
    pos = evp() if evp else QPoint()
    if isinstance(pos, QPointF):
        pos = pos.toPoint()
    return pos


def _sliderValueFromPosition(
    min: float, max: float, position: int, span: int, upsideDown: bool = False
) -> float:
    """Converts the given pixel `position` to a value."""
    if span <= 0 or position <= 0:
        return max if upsideDown else min
    if position >= span:
        return min if upsideDown else max
    tmp = (max - min) * (position / span)
    return (max - tmp) if upsideDown else tmp + min
