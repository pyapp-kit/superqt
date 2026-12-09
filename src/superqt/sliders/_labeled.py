from __future__ import annotations

from enum import IntEnum, IntFlag, auto
from typing import TYPE_CHECKING, Any, overload

from qtpy import QtGui
from qtpy.QtCore import (
    Property,
    QEvent,
    QMargins,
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
    QFontMetrics,
    QFontMetricsF,
    QPainter,
    QPaintEvent,
    QResizeEvent,
    QValidator,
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
        """Set orientation, value will be 'horizontal' or 'vertical'."""
        self._slider.setOrientation(orientation)
        marg = (0, 0, 0, 0)
        if orientation == Qt.Orientation.Vertical:
            layout = QVBoxLayout()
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
            layout = QHBoxLayout()  # type: ignore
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
                "'EdgeLabelMode.LabelIsValue' or"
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
            self._label.setRange(self._slider.minimum(), self._slider.maximum())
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
        # TODO: make double clickable to edit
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
        """Convert the value from float to int before setting the slider value."""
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
        if not self._edge_label_mode:
            self._min_label.hide()
            self._max_label.hide()
        else:
            if self.isVisible():
                self._min_label.show()
                self._max_label.show()
            self._min_label.setMode(opt)
            self._min_label.setRange(self._slider.minimum(), self._slider.maximum())
            self._max_label.setMode(opt)
            self._max_label.setRange(self._slider.minimum(), self._slider.maximum())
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
        """Set orientation, value will be 'horizontal' or 'vertical'."""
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

    def resizeEvent(self, a0: Any) -> None:
        super().resizeEvent(a0)
        self._reposition_labels()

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

    # def setValue(self, value) -> None:
    #     super().setValue(value)
    #     self.sliderChange(QSlider.SliderValueChange)


class QLabeledDoubleRangeSlider(QLabeledRangeSlider):
    _slider_class = QDoubleRangeSlider
    _slider: QDoubleRangeSlider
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

    def _rename_signals(self) -> None:
        super()._rename_signals()
        self.rangeChanged = self.frangeChanged

    def decimals(self) -> int:
        return self._min_label.decimals()

    def setDecimals(self, prec: int) -> None:
        self._min_label.setDecimals(prec)
        self._max_label.setDecimals(prec)
        for lbl in self._handle_labels:
            lbl.setDecimals(prec)

    def _getBarColor(self) -> QtGui.QBrush:
        return self._slider.barColor

    def _setBarColor(self, color: str) -> None:
        self._slider.barColor = color

    barColor = Property(QtGui.QBrush, _getBarColor, _setBarColor)
    """The color of the bar between the first and last handle."""


class SliderLabel(QLineEdit):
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
        self._prefix = ""
        self._suffix = ""
        self._min = slider.minimum()
        self._max = slider.maximum()
        self._value = self._min
        self._decimals = -1
        # use digits of equal width, so the text doesn't shift as the value changes
        # (`setFeature` is new in Qt 6.7)
        font = self.font()
        if hasattr(font, "setFeature"):
            font.setFeature(QFont.Tag("tnum"), 1)
            self.setFont(font)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.textChanged.connect(self._update_text_margins)
        self.setMode(EdgeLabelMode.LabelIsValue)
        self.setDecimals(0)  # calls updateText
        validator = QDoubleValidator(self)
        validator.setNotation(QDoubleValidator.Notation.ScientificNotation)
        self.setValidator(validator)

        slider.rangeChanged.connect(self.setRange)
        slider.rangeChanged.connect(self._update_size)
        self.setAlignment(alignment)
        self.setStyleSheet("background:transparent; border: 0;")
        self.editingFinished.connect(self._editing_finished)
        self.editingFinished.connect(self._silent_clear_focus)
        self._update_size()

    def _editing_finished(self):
        self._silent_clear_focus()
        self.setValue(float(self.text()))
        self.valueEdited.emit(self.value())

    def setRange(self, min_: float, max_: float) -> None:
        if self._mode == EdgeLabelMode.LabelIsRange:
            max_val = max(abs(min_), abs(max_))
            n_digits = max(len(str(int(max_val))), 7)
            upper_bound = int("9" * n_digits)
            self._min = -upper_bound
            self._max = upper_bound
            self._update_size()
        else:
            max_ = max(max_, min_)
            self._min = min_
            self._max = max_

    def setDecimals(self, prec: int) -> None:
        # super().setDecimals(prec)
        self._decimals = prec
        self.updateText()
        self._update_size()

    def decimals(self) -> int:
        """Return the number of decimals used in the label."""
        return self._decimals

    def value(self) -> float:
        return self._value

    def setValue(self, val: Any) -> None:
        if self._clamp_values:
            if val < self._min:
                val = self._min
            elif val > self._max:
                val = self._max
        self._value = val
        self.updateText()

    def _format_value(self, value):
        val = float(value)
        use_scientific = (abs(val) < 0.0001 or abs(val) > 9999999.0) and val != 0.0
        font_metrics = QFontMetrics(self.font())
        eight_len = _fm_width(font_metrics, "8")

        available_chars = self.width() // eight_len

        total, _fraction = f"{val:.<f}".split(".")

        if len(total) > available_chars:
            use_scientific = True

        if self._decimals < 0:
            if use_scientific:
                mantissa, exponent = f"{val:.{available_chars}e}".split("e")
                mantissa = mantissa.rstrip("0").rstrip(".")
                if len(mantissa) + len(exponent) + 1 < available_chars:
                    text = f"{mantissa}e{exponent}"
                else:
                    decimals = max(available_chars - len(exponent) - 3, 2)
                    text = f"{val:.{decimals}e}"

            else:
                decimals = max(available_chars - len(total) - 1, 2)
                text = f"{val:.{decimals}f}"
                text = text.rstrip("0").rstrip(".")
        else:
            if use_scientific:
                mantissa, exponent = f"{val:.{self._decimals}e}".split("e")
                mantissa = mantissa.rstrip("0").rstrip(".")
                text = f"{mantissa}e{exponent}"
            else:
                text = f"{val:.{self._decimals}f}"
        if text == "":
            text = "0"
        return text

    def updateText(self) -> None:
        text = self._format_value(self._value)
        self.setText(self._fitting(text))
        if self._mode == EdgeLabelMode.LabelIsRange:
            self._update_size()

    def minimum(self):
        return self._min

    def setMaximum(self, max_: float) -> None:
        self.setRange(self._min, max_)

    def maximum(self):
        return self._max

    def setMinimum(self, min_: float) -> None:
        self.setRange(min_, self._max)

    def setMode(self, opt: EdgeLabelMode) -> None:
        self._mode = opt
        self._update_size()

    def prefix(self) -> str:
        return self._prefix

    def setPrefix(self, prefix: str) -> None:
        self._prefix = prefix
        self._update_text_margins()
        self._update_size()
        self.update()  # (it's painted: see `paintEvent`)

    def suffix(self) -> str:
        return self._suffix

    def setSuffix(self, suffix: str) -> None:
        self._suffix = suffix
        self._update_text_margins()
        self._update_size()
        self.update()  # (it's painted: see `paintEvent`)

    # --------------- private ----------------

    def _silent_clear_focus(self) -> None:
        with signals_blocked(self):
            self.clearFocus()

    def _get_size(self):
        # fontmetrics to measure the width of text
        fm = QFontMetrics(self.font())
        h = self.sizeHint().height()
        fixed_content = self.prefix() + self.suffix() + " "

        if self._mode & EdgeLabelMode.LabelIsValue:
            # determine width based on min/max/specialValue, formatted
            # with current settings to ensure spacing is correct
            mintext = self._format_value(self.minimum())[:18]
            maxtext = self._format_value(self.maximum())[:18]
            w = max(0, _fm_width(fm, mintext + fixed_content))
            w = max(w, _fm_width(fm, maxtext + fixed_content))
            if self._prefix or self._suffix:  # (the number has no room to spare)
                # also the widest plain numbers (larger ones are in scientific
                # notation: see `_format_value`), with automatic decimals: at least 2
                decimals = self._decimals if self._decimals >= 0 else 2
                lo, hi = self.minimum(), self.maximum()
                for v in (lo, hi, -9999999, 9999999):
                    if abs(v := min(max(v, lo), hi)) <= 9999999:
                        text = f"{v:.{decimals}f}"[:18] + fixed_content
                        w = max(w, _fm_width(fm, text))
            if self._mode & EdgeLabelMode.LabelIsRange:
                w += 8  # it seems as thought suffix() is not enough
        else:
            w = max(0, _fm_width(fm, self._format_value(self.value()))) + 3

        w += 3  # cursor blinking space
        # get the final size hint
        opt = QStyleOption()
        # self.initStyleOption(opt)
        return self.style().sizeFromContents(
            QStyle.ContentsType.CT_LineEdit, opt, QSize(w, h), self
        )

    def _update_size(self, *_: Any) -> None:
        self.setFixedSize(self._get_size())

    def validate(
        self, input_: str | None, pos: int
    ) -> tuple[QValidator.State, str, int]:
        # fake like an integer spinbox
        if input_ and "." in input_ and self.decimals() < 1:
            return QValidator.State.Invalid, input_, len(input_)
        return super().validate(input_, pos)

    def _contents(self) -> QRect:
        # where the style puts the text (before the text margins)
        opt = QStyleOptionFrame()
        self.initStyleOption(opt)
        return self.style().subElementRect(
            QStyle.SubElement.SE_LineEditContents, opt, self
        )

    def _fitting(self, text: str) -> str:
        # beside a prefix or suffix, with fewer digits if the number doesn't fit
        if not (self._prefix or self._suffix):
            return text
        fm = self.fontMetrics()
        room = self._contents().width() - 2 * _TEXT_INDENT
        val = float(self._value)
        mantissa, sci, _ = text.partition("e")
        decimals = len(mantissa.partition(".")[2])
        texts = [text]
        if not sci:  # (fewer decimals, but not none for a fraction: "0.5" isn't "0")
            texts += [f"{val:.{d}f}" for d in range(decimals - 1, abs(val) < 1, -1)]
        for d in range(decimals - 1 if sci else 2, -1, -1):
            mantissa, _, exponent = f"{val:.{d}e}".partition("e")
            texts.append(f"{mantissa.rstrip('0').rstrip('.')}e{exponent}")
        texts.append(f"{val:.{max(self._decimals, 0)}f}")  # (rounded to the decimals)
        # (they fit if the whole text would: see `_update_text_margins`; otherwise
        # Qt scrolls it, as in `paintEvent`)
        width = fm.horizontalAdvance
        fits = [t for t in texts if width(self._prefix + t + self._suffix) + 1 <= room]
        return fits[0] if fits else min(texts, key=width)

    def _update_text_margins(self, *_: Any) -> None:
        # leave room for the prefix and suffix, so that the number is where it would
        # be if they were part of the text (rounded as Qt rounds the text's width)
        fm = self.fontMetrics()
        left = fm.horizontalAdvance(self._prefix)
        right = fm.horizontalAdvance(self._prefix + self.text() + self._suffix)
        right -= left + fm.horizontalAdvance(self.text())
        margins = QMargins(left, 0, right, 0)
        if margins != self.textMargins():
            self.setTextMargins(margins)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not (self._prefix or self._suffix):
            return
        # draw the prefix and suffix (in the text margins) where Qt would draw them if
        # they were part of the text: Qt aligns the number as below, unless it's
        # scrolled (it doesn't fit), following `QLineEdit::paintEvent`
        rect = self._contents().marginsRemoved(self.textMargins())
        room = rect.width() - 2 * _TEXT_INDENT
        used = self.fontMetrics().horizontalAdvance(self.text()) + 1
        align = QStyle.visualAlignment(self.layoutDirection(), self.alignment())
        fm = QFontMetricsF(self.font())
        if used > room:  # (scrolled: put them at the ends of the number's room)
            left = rect.x() - fm.horizontalAdvance(self._prefix)
            right = rect.right() + 1.0
        else:
            scroll = 0
            if align & Qt.AlignmentFlag.AlignRight:
                scroll = used - room + 1
            elif align & Qt.AlignmentFlag.AlignHCenter:
                scroll = int((used - room) / 2)
            left = rect.x() + _TEXT_INDENT - scroll - self.textMargins().left()
            right = left + fm.horizontalAdvance(self._prefix + self.text())
        baseline = self.cursorRect().y() + fm.ascent()  # (as Qt draws the text)
        painter = QPainter(self)
        painter.setPen(self.palette().color(QtGui.QPalette.ColorRole.Text))
        painter.drawText(QPointF(left, baseline), self._prefix)
        painter.drawText(QPointF(right, baseline), self._suffix)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # fit the number to its new room, unless the user is editing it (and only if
        # it changes: setting the same text would still move the cursor)
        if (self._prefix or self._suffix) and not self.isModified():
            text = self._fitting(self._format_value(self._value))
            if text != self.text():
                self.setText(text)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._update_text_margins()

    def showEvent(self, event: Any) -> None:
        # need to update size after showing
        # to handle the qss font size change
        super().showEvent(event)
        self._update_size()


# how far Qt's line edits indent their text (`QLineEditPrivate::horizontalMargin`: 2px
# since Qt 4.8, on all platforms)
_TEXT_INDENT = 2


def _fm_width(fm: QFontMetrics, text: str) -> int:
    if hasattr(fm, "horizontalAdvance"):
        return fm.horizontalAdvance(text)
    return fm.width(text)
