from collections.abc import Iterable
from typing import Any
from unittest.mock import Mock

import pytest
from qtpy.QtCore import QEvent, QObject, Qt
from qtpy.QtGui import QFocusEvent, QFont
from qtpy.QtWidgets import (
    QApplication,
    QLineEdit,
    QSlider,
    QStyle,
    QStyleOptionFrame,
    QWidget,
)

from superqt import (
    QLabeledDoubleRangeSlider,
    QLabeledDoubleSlider,
    QLabeledRangeSlider,
    QLabeledSlider,
)
from superqt.sliders._labeled import _TEXT_INDENT, SliderLabel


def test_labeled_slider_api(qtbot):
    slider = QLabeledRangeSlider()
    qtbot.addWidget(slider)
    slider.hideBar()
    slider.showBar()
    slider.setBarVisible()
    slider.setBarMovesAllHandles()
    slider.setBarIsRigid()


def test_slider_connect_works(qtbot):
    slider = QLabeledSlider()
    qtbot.addWidget(slider)

    slider._label.editingFinished.emit()


@pytest.mark.parametrize("cls", [QLabeledSlider, QLabeledDoubleSlider])
def test_edge_label_position_no_label(cls, qtbot):
    slider = cls()
    qtbot.addWidget(slider)
    slider.setEdgeLabelPosition(cls.LabelPosition.NoLabel)
    slider.setValue(20)  # (used to raise: the label had been deleted)
    slider.setEdgeLabelPosition(cls.LabelPosition.LabelsRight)
    slider.setValue(30)
    assert slider._label.value() == 30


@pytest.mark.parametrize(
    "alignment",
    [
        Qt.AlignmentFlag.AlignRight,
        Qt.AlignmentFlag.AlignLeft,
        Qt.AlignmentFlag.AlignCenter,
    ],
)
def test_edge_label_shows_range(alignment, qtbot):
    """The " / maximum" looks exactly as if it were part of the label's text."""
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)
    mode = slider.EdgeLabelMode
    slider.setEdgeLabelMode(mode.LabelIsValue | mode.LabelIsRange)
    slider.setDecimals(-1)
    slider.setRange(0, 1)
    label = slider._label
    label.setAlignment(alignment)
    whole = SliderLabel(QSlider(), alignment=alignment)
    qtbot.addWidget(whole)

    def looks_whole() -> bool:
        whole.setFont(label.font())
        whole.setFixedSize(label.size())
        QLineEdit.setText(whole, label.text() + label.suffix())
        return label.grab().toImage() == whole.grab().toImage()

    slider.setValue(0.5)
    assert label.text() == "0.5"  # (the user edits only the number)
    assert looks_whole()
    slider.setRange(0, 2)  # (the value doesn't change: only the suffix)
    assert looks_whole()
    font = label.font()
    font.setPointSize(font.pointSize() - 2)
    label.setFont(font)
    assert looks_whole()


@pytest.mark.parametrize(
    "cls, decimals, range_, value, text",
    [
        (QLabeledSlider, 0, (-10_000_000, 10_000_000), 1_234_567, "1234567"),
        (QLabeledDoubleSlider, 5, (0, 1000), 0, "0.00000"),  # (set before the range)
        (QLabeledDoubleSlider, -1, (0, 1), 1 / 3, None),  # (as many decimals as fit)
        (QLabeledDoubleSlider, 2, (-1, 0), -1.23e-100, None),  # (fewer digits)
    ],
)
def test_edge_label_range_fits(cls, decimals, range_, value, text, qtbot):
    """A value isn't cut off by the " / maximum" (with fewer digits, if needed)."""
    slider = cls()
    qtbot.addWidget(slider)
    mode = slider.EdgeLabelMode
    slider.setEdgeLabelMode(mode.LabelIsValue | mode.LabelIsRange)
    if cls is QLabeledDoubleSlider:
        slider.setDecimals(decimals)
    slider.setRange(*range_)
    slider.setValue(value)
    slider.show()  # (Qt resizes hidden widgets when shown)
    label = slider._label
    opt = QStyleOptionFrame()
    label.initStyleOption(opt)
    rect = label.style().subElementRect(
        QStyle.SubElement.SE_LineEditContents, opt, label
    )
    room = rect.marginsRemoved(label.textMargins()).width() - 2 * _TEXT_INDENT
    # (or Qt scrolls the text, as `QLineEdit::paintEvent` does)
    assert label.fontMetrics().horizontalAdvance(label.text()) + 1 <= room
    if text is not None:
        assert label.text() == text


class _PaintCounter(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Paint:
            self.count += 1
        return False


def test_edge_label_repaints_new_maximum(qtbot):
    """A new maximum is shown, even if the label's size doesn't change."""
    slider = QLabeledSlider()
    qtbot.addWidget(slider)
    mode = slider.EdgeLabelMode
    slider.setEdgeLabelMode(mode.LabelIsValue | mode.LabelIsRange)
    slider.setRange(0, 100)
    counter = _PaintCounter()
    slider._label.installEventFilter(counter)
    slider.show()
    qtbot.waitUntil(lambda: counter.count > 0)
    QApplication.processEvents()
    counter.count = 0
    slider.setMaximum(200)  # (as wide as 100: only " / 100" changes)
    qtbot.waitUntil(lambda: counter.count > 0)


def test_label_tabular_digits(qtbot):
    slider = QLabeledSlider()
    qtbot.addWidget(slider)
    font = slider._label.font()
    if hasattr(font, "featureValue"):  # (Qt >= 6.7)
        assert font.featureValue(QFont.Tag("tnum")) == 1


def test_new_handle_labels_keep_decimals(qtbot):
    slider = QLabeledDoubleRangeSlider()
    qtbot.addWidget(slider)
    slider.setDecimals(3)
    slider.setValue((0.1, 0.5, 0.9))  # (a third handle: new labels)
    assert [lbl.text() for lbl in slider._handle_labels] == ["0.100", "0.500", "0.900"]


def _assert_types(args: Iterable[Any], type_: type):
    # sourcery skip: comprehension-to-generator
    assert all(isinstance(v, type_) for v in args), "invalid type"


@pytest.mark.parametrize("cls", [QLabeledDoubleSlider, QLabeledSlider])
def test_labeled_signals(cls, qtbot):
    gslider = cls()
    qtbot.addWidget(gslider)

    type_ = float if cls == QLabeledDoubleSlider else int

    mock = Mock()
    gslider.valueChanged.connect(mock)
    with qtbot.waitSignal(gslider.valueChanged):
        gslider.setValue(10)
    mock.assert_called_once_with(10)
    _assert_types(mock.call_args.args, type_)

    mock = Mock()
    gslider.rangeChanged.connect(mock)
    with qtbot.waitSignal(gslider.rangeChanged):
        gslider.setMinimum(3)
    mock.assert_called_once_with(3, 99)
    _assert_types(mock.call_args.args, type_)

    mock.reset_mock()
    with qtbot.waitSignal(gslider.rangeChanged):
        gslider.setMaximum(15)
    mock.assert_called_once_with(3, 15)
    _assert_types(mock.call_args.args, type_)

    mock.reset_mock()
    with qtbot.waitSignal(gslider.rangeChanged):
        gslider.setRange(1, 2)
    mock.assert_called_once_with(1, 2)
    _assert_types(mock.call_args.args, type_)


@pytest.mark.parametrize(
    "cls", [QLabeledDoubleSlider, QLabeledRangeSlider, QLabeledSlider]
)
def test_editing_finished_signal(cls, qtbot):
    mock = Mock()
    slider = cls()
    qtbot.addWidget(slider)
    slider.editingFinished.connect(mock)
    if hasattr(slider, "_label"):
        slider._label.editingFinished.emit()
    else:
        slider._min_label.editingFinished.emit()
    mock.assert_called_once()


def test_editing_float(qtbot):
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)
    slider._label.setValue(0.5)
    slider._label.editingFinished.emit()
    assert slider.value() == 0.5


def test_slider_label_value(qtbot):
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)

    slider.setRange(-180, 180)
    assert slider._label._min == -180
    assert slider._label._max == 180

    slider.setValue(150)
    assert slider.value() == 150 == slider._label.value()

    slider.setValue(-90)
    assert slider.value() == -90 == slider._label.value()


def test_range_slider_handle_label_editing(qtbot):
    slider = QLabeledRangeSlider()
    qtbot.addWidget(slider)
    slider.show()
    assert slider.value() == (20, 80)

    # simulate editing the second handle label to 50
    slider._handle_labels[1].setValue(50)
    slider._handle_labels[1].editingFinished.emit()
    assert slider.value() == (20, 50)

    # simulate editing the first handle label to 10
    slider._handle_labels[0].setValue(10)
    slider._handle_labels[0].editingFinished.emit()
    assert slider.value() == (10, 50)


def test_range_slider_handle_label_resyncs_when_blocked(qtbot):
    slider = QLabeledRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(0, 100)
    slider.setValue((20, 50, 80))
    label = slider._handle_labels[1]

    # the middle handle can't pass the upper handle, so typing 500 twice
    # leaves the value unchanged on the second edit
    for _ in range(2):
        label.setText("500")
        label.editingFinished.emit()
        assert slider.value() == (20, 79, 80)
        assert label.value() == 79
        assert label.text() == "79"


def _type_into(label, text: str) -> None:
    label.setText(text)
    label.editingFinished.emit()


@pytest.mark.parametrize("cls", [QLabeledRangeSlider, QLabeledDoubleRangeSlider])
def test_expand_range_on_handle_edit(cls, qtbot):
    slider = cls()
    qtbot.addWidget(slider)
    slider.setRange(0, 100)
    slider.setValue((20, 80))
    lo, hi = slider._handle_labels

    # off by default: typed values are clamped
    assert not slider.expandRangeOnHandleEdit()
    with qtbot.waitSignal(hi.valueEdited) as blocker:
        _type_into(hi, "150")
    assert blocker.args == [100.0]
    _type_into(lo, "-50")
    assert (slider.minimum(), slider.maximum()) == (0, 100)

    slider.setExpandRangeOnHandleEdit(True)
    _type_into(hi, "150")
    _type_into(lo, "-50")
    assert (slider.minimum(), slider.maximum()) == (-50, 150)
    assert slider.value() == (-50, 150)

    # range only grows on the side a handle can actually move toward
    _type_into(lo, "500")
    _type_into(hi, "-500")
    assert (slider.minimum(), slider.maximum()) == (-50, 150)
    assert [lo.value(), hi.value()] == list(slider.value())

    slider.setExpandRangeOnHandleEdit(False)
    _type_into(hi, "500")
    assert slider.maximum() == 150


def test_expand_range_on_handle_edit_middle_handle(qtbot):
    slider = QLabeledRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(0, 100)
    slider.setExpandRangeOnHandleEdit(True)
    slider.setValue((20, 50, 80))  # recreates handle labels

    _type_into(slider._handle_labels[1], "500")
    assert slider.maximum() == 100
    _type_into(slider._handle_labels[2], "500")
    assert slider.maximum() == 500


def test_slider_label_decimals_update_text(qtbot):
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)

    # Set a value with default 2 decimals
    slider.setValue(3.14159)
    assert slider.value() == 3.14159
    assert slider._label.text() == "3.14"

    slider.setDecimals(0)
    assert slider._label.text() == "3"

    slider.setDecimals(4)
    assert slider._label.text() == "3.1416"


def test_qlabeled_range_slider_large_range_does_not_typeerror(qtbot):
    """Regression for examples/labeled_sliders.py on Windows/PyQt6 (#308)."""
    sld = QLabeledRangeSlider()
    qtbot.addWidget(sld)
    big = 10**11
    # setRange should not raise TypeError from rangeChanged.emit
    sld.setRange(0, big)
    assert sld.minimum() == 0
    assert sld.maximum() == big
    # example also sets a large value tuple
    sld.setValue((20, 60 * 10**9))
    v = sld.value()
    assert v[0] == 20
    assert v[1] == 60 * 10**9


def _focused_label(qtbot, slider):
    """Show `slider`, and focus its (last) label, as a user clicking into it."""
    with qtbot.waitActive(slider):
        slider.show()
        slider.activateWindow()
    is_range = isinstance(slider.value(), tuple)
    label = slider._handle_labels[-1] if is_range else slider._label
    label.setFocus()
    assert label.hasFocus()
    label.selectAll()
    return label


@pytest.mark.parametrize(
    "cls",
    [
        QLabeledSlider,
        QLabeledDoubleSlider,
        QLabeledRangeSlider,
        QLabeledDoubleRangeSlider,
    ],
)
@pytest.mark.parametrize("finish", ["enter", "focus out"])
def test_type_value_into_focused_label(cls, finish, qtbot):
    """Typing a value into a label, then pressing Enter (or leaving), sets it."""
    slider = cls()
    qtbot.addWidget(slider)
    is_range = isinstance(slider.value(), tuple)
    slider.setValue((20, 72) if is_range else 72)
    label = _focused_label(qtbot, slider)
    qtbot.keyClicks(label, "42")
    if finish == "enter":
        qtbot.keyClick(label, Qt.Key.Key_Return)
    else:
        label.clearFocus()
    value = slider.value()
    assert (value[-1] if is_range else value) == 42


@pytest.mark.parametrize("cls", [QLabeledSlider, QLabeledDoubleSlider])
def test_type_value_with_range_suffix(cls, qtbot):
    """Typing a value works when the label shows "value / maximum"."""
    slider = cls()
    qtbot.addWidget(slider)
    slider.setEdgeLabelMode(
        cls.EdgeLabelMode.LabelIsValue | cls.EdgeLabelMode.LabelIsRange
    )
    slider.setValue(72)
    label = _focused_label(qtbot, slider)
    qtbot.keyClicks(label, "42")
    qtbot.keyClick(label, Qt.Key.Key_Return)
    assert slider.value() == 42


def test_context_menu_keeps_typed_text(qtbot):
    """Opening and closing the label's context menu keeps what was typed."""
    slider = QLabeledSlider()
    qtbot.addWidget(slider)
    slider.setEdgeLabelMode(
        slider.EdgeLabelMode.LabelIsValue | slider.EdgeLabelMode.LabelIsRange
    )
    slider.setValue(72)
    label = _focused_label(qtbot, slider)
    qtbot.keyClicks(label, "42")
    menu = label.createStandardContextMenu()
    qtbot.addWidget(menu)
    menu.popup(label.mapToGlobal(label.rect().center()))
    QApplication.processEvents()
    assert label.hasFocus()  # (the menu has no focus widget)
    assert label.text() == "42"
    # when the menu closes, Qt sends this to the label, as it kept the focus (but
    # some platforms, like offscreen, deactivate the window instead)
    event = QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.PopupFocusReason)
    QApplication.sendEvent(label, event)
    assert label.text() == "42"
    menu.close()


@pytest.mark.parametrize("cls", [QLabeledSlider, QLabeledDoubleSlider])
@pytest.mark.parametrize(
    "change", [None, "value", "range", "value and range", "value and prefix"]
)
def test_switch_windows_while_typing(cls, change, qtbot):
    """Unfinished typing is kept while another window is active."""
    slider = cls()
    qtbot.addWidget(slider)
    slider.setEdgeLabelMode(
        cls.EdgeLabelMode.LabelIsValue | cls.EdgeLabelMode.LabelIsRange
    )
    slider.setValue(72)
    label = _focused_label(qtbot, slider)
    qtbot.keyClick(label, Qt.Key.Key_Backspace)  # (empty: not a number yet)
    other = QWidget()
    qtbot.addWidget(other)
    with qtbot.waitActive(other):
        other.show()
        other.activateWindow()
    assert label.text() == ""
    set_value = change in ("value", "value and range", "value and prefix")
    if set_value:  # (the app changes it meanwhile)
        slider.setValue(50)
    if change in ("range", "value and range"):
        slider.setRange(0, 200)
    elif change == "value and prefix":
        slider._label.setPrefix("$")
    with qtbot.waitActive(slider):
        slider.activateWindow()
    assert label.hasFocus()
    fifty = "50" if cls is QLabeledSlider else "50.00"
    assert label.text() == (fifty if set_value else "")
    if not set_value:
        qtbot.keyClicks(label, "42")
    qtbot.keyClick(label, Qt.Key.Key_Return)
    assert slider.value() == (50 if set_value else 42)


@pytest.mark.parametrize("cls", [QLabeledSlider, QLabeledDoubleSlider])
@pytest.mark.parametrize("show_range", [False, True])
def test_range_change_while_typing_keeps_cursor(cls, show_range, qtbot):
    """A range change (by the app) while typing in the label doesn't move the cursor."""
    slider = cls()
    qtbot.addWidget(slider)
    if show_range:  # (" / maximum" changes too, and so does the label's width)
        mode = slider.EdgeLabelMode
        slider.setEdgeLabelMode(mode.LabelIsValue | mode.LabelIsRange)
    slider.setValue(72)
    label = _focused_label(qtbot, slider)
    label.setCursorPosition(1)
    slider.setRange(0, 200)
    assert label.cursorPosition() == 1
