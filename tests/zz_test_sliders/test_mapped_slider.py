import pytest

from superqt import QLabeledMappedSlider


@pytest.fixture
def slider(qtbot):
    slider = QLabeledMappedSlider()
    qtbot.addWidget(slider)
    return slider


@pytest.mark.parametrize(
    ("mapping", "exponent", "minimum", "value", "position"),
    [
        ("log", 1, 1, 10, 1 / 3),  # 1 to 1000: each decade gets a third
        ("power", 2, 0, 250, 1 / 2),  # exponent 2: more room for small values
    ],
)
def test_mappings(slider, mapping, exponent, minimum, value, position):
    slider.setMapping(mapping)
    slider.setExponent(exponent)
    slider.setRange(minimum, 1000)
    slider.setValue(value)
    assert slider._slider.value() == pytest.approx(position)
    # and moving the handle there gives the value back
    slider._slider.setValue(1)
    slider._slider.setValue(position)
    assert slider.value() == pytest.approx(value)


def test_log_zero(slider, qtbot):
    # 0 to 1040: the far left is 0, the log part starts at 1040 / 1000
    other = QLabeledMappedSlider()
    qtbot.addWidget(other)
    other.setMapping("power")
    other.setRange(0, 1040)
    other.setMapping("log_zero")
    assert other.logStart() == pytest.approx(1.04)

    # a "log" slider from 0.01 keeps that as its log part, with 0 added
    slider.setMapping("log_zero")
    assert (slider.minimum(), slider.logStart()) == (0, 0.01)
    slider.setLogStart(0.001)
    slider.setValue(0.01)  # 0.001 to 1 is three decades, so 0.01 is at 1/3
    assert slider._slider.value() == pytest.approx(1 / 3)
    slider._slider.setValue(0)  # the far left is 0
    assert slider.value() == 0
    slider.setValue(0.0005)  # between 0 and the log start: the log start
    assert slider.value() == 0.001

    # back to "log": the log start becomes the minimum, and 0 moves up to it
    slider.setValue(0)
    slider.setMapping("log")
    assert (slider.minimum(), slider.value()) == (0.001, 0.001)


def test_set_value_is_exact_and_clamped(slider):
    slider.setMapping("power")
    slider.setRange(0, 0.5)
    values = []
    slider.valueChanged.connect(values.append)
    slider.setValue(0.005)
    slider.setValue(0.005)  # the same value again sends nothing
    slider.setValue(2)  # above the maximum: the maximum
    assert values == [0.005, 0.5]


def test_label(slider):
    slider.setRange(0.001, 1)  # "log": enough decimals for the minimum
    slider.setValue(0.004)
    assert slider._label.text() == "0.0040"
    slider._label.editingFinished.emit()  # pressing Enter keeps the value
    assert slider.value() == pytest.approx(0.004)
    slider._label.setText("0.25")  # typing a value sets it
    slider._label.editingFinished.emit()
    assert slider.value() == 0.25
    slider.setDecimals(2)  # decimals set by hand are kept
    slider.setRange(0.0001, 1)
    assert slider.decimals() == 2


def test_slider_moved_sends_the_value(slider, qtbot):
    slider.setRange(0.001, 1)  # "log": the middle of the slider is 10**-1.5
    with qtbot.waitSignal(slider.sliderMoved) as moved:
        slider._slider.sliderMoved.emit(0.5)  # a drag sends the handle position
    assert moved.args[0] == pytest.approx(10**-1.5)


def test_bad_input_is_refused(slider):
    with pytest.raises(ValueError, match="greater than 0"):
        slider.setRange(0, 1)  # "log" can't start at 0
    with pytest.raises(ValueError):
        slider.setMapping("sin")
    with pytest.raises(ValueError):
        slider.setExponent(0)
    with pytest.raises(ValueError):
        slider.setLogStart(0)
    slider.setMapping("log_zero")
    with pytest.raises(ValueError, match="must be 0"):
        slider.setRange(0.001, 1)
