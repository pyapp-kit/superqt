import pytest
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QWidget

from superqt import QLabeledMappedSlider


def test_constructor_overloads(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    assert QLabeledMappedSlider(parent).parent() is parent
    slider = QLabeledMappedSlider(Qt.Orientation.Vertical, parent)
    assert slider.orientation() == Qt.Orientation.Vertical


def test_log_mapping(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    slider.setRange(1, 1000)

    # if range is 1-1000 then the first third should be 1-10
    slider._slider.setValue(1.0 / 3.0)
    assert slider.value() == pytest.approx(10)

    # 100 should be at 2/3, where the last third starts
    slider.setValue(100)
    assert slider._slider.value() == pytest.approx(2.0 / 3.0)

    # and if we set the value to 10, the slider should be at 1/3
    slider.setValue(10)
    assert slider._slider.value() == pytest.approx(1.0 / 3.0)

    # and the value 1 should be at the start of the slider
    slider.setValue(1)
    assert slider._slider.value() == pytest.approx(0)

    # now test 0.001 to 1
    slider.setRange(0.001, 1)

    # first third should be 0.001 to 0.01
    slider.setValue(0.01)
    assert slider._slider.value() == pytest.approx(1.0 / 3.0)

    # test that setting the start range to 0 raises an error
    with pytest.raises(ValueError, match="minimum must be greater than 0"):
        slider.setRange(0.0, 1000)


def test_log_zero_mapping(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    slider.setMapping("log_zero")
    slider.setRange(0.001, 1)

    # same as "log": 0.001 to 1 is three decades, so 0.01 is at 1/3
    slider.setValue(0.01)
    assert slider._slider.value() == pytest.approx(1.0 / 3.0)
    slider._slider.setValue(2.0 / 3.0)
    assert slider.value() == pytest.approx(0.1)

    # unlike "log", the far left of the slider is 0
    slider._slider.setValue(0)
    assert slider.value() == 0

    # 0 can also be set from code, and moves the handle to the far left
    slider.setValue(1)
    slider.setValue(0)
    assert slider.value() == 0
    assert slider._slider.value() == 0

    # values between 0 and the minimum become the minimum
    slider.setValue(0.0005)
    assert slider.value() == 0.001

    # switching to "log", where 0 isn't allowed, moves 0 up to the minimum
    slider.setValue(0)
    slider.setMapping("log")
    assert slider.value() == 0.001

    # the minimum itself must still be greater than 0
    slider.setMapping("log_zero")
    with pytest.raises(ValueError, match="minimum must be greater than 0"):
        slider.setRange(0, 1)


def test_power_mapping(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    slider.setMapping("power")
    slider.setExponent(1)
    lo, hi = 0, 1000
    slider.setRange(lo, hi)

    # value = lo + (hi - lo) * position**exponent, position from 0 to 1
    position = 0.5

    slider._slider.setValue(position)
    value = lo + (hi - lo) * position**1  # 500: exponent 1 is a normal slider
    assert slider.value() == pytest.approx(value)

    slider.setExponent(2)
    slider._slider.setValue(position)
    value = lo + (hi - lo) * position**2  # 250: more room for small values
    assert slider.value() == pytest.approx(value)

    # the other way: setting the value moves the handle back to the position
    # (go to hi first, so setting 250 is a real change)
    slider.setValue(hi)
    slider.setValue(value)
    assert slider._slider.value() == pytest.approx(position)


def test_set_value_is_exact_and_clamped(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    slider.setMapping("power")
    slider.setRange(0, 0.5)
    values = []
    slider.valueChanged.connect(values.append)

    slider.setValue(0.005)
    assert slider.value() == 0.005

    slider.setValue(0.005)
    assert values == [0.005]

    slider.setValue(2)
    assert slider.value() == 0.5


def test_typing_in_label(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    slider.setMapping("power")
    slider.setRange(0, 1000)

    slider._label.setText("250")
    slider._label.editingFinished.emit()
    assert slider.value() == 250
    assert slider._slider.value() == pytest.approx(0.25 ** (1 / 3))


def test_bad_input_is_refused(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)

    with pytest.raises(ValueError):
        slider.setRange(0, 1)
    with pytest.raises(ValueError):
        slider.setMapping("sin")
    with pytest.raises(ValueError):
        slider.setExponent(0)
