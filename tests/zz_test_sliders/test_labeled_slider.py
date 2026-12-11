import itertools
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
    for typed in ("1", "1.2", "0.25", "1.75", "0.5"):  # (as the user types)
        QLineEdit.setText(label, typed)
        assert looks_whole()
    font = label.font()
    font.setPointSize(font.pointSize() - 2)
    label.setFont(font)
    assert looks_whole()


def _fits(label: SliderLabel) -> bool:
    """Whether the label's number fits beside its suffix (unscrolled)."""
    opt = QStyleOptionFrame()
    label.initStyleOption(opt)
    rect = label.style().subElementRect(
        QStyle.SubElement.SE_LineEditContents, opt, label
    )
    room = rect.marginsRemoved(label.textMargins()).width() - 2 * _TEXT_INDENT
    # (or Qt scrolls the text, as `QLineEdit::paintEvent` does)
    return label.fontMetrics().horizontalAdvance(label.text()) + 1 <= room


@pytest.mark.parametrize("show_range", [False, True])
@pytest.mark.parametrize(
    "cls, decimals, range_, value, text",
    [
        (QLabeledSlider, 0, (-10_000_000, 10_000_000), 1_234_567, "1234567"),
        (QLabeledSlider, 0, (0, 999_999), 666_666, "666666"),
        (QLabeledDoubleSlider, 5, (0, 1000), 0, "0.00000"),
        (QLabeledDoubleSlider, 2, (0, 1e9), 1_234_567.89, "1234567.89"),
        (QLabeledDoubleSlider, 2, (0, 1e9), 123_456_789, "1.23e+08"),
        (QLabeledDoubleSlider, 0, (0, 99.99), 99.99, "100"),  # (rounded up: 3 digits)
        # (a tiny number beside larger ones: with fewer digits, or rounded)
        (QLabeledDoubleSlider, 2, (0, 1), 1.23e-5, "0.00"),
        (QLabeledDoubleSlider, 2, (0, 1000), 1.23e-5, "0.00"),  # (as precise as 0.01)
        (QLabeledDoubleSlider, 2, (-1, 0), -1.23e-100, "-0.00"),
        (QLabeledDoubleSlider, 5, (-1e-5, 1e-5), 0, "0"),
        # (a range of tiny numbers, like napari's contrast limits of tiny data)
        (QLabeledDoubleSlider, 27, (1e-25, 4e-25), 2.345678e-25, "2.35e-25"),
        (QLabeledDoubleSlider, 0, (1e-20, 8e20), 3e-20, "0"),
        (QLabeledDoubleSlider, 22, (1e-20, 8e20), 3.456e-20, "3.46e-20"),
        # (no more digits than a float has)
        (QLabeledDoubleSlider, 27, (0, 1), 2.3456e-25, "2.35e-25"),
        (QLabeledDoubleSlider, 27, (0, 1), 0.5, "0.50000000000000"),
        (QLabeledDoubleSlider, 27, (0, 1e9), 123_456_789.123, "1.23456789123e+08"),
        # (automatic decimals: as many as fit)
        (QLabeledDoubleSlider, -1, (0, 1), 1 / 3, "0.33"),
        (QLabeledDoubleSlider, -1, (0, 100), 33.333333, "33.333"),
        (QLabeledDoubleSlider, -1, (0, 0.001), 0.0005, "0.0005"),
        (QLabeledDoubleSlider, -1, (0, 1e-5), 3.333333e-6, "3.33e-06"),
        (QLabeledDoubleSlider, -1, (0, 1), 3.3e-9, "0"),  # (beside larger numbers)
    ],
)
def test_label_fits_value(cls, decimals, range_, value, text, show_range, qtbot):
    """A value is never cut off (shown with fewer digits, if needed)."""
    slider = cls()
    qtbot.addWidget(slider)
    if show_range:
        mode = slider.EdgeLabelMode
        slider.setEdgeLabelMode(mode.LabelIsValue | mode.LabelIsRange)
    if cls is QLabeledDoubleSlider:
        slider.setDecimals(decimals)
    slider.setRange(*range_)
    slider.setValue(value)
    slider.show()
    assert _fits(slider._label)
    assert slider._label.text() == text


@pytest.mark.parametrize(
    "decimals, range_, value, edges, handles",
    [
        (-1, (0, 1 / 3), (0.1, 0.2), ("0", "0.33"), ("0.1", "0.2")),
        # (napari's contrast limits of tiny data)
        (
            27,
            (1e-25, 4e-25),
            (1.5e-25, 3e-25),
            ("1e-25", "4e-25"),
            ("1.5e-25", "3e-25"),
        ),
    ],
)
def test_range_slider_labels_fit(decimals, range_, value, edges, handles, qtbot):
    """A range slider's edge and handle labels are never cut off (or overgrown)."""
    slider = QLabeledDoubleRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(*range_)
    slider.setDecimals(decimals)
    slider.setValue(value)
    slider.show()
    labels = [slider._min_label, slider._max_label, *slider._handle_labels]
    assert all(_fits(label) for label in labels)
    assert (slider._min_label.text(), slider._max_label.text()) == edges
    assert tuple(label.text() for label in slider._handle_labels) == handles


def test_edge_labels_sized_for_own_values(qtbot):
    """Each edge label of a range slider is sized for the range end it shows."""
    slider = QLabeledDoubleRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(0, 1e6)
    slider.show()
    assert (slider._min_label.text(), slider._max_label.text()) == (
        "0.00",
        "1000000.00",
    )
    assert slider._min_label.width() < slider._max_label.width()


@pytest.mark.parametrize(
    "decimals, range_, value",
    [(2, (0, 100), 33.333333), (-1, (0, 100), 33.333333), (-1, (0, 1e6), 12.345678)],
)
def test_label_ignores_call_order(decimals, range_, value, qtbot):
    """The label looks the same, whatever order it's set up in."""
    steps = {
        "decimals": lambda s: s.setDecimals(decimals),
        "range": lambda s: s.setRange(*range_),
        "value": lambda s: s.setValue(value),
        "show": lambda s: s.show(),
    }
    seen = set()
    for order in itertools.permutations(steps):
        slider = QLabeledDoubleSlider()
        qtbot.addWidget(slider)
        for step in order:
            steps[step](slider)
        slider.show()
        label = slider._label
        seen.add((label.text(), label.width(), label.height()))
    assert len(seen) == 1


@pytest.mark.parametrize("pixels", [9, 10, 11, 13])
def test_label_fits_every_value_in_small_fonts(pixels, qtbot):
    """No value is cut off, even where rounded digit widths tie (Qt < 6.7)."""
    slider = QLabeledSlider()
    qtbot.addWidget(slider)
    slider.setStyleSheet(f"font-size: {pixels}px;")
    slider.show()
    for value in range(100):
        slider.setValue(value)
        assert _fits(slider._label), value


@pytest.mark.parametrize("typed, maximum", [("150", 150), ("123456789", 9_999_999)])
def test_type_range_end_past_range(typed, maximum, qtbot):
    """A range end can be typed past the range (up to 7 digits, here)."""
    slider = QLabeledRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(0, 100)
    with qtbot.waitActive(slider):
        slider.show()
        slider.activateWindow()
    label = slider._max_label
    label.setFocus()
    label.selectAll()
    qtbot.keyClicks(label, typed)
    qtbot.keyClick(label, Qt.Key.Key_Return)
    assert slider.maximum() == maximum


@pytest.mark.parametrize("range_", [(0, 1), (1e-25, 4e-25)])
def test_narrow_range_far_from_handles(range_, qtbot):
    """A range can shrink far away from the handles (which then move into it)."""
    slider = QLabeledDoubleRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(-1e7, 1e7)
    slider.setValue((-9.7e6, 8e6))
    slider.show()
    slider.setRange(*range_)
    QApplication.processEvents()
    assert slider.value() == range_


def test_typed_value_is_refit_later(qtbot):
    """A typed value is reformatted like any other, once it's entered."""
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)
    slider.setDecimals(-1)
    slider.setRange(0.001, 1)
    label = _focused_label(qtbot, slider)
    qtbot.keyClicks(label, "0.1234")
    qtbot.keyClick(label, Qt.Key.Key_Return)
    assert label.text() == "0.1234"
    slider.setRange(0, 1)  # (with room for only 2 decimals)
    assert label.text() == "0.12"
    assert _fits(label)


@pytest.mark.parametrize("cls", [QLabeledRangeSlider, QLabeledDoubleRangeSlider])
@pytest.mark.parametrize("change", ["range", "style sheet", "handle labels' style"])
def test_handle_labels_follow_handles(cls, change, qtbot):
    """Handle labels stay over their handles when the edge labels resize."""

    def where(slider):
        return [label.pos() for label in slider._handle_labels]

    later, fresh = cls(), cls()
    for slider in (later, fresh):
        qtbot.addWidget(slider)
        slider.resize(400, 80)
    later.show()
    if change == "range":
        steps = [lambda s: s.setRange(0, 1e6), lambda s: s.setValue((2e5, 8e5))]
    elif change == "style sheet":
        steps = [lambda s: s.setStyleSheet("font-size: 24px;")]
    else:  # (taller handle labels, on a slider that doesn't move)
        steps = [
            lambda s: s.setEdgeLabelMode(s.EdgeLabelMode.LabelIsValue),
            lambda s: s.setRange(0, 100),
            lambda s: s.setStyleSheet("SliderLabel { padding: 0 6px; }"),
            lambda s: s.setStyleSheet("font-size: 20px;"),
        ]
    for step in steps:
        step(later)
        QApplication.processEvents()  # (as each change would be, in an app)
        step(fresh)
    fresh.show()
    qtbot.waitUntil(lambda: where(later) == where(fresh), timeout=1000)


def test_label_resizes_for_new_font(qtbot):
    """A font (or style sheet) set after the slider is shown resizes its label."""
    font = QFont(QApplication.font())
    font.setPointSize(font.pointSize() + 6)
    later, first = QLabeledDoubleSlider(), QLabeledDoubleSlider()
    for slider in (later, first):
        qtbot.addWidget(slider)
        slider.setRange(0, 100)
        slider.setValue(100)  # (the widest value)
    first._label.setFont(font)
    first.show()
    later.show()
    later._label.setFont(font)
    assert later._label.size() == first._label.size()
    sheet = "SliderLabel { font-size: 30px; padding: 0 6px; }"
    later.setStyleSheet(sheet)
    first.setStyleSheet(sheet)
    qtbot.waitUntil(lambda: later._label.font().pixelSize() == 30)
    assert later._label.size() == first._label.size()
    assert _fits(later._label)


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
@pytest.mark.parametrize("change", [None, "value", "range", "value and range"])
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
    set_value = change in ("value", "value and range")
    if set_value:  # (the app changes it meanwhile)
        slider.setValue(50)
    if change in ("range", "value and range"):
        slider.setRange(0, 200)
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
