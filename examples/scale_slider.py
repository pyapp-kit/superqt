from qtpy.QtCore import Qt
from qtpy.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from superqt import QLabeledDoubleRangeSlider, QLabeledDoubleSlider

app = QApplication([])

sliders = {}
for name in ("linear", "log", "symlog"):
    slider = QLabeledDoubleSlider(Qt.Orientation.Horizontal)
    slider.setDecimals(4)
    slider.valueChanged.connect(lambda v, name=name: print(name, v))
    sliders[name] = slider
log_range = QLabeledDoubleRangeSlider(Qt.Orientation.Horizontal)
log_range.setDecimals(4)
log_range.valueChanged.connect(lambda v: print("log range", v))
sliders["log range"] = log_range

# one minimum and maximum for all the sliders, to try different ranges
minimum = QDoubleSpinBox()
maximum = QDoubleSpinBox()
for box, value in ((minimum, 0.001), (maximum, 1.0)):
    box.setRange(-1e6, 1e6)
    box.setDecimals(6)
    box.setValue(value)
threshold = QDoubleSpinBox()  # symlog only; 0 means the default, max / 1000
threshold.setRange(0, 1e6)
threshold.setDecimals(6)
message = QLabel()  # why a slider refused a range


def set_ranges() -> None:
    lo, hi = minimum.value(), maximum.value()
    refused = []
    for name, slider in sliders.items():
        try:
            slider.setRange(lo, hi)
        except ValueError as error:
            refused.append(f"{name}: {error}")
    message.setText("\n".join(refused))


for box in (minimum, maximum):
    box.valueChanged.connect(set_ranges)
set_ranges()
log, symlog = sliders["log"], sliders["symlog"]
log.setScale(log.Scale.Log)
log_range.setScale(log_range.Scale.Log)
log_range.setValue((0.01, 0.1))  # on 0.001 to 1, these sit at 1/3 and 2/3
symlog.setScale(symlog.Scale.Symlog)
threshold.valueChanged.connect(lambda v: symlog.setSymlogThreshold(v or None))

w = QWidget()
layout = QFormLayout(w)
range_row = QHBoxLayout()
range_row.addWidget(QLabel("minimum"))
range_row.addWidget(minimum)
range_row.addWidget(QLabel("maximum"))
range_row.addWidget(maximum)
range_row.addWidget(QLabel("symlog threshold (0: default)"))
range_row.addWidget(threshold)
layout.addRow("range", range_row)
for name, slider in sliders.items():
    layout.addRow(name, slider)
layout.addRow(message)
w.resize(800, 200)
w.show()

app.exec()
