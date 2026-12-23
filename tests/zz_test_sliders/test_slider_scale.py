import pytest

from superqt import QLabeledDoubleRangeSlider, QLabeledDoubleSlider

from ._testutil import _wheel_event


@pytest.fixture
def slider(qtbot):
    slider = QLabeledDoubleSlider()
    qtbot.addWidget(slider)
    return slider


def test_log(slider):
    slider.setRange(1, 1000)
    slider.setScale(slider.Scale.Log)
    inner = slider._slider
    assert inner._value_to_fraction(10) == pytest.approx(1 / 3)  # a third per decade
    assert inner._fraction_to_value(1 / 3) == pytest.approx(10)


def test_symlog(slider):
    slider.setRange(0, 1)
    slider.setScale(slider.Scale.Symlog)
    inner = slider._slider
    assert inner.symlogThreshold() == pytest.approx(0.001)  # max / 1000
    assert inner._value_to_fraction(0) == 0  # 0 is the left end
    assert (inner._fraction_to_value(0), inner._fraction_to_value(1)) == (0, 1)
    assert inner._fraction_to_value(inner._value_to_fraction(0.25)) == pytest.approx(
        0.25
    )

    # symmetric around 0
    slider.setRange(-1000, 1000)
    assert inner._value_to_fraction(0) == pytest.approx(0.5)
    assert inner._value_to_fraction(-10) == pytest.approx(
        1 - inner._value_to_fraction(10)
    )


def test_symlog_threshold(slider):
    slider.setRange(0, 1)
    slider.setScale(slider.Scale.Symlog)
    slider.setSymlogThreshold(0.01)
    assert slider._slider._value_to_fraction(0.01) == pytest.approx(0.15, abs=0.001)
    slider.setSymlogThreshold(None)  # back to the default, max / 1000
    assert slider.symlogThreshold() == pytest.approx(0.001)
    with pytest.raises(ValueError):
        slider.setSymlogThreshold(0)


def test_wheel_steps_along_the_slider(slider):
    slider.setRange(0.001, 1)
    slider.setScale(slider.Scale.Log)
    slider.setValue(0.001)
    slider._slider.wheelEvent(_wheel_event(120))  # one notch up
    assert 0.001 < slider.value() < 0.002  # linear would jump to about 0.03


def test_range_slider(qtbot):
    slider = QLabeledDoubleRangeSlider()
    qtbot.addWidget(slider)
    slider.setRange(0.001, 1)
    slider.setScale(slider.Scale.Log)
    slider.setValue((0.01, 0.1))  # a third and two thirds of the way along
    inner = slider._slider
    third = inner.MAX_DISPLAY / 3
    assert inner._optSliderPositions == pytest.approx([third, 2 * third], abs=1)


def test_set_value_is_exact_and_clamped(slider):
    slider.setRange(0.001, 0.5)
    slider.setScale(slider.Scale.Log)
    values = []
    slider.valueChanged.connect(values.append)
    slider.setValue(0.005)
    slider.setValue(0.005)  # the same value again sends nothing
    slider.setValue(2)  # above the maximum: the maximum
    assert values == [0.005, 0.5]


def test_bad_input_is_refused(slider):
    slider.setRange(0, 1)
    with pytest.raises(ValueError, match="greater than 0"):
        slider.setScale(slider.Scale.Log)  # log can't start at 0
    slider.setRange(0.001, 1)
    slider.setScale(slider.Scale.Log)
    with pytest.raises(ValueError, match="greater than 0"):
        slider.setRange(0, 1)
    with pytest.raises(ValueError):
        slider.setScale("sin")
