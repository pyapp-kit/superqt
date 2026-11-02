from qtpy.QtCore import Qt
from qtpy.QtWidgets import QApplication, QFormLayout, QWidget

from superqt import QLabeledDoubleSlider, QLabeledMappedSlider

app = QApplication([])

linear = QLabeledDoubleSlider(Qt.Orientation.Horizontal)
linear.setRange(0, 0.5)
linear.setDecimals(3)
linear.valueChanged.connect(lambda v: print("linear", v))

log = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log.setMapping("log")
log.setRange(0.001, 1)
log.setDecimals(4)
log.valueChanged.connect(lambda v: print("log", v))

log_zero = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log_zero.setMapping("log_zero")
log_zero.setRange(0.001, 1)
log_zero.setDecimals(4)
log_zero.valueChanged.connect(lambda v: print("log_zero", v))

power = QLabeledMappedSlider(Qt.Orientation.Horizontal)
power.setMapping("power")
power.setExponent(3)
power.setRange(0, 0.5)
power.setDecimals(4)
power.valueChanged.connect(lambda v: print("power", v))

w = QWidget()
layout = QFormLayout(w)
layout.addRow("linear (0 to 0.5)", linear)
layout.addRow("log (0.001 to 1)", log)
layout.addRow("log_zero (0, then 0.001 to 1)", log_zero)
layout.addRow("power 3 (0 to 0.5)", power)
w.resize(500, 150)
w.show()

app.exec()
