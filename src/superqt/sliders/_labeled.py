from __future__ import annotations

import sys
from enum import IntEnum, IntFlag, auto
from typing import TYPE_CHECKING, Any, overload

from qtpy import QtGui
from qtpy.QtCore import (
    Property,
    QEvent,
    QMargins,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QSize,
    Qt,
    Signal,
)
from qtpy.QtGui import (
    QDoubleValidator,
    QFont,
    QFontMetricsF,
    QPainter,
    QPaintEvent,
)
from qtpy.QtWidgets import (
    QAbstractSlider,
    QBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QSlider,
    QStyle,
    QStyleOption,
    QStyleOptionFrame,
    QVBoxLayout,
    QWidget,
)

from superqt.utils import signals_blocked

from ._sliders import QDoubleRangeSlider, QDoubleSlider, QRangeSlider

if TYPE_CHECKING:
    from collections.abc import Iterable


class LabelPosition(IntEnum):
    NoLabel = 0
    LabelsAbove = auto()
    LabelsBelow = auto()
    LabelsRight = LabelsAbove
    LabelsLeft = LabelsBelow
    LabelsOnHandle = auto()


class EdgeLabelMode(IntFlag):
    NoLabel = 0
    LabelIsRange = auto()
    LabelIsValue = auto()


class _SliderProxy:
    _slider: QSlider

    def value(self) -> Any:
        return self._slider.value()

    def setValue(self, value: Any) -> None:
        self._slider.setValue(value)

    def sliderPosition(self) -> Any:
        return self._slider.sliderPosition()

    def setSliderPosition(self, pos: Any) -> None:
        self._slider.setSliderPosition(pos)

    def minimum(self) -> float:
        return self._slider.minimum()

    def setMinimum(self, minimum: float) -> None:
        self._slider.setMinimum(minimum)

    def maximum(self) -> float:
        return self._slider.maximum()

    def setMaximum(self, maximum: float) -> None:
        self._slider.setMaximum(maximum)

    def singleStep(self) -> float:
        return self._slider.singleStep()

    def setSingleStep(self, step: float) -> None:
        self._slider.setSingleStep(step)

    def pageStep(self) -> float:
        return self._slider.pageStep()

    def setPageStep(self, step: float) -> None:
        self._slider.setPageStep(step)

    def setRange(self, min: float, max: float) -> None:
        self._slider.setRange(min, max)

    def tickInterval(self) -> float:
        return self._slider.tickInterval()

    def setTickInterval(self, interval: float) -> None:
        self._slider.setTickInterval(interval)

    def tickPosition(self) -> QSlider.TickPosition:
        return self._slider.tickPosition()

    def setTickPosition(self, pos: QSlider.TickPosition) -> None:
        self._slider.setTickPosition(pos)

    def triggerAction(self, action: QAbstractSlider.SliderAction) -> None:
        return self._slider.triggerAction(action)

    def invertedControls(self) -> bool:
        return self._slider.invertedControls()

    def setInvertedControls(self, a0: bool) -> None:
        return self._slider.setInvertedControls(a0)

    def invertedAppearance(self) -> bool:
        return self._slider.invertedAppearance()

    def setInvertedAppearance(self, a0: bool) -> None:
        return self._slider.setInvertedAppearance(a0)

    def isSliderDown(self) -> bool:
        return self._slider.isSliderDown()

    def setSliderDown(self, a0: bool) -> None:
        return self._slider.setSliderDown(a0)

    def hasTracking(self) -> bool:
        return self._slider.hasTracking()

    def setTracking(self, enable: bool) -> None:
        return self._slider.setTracking(enable)

    def orientation(self) -> Qt.Orientation:
        return self._slider.orientation()

    def __getattr__(self, name: Any) -> Any:
        return getattr(self._slider, name)


def _handle_overloaded_slider_sig(
    args: tuple, kwargs: dict
) -> tuple[QWidget | None, Qt.Orientation]:
    """Maintaining signature of QSlider.__init__."""
    parent = None
    orientation = Qt.Orientation.Horizontal
    errmsg = (
        "TypeError: arguments did not match any overloaded call:\n"
        "  QSlider(parent: QWidget = None)\n"
        "  QSlider(Qt.Orientation, parent: QWidget = None)"
    )
    if len(args) > 2:
        raise TypeError(errmsg)
    elif len(args) == 2:
        if kwargs:
            raise TypeError(errmsg)
        orientation, parent = args
    elif args:
        if isinstance(args[0], QWidget):
            if kwargs:
                raise TypeError(errmsg)
            parent = args[0]
        else:
            orientation = args[0]
    parent = kwargs.get("parent", parent)
    return parent, orientation


class QLabeledSlider(_SliderProxy, QAbstractSlider):
    editingFinished = Signal()

    _slider_class = QSlider
    _slider: QSlider

    @overload
    def __init__(self, parent: QWidget | None = ...) -> None: ...

    @overload
    def __init__(
        self, orientation: Qt.Orientation, parent: QWidget | None = ...
    ) -> None: ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        parent, orientation = _handle_overloaded_slider_sig(args, kwargs)

        super().__init__(parent)
        # accept focus events
        fp = self.style().styleHint(QStyle.StyleHint.SH_Button_FocusPolicy)
        self.setFocusPolicy(Qt.FocusPolicy(fp))

        self._slider = self._slider_class(parent=self)
        self._label = SliderLabel(self._slider, parent=self)
        self._label.valueEdited.connect(self._setValue)
        self._edge_label_mode: EdgeLabelMode = EdgeLabelMode.LabelIsValue
        self._edge_label_position: LabelPosition = LabelPosition.LabelsRight

        self._rename_signals()
        self._slider.actionTriggered.connect(self.actionTriggered.emit)
        self._slider.rangeChanged.connect(self._on_slider_range_changed)
        self._slider.sliderMoved.connect(self.sliderMoved.emit)
        self._slider.sliderPressed.connect(self.sliderPressed.emit)
        self._slider.sliderReleased.connect(self.sliderReleased.emit)
        self._slider.valueChanged.connect(self._on_slider_value_changed)
        self._label.editingFinished.connect(self.editingFinished)

        self.setOrientation(orientation)

    # ------------------- public API -------------------

    def setOrientation(self, orientation: Qt.Orientation) -> None:
        """Set orientation, `Qt.Orientation.Horizontal` or `Qt.Orientation.Vertical`."""
        self._slider.setOrientation(orientation)
        marg = (0, 0, 0, 0)
        if orientation == Qt.Orientation.Vertical:
            layout: QBoxLayout = QVBoxLayout()
            if not self._edge_label_position:
                layout.addWidget(self._slider, alignment=Qt.AlignmentFlag.AlignHCenter)
            elif self._edge_label_position == LabelPosition.LabelsBelow:
                layout.addWidget(self._slider, alignment=Qt.AlignmentFlag.AlignHCenter)
                layout.addWidget(self._label, alignment=Qt.AlignmentFlag.AlignHCenter)
            else:
                layout.addWidget(self._label, alignment=Qt.AlignmentFlag.AlignHCenter)
                layout.addWidget(self._slider, alignment=Qt.AlignmentFlag.AlignHCenter)
            self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.setSpacing(1)
        else:
            layout = QHBoxLayout()
            if not self._edge_label_position:
                layout.addWidget(self._slider)
            elif self._edge_label_position == LabelPosition.LabelsRight:
                layout.addWidget(self._slider)
                layout.addWidget(self._label)
                self._label.setAlignment(Qt.AlignmentFlag.AlignRight)
            else:
                layout.addWidget(self._label)
                layout.addWidget(self._slider)
                self._label.setAlignment(Qt.AlignmentFlag.AlignLeft)
                marg = (0, 0, 5, 0)
            layout.setSpacing(6)

        old_layout = self.layout()
        if old_layout is not None:
            # When the label is hidden (NoLabel), it's not in the new layout, so
            # remove it from the old one first, or the line below deletes it.
            old_layout.removeWidget(self._label)
            QWidget().setLayout(old_layout)

        layout.setContentsMargins(*marg)
        self.setLayout(layout)

    def edgeLabelMode(self) -> EdgeLabelMode:
        """Return current `EdgeLabelMode`."""
        return self._edge_label_mode

    def setEdgeLabelMode(self, opt: EdgeLabelMode) -> None:
        """Set the `EdgeLabelMode`.

        Parameters
        ----------
        opt : EdgeLabelMode
            To show no label, use `EdgeLabelMode.NoLabel`. To show the value
            of the slider, use `EdgeLabelMode.LabelIsValue`. To show
            `value / maximum`, use
            `EdgeLabelMode.LabelIsValue | EdgeLabelMode.LabelIsRange`.
        """
        if opt is EdgeLabelMode.LabelIsRange:
            raise ValueError(
                "mode must be one of 'EdgeLabelMode.NoLabel' or "
                "'EdgeLabelMode.LabelIsValue' or "
                "'EdgeLabelMode.LabelIsValue | EdgeLabelMode.LabelIsRange'."
            )

        self._edge_label_mode = opt
        self._on_slider_range_changed(self.minimum(), self.maximum())
        if not self._edge_label_mode:
            self._label.hide()
            w = 5 if self.orientation() == Qt.Orientation.Horizontal else 0
            if self._edge_label_position == LabelPosition.LabelsRight:
                self.layout().setContentsMargins(0, 0, w, 0)
            elif self._edge_label_position == LabelPosition.LabelsLeft:
                self.layout().setContentsMargins(0, 0, 0, w)
        if opt & EdgeLabelMode.LabelIsValue:
            if self.isVisible():
                self._label.show()
            self._label.setMode(opt)
            self._label.setValue(self._slider.value())
            self.layout().setContentsMargins(0, 0, 0, 0)

    def edgeLabelPosition(self) -> LabelPosition:
        """Return where/whether a label is shown at the edge of the slider."""
        return self._edge_label_position

    def setEdgeLabelPosition(self, opt: LabelPosition) -> None:
        """Set where/whether a label is shown at the edge of the slider."""
        if opt is LabelPosition.LabelsOnHandle:
            raise ValueError("position cannot be 'LabelPosition.LabelsOnHandle'")

        self._edge_label_position = opt
        self._label.setVisible(bool(opt))
        self.setOrientation(self.orientation())

    # putting this after labelMode methods for the sake of mypy
    EdgeLabelMode = EdgeLabelMode
    LabelPosition = LabelPosition

    # --------------------- private api --------------------

    def _on_slider_range_changed(self, min_: int, max_: int) -> None:
        if self._edge_label_mode & EdgeLabelMode.LabelIsRange:
            self._label.setSuffix(f" / {max_}")
        else:
            self._label.setSuffix("")
        self.rangeChanged.emit(min_, max_)

    def _on_slider_value_changed(self, v: Any) -> None:
        self._label.setValue(v)
        self.valueChanged.emit(v)

    def _setValue(self, value: float) -> None:
        """Convert the value from float to int before setting the slider value."""
        self._slider.setValue(int(value))

    def _rename_signals(self) -> None: ...


class QLabeledDoubleSlider(QLabeledSlider):
    _slider_class = QDoubleSlider
    _slider: QDoubleSlider
    fvalueChanged = Signal(float)
    fsliderMoved = Signal(float)
    frangeChanged = Signal(float, float)

    @overload
    def __init__(self, parent: QWidget | None = ...) -> None: ...

    @overload
    def __init__(
        self, orientation: Qt.Orientation, parent: QWidget | None = ...
    ) -> None: ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.setDecimals(2)

    def _setValue(self, value: float) -> None:
        self._slider.setValue(value)

    def _rename_signals(self) -> None:
        self.valueChanged = self.fvalueChanged
        self.sliderMoved = self.fsliderMoved
        self.rangeChanged = self.frangeChanged

    def decimals(self) -> int:
        return self._label.decimals()

    def setDecimals(self, prec: int) -> None:
        self._label.setDecimals(prec)


class QLabeledRangeSlider(_SliderProxy, QAbstractSlider):
    valuesChanged = Signal(tuple)
    editingFinished = Signal()
    frangeChanged = Signal(float, float)

    _slider_class = QRangeSlider
    _slider: QRangeSlider

    @overload
    def __init__(self, parent: QWidget | None = ...) -> None: ...

    @overload
    def __init__(
        self, orientation: Qt.Orientation, parent: QWidget | None = ...
    ) -> None: ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        parent, orientation = _handle_overloaded_slider_sig(args, kwargs)
        super().__init__(parent)
        self._rename_signals()
        self._expand_range_on_handle_edit = False

        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._handle_labels: list[SliderLabel] = []
        self._handle_label_position: LabelPosition = LabelPosition.LabelsAbove

        # for fine tuning label position
        self.label_shift_x = 0
        self.label_shift_y = 0

        self._slider = self._slider_class()
        self._slider.installEventFilter(self)  # (see `eventFilter`)
        self._slider.valueChanged.connect(self.valueChanged.emit)
        self._slider.sliderPressed.connect(self.sliderPressed.emit)
        self._slider.sliderReleased.connect(self.sliderReleased.emit)
        self._slider.rangeChanged.connect(self.rangeChanged.emit)
        self.sliderMoved = self._slider.slidersMoved

        self._min_label = SliderLabel(
            self._slider, alignment=Qt.AlignmentFlag.AlignLeft
        )
        self._min_label.valueEdited.connect(self._min_label_edited)
        self._max_label = SliderLabel(
            self._slider, alignment=Qt.AlignmentFlag.AlignRight
        )
        self._max_label.valueEdited.connect(self._max_label_edited)
        self._min_label.editingFinished.connect(self.editingFinished)
        self._max_label.editingFinished.connect(self.editingFinished)
        self.setEdgeLabelMode(EdgeLabelMode.LabelIsRange)

        self._slider.valueChanged.connect(self._on_value_changed)
        self._slider.rangeChanged.connect(self._on_range_changed)

        self._on_value_changed(self._slider.value())
        self._on_range_changed(self._slider.minimum(), self._slider.maximum())
        self.setOrientation(orientation)

    # --------------------- public API -------------------

    def handleLabelPosition(self) -> LabelPosition:
        """Return where/whether labels are shown adjacent to slider handles."""
        return self._handle_label_position

    def setHandleLabelPosition(self, opt: LabelPosition) -> None:
        """Set where/whether labels are shown adjacent to slider handles."""
        self._handle_label_position = opt
        for lbl in self._handle_labels:
            lbl.setVisible(bool(opt))
            trans = opt == LabelPosition.LabelsOnHandle
            # TODO: make double clickable to edit
            lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, trans)
        self.setOrientation(self.orientation())

    def edgeLabelMode(self) -> EdgeLabelMode:
        """Return current `EdgeLabelMode`."""
        return self._edge_label_mode

    def setEdgeLabelMode(self, opt: EdgeLabelMode) -> None:
        """Set `EdgeLabelMode`, controls what is shown at the min/max labels."""
        self._edge_label_mode = opt
        for label in (self._min_label, self._max_label):
            if not opt:
                label.hide()
                continue
            if self.isVisible():
                label.show()
            label.setMode(opt)
        if opt == EdgeLabelMode.LabelIsValue:
            v0, *_, v1 = self._slider.value()
            self._min_label.setValue(v0)
            self._max_label.setValue(v1)
        elif opt == EdgeLabelMode.LabelIsRange:
            self._min_label.setValue(self._slider.minimum())
            self._max_label.setValue(self._slider.maximum())
        self._reposition_labels()

    def setRange(self, min: float, max: float) -> None:
        self._on_range_changed(min, max)

    def _add_labels(self, layout: QBoxLayout, inverted: bool = False) -> None:
        if inverted:
            first, second = self._max_label, self._min_label
        else:
            first, second = self._min_label, self._max_label
        layout.addWidget(first)
        layout.addWidget(self._slider)
        layout.addWidget(second)

    def setOrientation(self, orientation: Qt.Orientation) -> None:
        """Set orientation, `Qt.Orientation.Horizontal` or `Qt.Orientation.Vertical`."""
        self._slider.setOrientation(orientation)
        inverted = self._slider.invertedAppearance()
        marg = (0, 0, 0, 0)
        if orientation == Qt.Orientation.Vertical:
            layout: QBoxLayout = QVBoxLayout()
            layout.setSpacing(1)
            self._add_labels(layout, inverted=not inverted)
            # TODO: set margins based on label width
            if self._handle_label_position == LabelPosition.LabelsLeft:
                marg = (30, 0, 0, 0)
            elif self._handle_label_position == LabelPosition.LabelsRight:
                marg = (0, 0, 20, 0)
            layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            layout = QHBoxLayout()
            layout.setSpacing(7)
            if self._handle_label_position == LabelPosition.LabelsBelow:
                marg = (0, 0, 0, 25)
            elif self._handle_label_position == LabelPosition.LabelsAbove:
                marg = (0, 25, 0, 0)
            self._add_labels(layout, inverted=inverted)

        # remove old layout
        old_layout = self.layout()
        if old_layout is not None:
            QWidget().setLayout(old_layout)

        self.setLayout(layout)
        layout.setContentsMargins(*marg)
        super().setOrientation(orientation)
        self._reposition_labels()

    def setInvertedAppearance(self, a0: bool) -> None:
        self._slider.setInvertedAppearance(a0)
        self.setOrientation(self._slider.orientation())

    def expandRangeOnHandleEdit(self) -> bool:
        """Return whether out-of-range handle edits expand the slider range."""
        return self._expand_range_on_handle_edit

    def setExpandRangeOnHandleEdit(self, expand: bool) -> None:
        """Set whether out-of-range handle edits expand the slider range.

        When enabled, typing a value above a handle that is outside the current
        slider range will expand the corresponding range edge and then set the
        handle to the entered value.
        """
        self._expand_range_on_handle_edit = bool(expand)
        for label in self._handle_labels:
            label._clamp_values = not self._expand_range_on_handle_edit

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        # (the handle labels are centered on the handles: see `_reposition_labels`)
        moved = obj is self._slider and event.type() == QEvent.Type.Move
        if moved or event.type() == QEvent.Type.Resize:
            self._reposition_labels()
        return super().eventFilter(obj, event)

    # putting this after methods above for the sake of mypy
    LabelPosition = LabelPosition
    EdgeLabelMode = EdgeLabelMode

    def _getBarColor(self) -> QtGui.QBrush:
        return self._slider.barColor

    def _setBarColor(self, color: str) -> None:
        self._slider.barColor = color

    barColor = Property(QtGui.QBrush, _getBarColor, _setBarColor)
    """The color of the bar between the first and last handle."""

    # ------------- private methods ----------------
    def _rename_signals(self) -> None:
        self.valueChanged = self.valuesChanged
        self.rangeChanged = self.frangeChanged

    def _reposition_labels(self) -> None:
        if (
            not self._handle_labels
            or self._handle_label_position == LabelPosition.NoLabel
        ):
            return

        horizontal = self.orientation() == Qt.Orientation.Horizontal
        labels_above = self._handle_label_position == LabelPosition.LabelsAbove
        labels_on_handle = self._handle_label_position == LabelPosition.LabelsOnHandle

        last_edge = None
        labels: Iterable[tuple[int, SliderLabel]] = enumerate(self._handle_labels)
        if self._slider.invertedAppearance():
            labels = reversed(list(labels))
        for i, label in labels:
            rect = self._slider._handleRect(i)
            dx = (-label.width() / 2) + 2
            dy = -label.height() / 2
            if labels_above:  # or on the right
                if horizontal:
                    dy *= 3
                else:
                    dx *= -1
            elif labels_on_handle:
                if horizontal:
                    dy += 0.5
                else:
                    dx += 0.5
            else:
                if horizontal:
                    dy *= -1
                else:
                    dx *= 3
            pos = self._slider.mapToParent(rect.center())
            pos += QPoint(int(dx + self.label_shift_x), int(dy + self.label_shift_y))
            if last_edge is not None:
                # prevent label overlap
                if horizontal:
                    pos.setX(int(max(pos.x(), last_edge.x() + label.width() / 2 + 12)))
                else:
                    pos.setY(int(min(pos.y(), last_edge.y() - label.height() / 2 - 4)))
            label.move(pos)
            last_edge = pos
            label.clearFocus()
            label.raise_()
            label.show()
        self.update()

    def _min_label_edited(self, val: float) -> None:
        if self._edge_label_mode == EdgeLabelMode.LabelIsRange:
            self.setMinimum(val)
        else:
            v = list(self._slider.value())
            v[0] = val
            self.setValue(v)
        self._reposition_labels()

    def _max_label_edited(self, val: float) -> None:
        if self._edge_label_mode == EdgeLabelMode.LabelIsRange:
            self.setMaximum(val)
        else:
            v = list(self._slider.value())
            v[-1] = val
            self.setValue(v)
        self._reposition_labels()

    def _on_value_changed(self, v: tuple[int, ...]) -> None:
        if self._edge_label_mode == EdgeLabelMode.LabelIsValue:
            self._min_label.setValue(v[0])
            self._max_label.setValue(v[-1])

        if len(v) != len(self._handle_labels):
            for lbl in self._handle_labels:
                lbl.setParent(None)
                lbl.deleteLater()
            self._handle_labels.clear()
            for n, val in enumerate(self._slider.value()):
                s = SliderLabel(self._slider, parent=self, index=n)
                s.setDecimals(self._min_label.decimals())
                s._clamp_values = not self._expand_range_on_handle_edit
                s.valueEdited.connect(self._on_slider_label_edited)
                s.editingFinished.connect(self.editingFinished)
                s.setValue(val)
                s.installEventFilter(self)  # (see `eventFilter`)
                self._handle_labels.append(s)
        else:
            for val, label in zip(v, self._handle_labels, strict=False):
                label.setValue(val)
        self._reposition_labels()

    def _on_slider_label_edited(self, pos: float) -> None:
        idx = getattr(self.sender(), "_index", 0)
        if self._expand_range_on_handle_edit:
            min_, max_ = self._slider.minimum(), self._slider.maximum()
            if idx == 0 and pos < min_:
                self._slider.setRange(pos, max_)
            elif idx == len(self._slider.value()) - 1 and pos > max_:
                self._slider.setRange(min_, pos)
        self._slider.setSliderPosition(pos, idx)
        # resync label in case the handle couldn't move to `pos`
        self.sender().setValue(self._slider.value()[idx])

    def _on_range_changed(self, min: int, max: int) -> None:
        if (min, max) != (self._slider.minimum(), self._slider.maximum()):
            self._slider.setRange(min, max)
        for lbl in self._handle_labels:
            lbl.setRange(min, max)
        if self._edge_label_mode == EdgeLabelMode.LabelIsRange:
            self._min_label.setValue(min)
            self._max_label.setValue(max)
        self._reposition_labels()


class QLabeledDoubleRangeSlider(QLabeledRangeSlider):
    _slider_class = QDoubleRangeSlider
    _slider: QDoubleRangeSlider

    @overload
    def __init__(self, parent: QWidget | None = ...) -> None: ...

    @overload
    def __init__(
        self, orientation: Qt.Orientation, parent: QWidget | None = ...
    ) -> None: ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.setDecimals(2)

    def decimals(self) -> int:
        return self._min_label.decimals()

    def setDecimals(self, prec: int) -> None:
        self._min_label.setDecimals(prec)
        self._max_label.setDecimals(prec)
        for lbl in self._handle_labels:
            lbl.setDecimals(prec)


class SliderLabel(QLineEdit):
    """An editable number beside a slider: its value, or an end of its range.

    Its text is only the number: a suffix (like " / maximum") is painted beside it
    (see `paintEvent`).
    """

    valueEdited = Signal(float)

    def __init__(
        self,
        slider: QSlider,
        parent: QWidget | None = None,
        alignment: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignCenter,
        index: int = 0,
    ) -> None:
        super().__init__(parent=parent)
        self._index = index
        self._clamp_values = True
        self._mode = EdgeLabelMode.LabelIsValue
        self._suffix = ""
        self._min = slider.minimum()
        self._max = slider.maximum()
        self._value = self._min
        self._decimals = 0
        # use digits of equal width, so the text doesn't shift as the value changes
        # (`setFeature` is new in Qt 6.7)
        font = self.font()
        if hasattr(font, "setFeature"):
            font.setFeature(QFont.Tag("tnum"), 1)
            self.setFont(font)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setAlignment(alignment)
        self.setStyleSheet("background:transparent; border: 0;")
        validator = QDoubleValidator(self)
        validator.setNotation(QDoubleValidator.Notation.ScientificNotation)
        self.setValidator(validator)
        slider.rangeChanged.connect(self.setRange)
        self.textChanged.connect(self._update_text_margins)
        self.editingFinished.connect(self._editing_finished)
        self._refit(reformat=True)

    # ------------------ value, range and format ------------------

    def value(self) -> float:
        return self._value

    def setValue(self, val: Any) -> None:
        if self._clamp_values:
            low, high = self._min, self._max
            if self._mode == EdgeLabelMode.LabelIsRange:
                # (a range end can be typed past the range: up to 7 digits, or as many
                # as the range has)
                high = max(10 ** len(str(int(max(abs(low), abs(high))))) - 1, _LARGEST)
                low = -high
            val = min(max(val, low), high)
        self._value = val
        self._refit(reformat=True)

    def minimum(self) -> float:
        return self._min

    def setMinimum(self, min_: float) -> None:
        self.setRange(min_, self._max)

    def maximum(self) -> float:
        return self._max

    def setMaximum(self, max_: float) -> None:
        self.setRange(self._min, max_)

    def setRange(self, min_: float, max_: float) -> None:
        self._min, self._max = min_, max(max_, min_)
        self._refit()

    def decimals(self) -> int:
        """Return the number of decimals used in the label."""
        return self._decimals

    def setDecimals(self, prec: int) -> None:
        self._decimals = prec
        self._refit(reformat=True)

    def setMode(self, opt: EdgeLabelMode) -> None:
        self._mode = opt
        self._refit()

    def suffix(self) -> str:
        return self._suffix

    def setSuffix(self, suffix: str) -> None:
        self._suffix = suffix
        self._refit()
        self.update()  # (it's painted: see `paintEvent`)

    # --------------- private ----------------

    def _editing_finished(self) -> None:
        self._silent_clear_focus()
        self.setValue(float(self.text()))
        self.valueEdited.emit(self.value())

    def _silent_clear_focus(self) -> None:
        with signals_blocked(self):
            self.clearFocus()

    def _refit(self, reformat: bool = False) -> None:
        # size the label for the widest number it shows (see `_room`), then format the
        # number: always for a new value or decimals (`reformat`), otherwise only if
        # the user isn't editing it
        room = self._room()
        width = room + 2 * _TEXT_INDENT + 1  # (Qt's room for the cursor)
        width += self.width() - self._contents().width()  # (the frame and padding)
        self.setFixedSize(width, self._height())
        if reformat or not self.isModified():
            new = self._format_value(self._value, room)
            if new != self.text():  # (setting the same text would move the cursor)
                self.setText(new)
            self.setModified(False)  # (as `setText` would)
        self._update_text_margins()

    def _height(self) -> int:
        opt = QStyleOption()
        size = QSize(0, self.sizeHint().height())
        contents = QStyle.ContentsType.CT_LineEdit
        return self.style().sizeFromContents(contents, opt, size, self).height()

    def _format_value(self, value: Any, room: int) -> str:
        # the most precise text (see `_texts`) that fits in `room`
        texts = self._texts(float(value))
        fit = next((text for text in texts if self._width(text) <= room), None)
        return fit if fit is not None else min(texts, key=self._width)

    def _texts(self, val: float) -> list[str]:
        # how a number can be shown, from the most to the least precise
        dec = self._decimals
        if dec >= 0:  # (see `_with_decimals`)
            text = _with_decimals(val, dec)
            # (and 0, not 0.00000, beside 1e-05)
            return [_trimmed(text)] if "e" in text else [text, _trimmed(text)]
        if not _is_scientific(val):  # (automatic: as many decimals as fit, at least 2)
            most = max(_DIGITS - len(str(int(abs(val)))), 2)
            return [_trimmed(f"{val:.{d}f}") for d in range(most, 1, -1)]
        texts = [_trimmed(f"{val:.{d}e}") for d in range(_DIGITS - 1, -1, -1)]
        if abs(val) < 1:  # (or rounded, to fit beside the larger numbers in the range)
            texts.append(f"{val:.0f}")
        return texts

    def _room(self) -> int:
        # the width of the widest number the label shows with all its digits (and the
        # suffix): with automatic decimals, only the smallest numbers in a range that
        # also has larger ones may need fewer digits to fit (see `_texts`)
        if self._mode == EdgeLabelMode.LabelIsRange:  # (sized for its value)
            numbers = [float(self._value)]
        else:  # (the range's ends, and its largest numbers in plain notation)
            numbers = [float(self._min), float(self._max)]
            numbers += [n for n in (-_LARGEST, _LARGEST) if self._min < n < self._max]
        if self._decimals >= 0:
            shapes = [_with_decimals(n, self._decimals) for n in numbers]
        else:  # (automatic: 2 significant digits of the smallest number, and at least
            # 2 decimals; or 3 significant digits, in scientific notation)
            plain = [abs(n) for n in numbers if n and not _is_scientific(n)]
            dec = max([2] + [1 - _exponent(n) for n in plain])
            shapes = [
                f"{n:.2e}" if _is_scientific(n) else f"{n:.{dec}f}" for n in numbers
            ]
        # (by unrounded widths: digits that look as wide when rounded may not be)
        widest = max("0123456789", key=QFontMetricsF(self.font()).horizontalAdvance)
        to_widest = str.maketrans("0123456789", widest * 10)
        return max(self._width(shape.translate(to_widest)) for shape in shapes)

    def _width(self, text: str) -> int:
        # (with the suffix, rounded as Qt rounds the text's width)
        return self.fontMetrics().horizontalAdvance(text + self._suffix)

    def _contents(self) -> QRect:
        # where the style puts the text (before the text margins)
        opt = QStyleOptionFrame()
        self.initStyleOption(opt)
        return self.style().subElementRect(
            QStyle.SubElement.SE_LineEditContents, opt, self
        )

    def _update_text_margins(self, *_: Any) -> None:
        # leave room for the suffix, so that the number is where it would be if the
        # suffix were part of the text (rounded as Qt rounds the text's width)
        fm = self.fontMetrics()
        right = fm.horizontalAdvance(self.text() + self._suffix)
        margins = QMargins(0, 0, right - fm.horizontalAdvance(self.text()), 0)
        if margins != self.textMargins():
            self.setTextMargins(margins)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self._suffix:
            return
        # draw the suffix (in the right text margin) where Qt would draw it if it were
        # part of the text: Qt aligns the number as below, unless it's scrolled (it
        # doesn't fit), following `QLineEdit::paintEvent`
        rect = self._contents().marginsRemoved(self.textMargins())
        room = rect.width() - 2 * _TEXT_INDENT
        used = self.fontMetrics().horizontalAdvance(self.text()) + 1
        align = QStyle.visualAlignment(self.layoutDirection(), self.alignment())
        fm = QFontMetricsF(self.font())
        if used > room:  # (scrolled: put it at the end of the number's room)
            x = rect.right() + 1.0
        else:
            scroll = 0
            if align & Qt.AlignmentFlag.AlignRight:
                scroll = used - room + 1
            elif align & Qt.AlignmentFlag.AlignHCenter:
                scroll = int((used - room) / 2)
            x = rect.x() + _TEXT_INDENT - scroll + fm.horizontalAdvance(self.text())
        baseline = self.cursorRect().y() + fm.ascent()  # (as Qt draws the text)
        painter = QPainter(self)
        painter.setPen(self.palette().color(QtGui.QPalette.ColorRole.Text))
        painter.drawText(QPointF(x, baseline), self._suffix)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._refit()


# how far Qt's line edits indent their text (`QLineEditPrivate::horizontalMargin`: 2px
# since Qt 4.6, on all platforms)
_TEXT_INDENT = 2
# numbers between these are shown in plain notation, others in scientific notation
_SMALLEST, _LARGEST = 1e-4, 9_999_999
# how many significant digits a float always has
_DIGITS = sys.float_info.dig


def _is_scientific(val: float) -> bool:
    return val != 0 and not _SMALLEST <= abs(val) <= _LARGEST


def _exponent(val: float) -> int:
    # (in scientific notation: -25 for 2.35e-25)
    return int(f"{val:e}".partition("e")[2])


def _with_decimals(val: float, decimals: int) -> str:
    # `val` as precise as `decimals` (but no more digits than a float has), in plain
    # or scientific notation: 2.35e-25 for 27 decimals (not 2.3456780000000001e-25),
    # and 0.00 for 2 decimals (not 1.23e-05)
    if _is_scientific(val):
        places = min(decimals, decimals + _exponent(val), _DIGITS - 1)
        if places >= 0:
            return f"{val:.{places}e}"
    places = max(min(decimals, _DIGITS - len(str(int(abs(val))))), 0)
    return f"{val:.{places}f}"


def _trimmed(text: str) -> str:
    # (without trailing zeros: 0.5, not 0.50; and 1.5e-05, not 1.50e-05)
    number, e, exponent = text.partition("e")
    if "." in number:
        number = number.rstrip("0").rstrip(".")
    return number + e + exponent
