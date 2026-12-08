# QLabeledMappedSlider

[`QLabeledDoubleSlider`](./qlabeleddoubleslider.md) variant where the slider position is mapped to the value using a log curve (optionally with 0 at the far left) or a power curve.

```python
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QApplication, QFormLayout, QWidget

from superqt import QLabeledMappedSlider

app = QApplication([])

# log: 1 to 100, so the middle is 10
log = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log.setMapping("log")
log.setRange(1, 100)
log.setValue(10)

# log_zero: 0 at the far left, then log from 0.001 to 1
log_zero = QLabeledMappedSlider(Qt.Orientation.Horizontal)
log_zero.setMapping("log_zero")
log_zero.setRange(0, 1)
log_zero.setLogStart(0.001)

# power: 0 to 1000, and exponent 2 puts 250 in the middle
power = QLabeledMappedSlider(Qt.Orientation.Horizontal)
power.setMapping("power")
power.setExponent(2)
power.setRange(0, 1000)
power.setValue(250)

widget = QWidget()
layout = QFormLayout(widget)
layout.addRow("log", log)
layout.addRow("log_zero", log_zero)
layout.addRow("power", power)
widget.show()

app.exec_()
```

{{ show_widget() }}

{{ show_members('superqt.QLabeledMappedSlider') }}
