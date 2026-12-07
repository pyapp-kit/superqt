from qtpy.QtCore import Qt
from qtpy.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from superqt import QLabeledDoubleSlider, QLabeledMappedSlider

app = QApplication([])

linear = QLabeledDoubleSlider(Qt.Orientation.Horizontal)
linear.setDecimals(4)

log = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log.setMapping("log")

log_zero = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log_zero.setMapping("log_zero")

power = QLabeledMappedSlider(Qt.Orientation.Horizontal)
power.setMapping("power")
power.setExponent(3)
power.setDecimals(4)

sliders = {"linear": linear, "log": log, "log_zero": log_zero, "power 3": power}
for name, slider in sliders.items():
    slider.valueChanged.connect(lambda v, name=name: print(name, v))

# one minimum and maximum for all the sliders, to try different ranges;
# log_zero always runs from 0 to the maximum, with its own log start
minimum = QDoubleSpinBox()
maximum = QDoubleSpinBox()
log_start = QDoubleSpinBox()
for box, value in ((minimum, 0.001), (maximum, 1.0), (log_start, 0.001)):
    box.setRange(-1e6, 1e6)
    box.setDecimals(6)
    box.setValue(value)
message = QLabel()  # why a slider refused a range


def set_ranges() -> None:
    lo, hi = minimum.value(), maximum.value()
    refused = []
    for name, slider in sliders.items():
        try:
            if slider is log_zero:  # 0 at the far left, then log from log start
                slider.setRange(0, hi)
                slider.setLogStart(log_start.value())
            else:
                slider.setRange(lo, hi)
        except ValueError as error:
            refused.append(f"{name}: {error}")
    message.setText("\n".join(refused))


for box in (minimum, maximum, log_start):
    box.valueChanged.connect(set_ranges)
set_ranges()

w = QWidget()
layout = QFormLayout(w)
range_row = QHBoxLayout()
range_row.addWidget(QLabel("minimum"))
range_row.addWidget(minimum)
range_row.addWidget(QLabel("maximum"))
range_row.addWidget(maximum)
range_row.addWidget(QLabel("log start (log_zero only)"))
range_row.addWidget(log_start)
layout.addRow("range", range_row)
for name, slider in sliders.items():
    layout.addRow(name, slider)
layout.addRow(message)
w.resize(800, 200)
w.show()

app.exec()
