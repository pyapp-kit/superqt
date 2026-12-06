from qtpy.QtCore import QRect, QSize, Qt
from qtpy.QtGui import QResizeEvent
from qtpy.QtWidgets import QLineEdit

from superqt import QElidingLineEdit

TEXT = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do"
ELLIPSIS = "…"


def test_init_text_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit(TEXT)
    qtbot.addWidget(wdg)
    oldsize = QSize(100, 20)
    wdg.resize(oldsize)
    assert wdg._elidedText().endswith(ELLIPSIS)
    newsize = QSize(500, 20)
    wdg.resize(newsize)
    wdg.resizeEvent(QResizeEvent(oldsize, newsize))  # for test coverage
    assert wdg._elidedText() == TEXT
    assert wdg.text() == TEXT


def test_set_text_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit()
    qtbot.addWidget(wdg)
    wdg.resize(500, 20)
    wdg.setText(TEXT)
    assert not wdg._elidedText().endswith(ELLIPSIS)
    wdg.resize(100, 20)
    assert wdg._elidedText().endswith(ELLIPSIS)


def test_set_elide_mode_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit()
    qtbot.addWidget(wdg)
    wdg.resize(500, 20)
    wdg.setText(TEXT)
    assert not wdg._elidedText().endswith(ELLIPSIS)
    wdg.resize(100, 20)
    # ellipses should be to the right
    assert wdg._elidedText().endswith(ELLIPSIS)

    # ellipses should be to the left
    wdg.setElideMode(Qt.TextElideMode.ElideLeft)
    assert wdg._elidedText().startswith(ELLIPSIS)
    assert wdg.elideMode() == Qt.TextElideMode.ElideLeft

    # no ellipses should be shown
    wdg.setElideMode(Qt.TextElideMode.ElideNone)
    assert ELLIPSIS not in wdg._elidedText()


def test_set_ellipses_width_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit()
    qtbot.addWidget(wdg)
    wdg.resize(500, 20)
    wdg.setText(TEXT)
    assert not wdg._elidedText().endswith(ELLIPSIS)
    wdg.setEllipsesWidth(int(wdg.width() / 2))
    assert wdg._elidedText().endswith(ELLIPSIS)


def test_ellipses_width_from_widget_width_eliding_line_edit(qtbot):
    """A large ellipses width is deducted from the widget's width."""
    wdg = QElidingLineEdit()
    qtbot.addWidget(wdg)
    wdg.setEllipsesWidth(40)
    fm = wdg.fontMetrics()
    for width in range(150, 250, 5):
        wdg.resize(width, 30)
        wdg.setText(TEXT)
        expected = fm.elidedText(TEXT, Qt.TextElideMode.ElideRight, width - 40)
        assert QLineEdit.text(wdg) == expected


def test_clear_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit(TEXT)
    qtbot.addWidget(wdg)
    wdg.clear()
    assert wdg.text() == ""


def test_set_text_with_focus_eliding_line_edit(qtbot):
    wdg = QElidingLineEdit("old text")
    qtbot.addWidget(wdg)
    with qtbot.waitActive(wdg):
        wdg.show()
        wdg.activateWindow()
    wdg.setFocus()
    wdg.setText(TEXT)
    assert QLineEdit.text(wdg) == TEXT  # (shown in full, for editing)


def test_set_text_while_typing_eliding_line_edit(qtbot):
    """Setting the text being typed (e.g. from a model) doesn't move the cursor."""
    wdg = QElidingLineEdit("time")
    qtbot.addWidget(wdg)
    with qtbot.waitActive(wdg):
        wdg.show()
        wdg.activateWindow()
    wdg.setFocus()
    wdg.textEdited.connect(wdg.setText)
    wdg.setCursorPosition(2)
    qtbot.keyClicks(wdg, "XY")
    assert wdg.text() == "tiXYme"


def test_elided_text_fits_eliding_line_edit(qtbot):
    """The elided text fits inside the frame and text margins.

    (Otherwise, the line edit scrolls it, cutting off its start.)
    """
    wdg = QElidingLineEdit(TEXT)
    qtbot.addWidget(wdg)
    wdg.setTextMargins(30, 0, 30, 0)
    wdg.resize(200, 30)
    wdg.setText(TEXT)
    assert QLineEdit.text(wdg).endswith(ELLIPSIS)

    # its start is drawn where a short (unscrolled) text's is
    ref = QLineEdit(TEXT[:10])  # (short enough to fit, whatever the font)
    qtbot.addWidget(ref)
    ref.setTextMargins(30, 0, 30, 0)
    ref.resize(200, 30)
    start = QRect(0, 0, 50, 30)  # (the margin, and a few letters)
    assert wdg.grab(start).toImage() == ref.grab(start).toImage()
