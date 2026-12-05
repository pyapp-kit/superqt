import platform
from unittest.mock import patch

import numpy as np
import pytest

try:
    from cmap import Colormap
except ImportError:
    pytest.skip("cmap not installed", allow_module_level=True)

from qtpy.QtCore import QRect, Qt
from qtpy.QtGui import QColor, QImage, QPainter, QPixmap
from qtpy.QtWidgets import (
    QLineEdit,
    QProxyStyle,
    QStyle,
    QStyleOptionViewItem,
    QWidget,
)

from superqt import QColormapComboBox
from superqt.cmap import (
    CmapCatalogComboBox,
    QColormapItemDelegate,
    QColormapLineEdit,
    _cmap_combo,
    draw_colormap,
)
from superqt.utils import qimage_to_array


def test_draw_cmap(qtbot):
    # draw into a QWidget
    wdg = QWidget()
    qtbot.addWidget(wdg)
    draw_colormap(wdg, "viridis")
    # draw into any QPaintDevice
    draw_colormap(QPixmap(), "viridis")
    # pass a painter an explicit colormap and a rect
    draw_colormap(QPainter(), Colormap(("red", "yellow", "blue")), QRect())
    # test with a border
    draw_colormap(wdg, "viridis", border_color="red", border_width=2)

    with pytest.raises(TypeError, match="Expected a QPainter or QPaintDevice instance"):
        draw_colormap(QRect(), "viridis")  # type: ignore

    with pytest.raises(TypeError, match="Expected a Colormap instance or something"):
        draw_colormap(QPainter(), "not a recognized string or cmap", QRect())


def test_cmap_draw_result():
    """Test that the image drawn actually looks correct."""
    # draw into any QPaintDevice
    w = 100
    h = 20
    pix = QPixmap(w, h)
    cmap = Colormap("viridis")
    draw_colormap(pix, cmap)

    ary1 = cmap(np.tile(np.linspace(0, 1, w), (h, 1)), bytes=True)
    ary2 = qimage_to_array(pix.toImage())

    # there are some subtle differences between how qimage draws and how
    # cmap draws, so we can't assert that the arrays are exactly equal.
    # they are visually indistinguishable, and numbers are close within 4 (/255) values
    # and linux, for some reason, is a bit more different``
    atol = 8 if platform.system() == "Linux" else 4
    np.testing.assert_allclose(ary1, ary2, atol=atol)

    cmap2 = Colormap(("#230777",), name="MyMap")
    draw_colormap(pix, cmap2)  # include transparency


def test_catalog_combo(qtbot):
    wdg = CmapCatalogComboBox()
    qtbot.addWidget(wdg)
    wdg.show()

    wdg.setCurrentText("viridis")
    assert wdg.currentColormap() == Colormap("viridis")


@pytest.mark.parametrize("filterable", [False, True])
def test_cmap_combo(qtbot, filterable):
    wdg = QColormapComboBox(allow_user_colormaps=True, filterable=filterable)
    qtbot.addWidget(wdg)
    wdg.show()
    assert wdg.userAdditionsAllowed()

    with qtbot.waitSignal(wdg.currentColormapChanged):
        wdg.addColormaps([Colormap("viridis"), "magma", ("red", "blue", "green")])
    assert wdg.currentColormap().name.split(":")[-1] == "viridis"

    with pytest.raises(ValueError, match="Invalid colormap"):
        wdg.addColormap("not a recognized string or cmap")

    assert wdg.currentColormap().name.split(":")[-1] == "viridis"
    assert wdg.currentIndex() == 0
    assert wdg.count() == 4  # includes "Add Colormap..."
    wdg.setCurrentColormap("magma")
    assert wdg.count() == 4  # make sure we didn't duplicate
    assert wdg.currentIndex() == 1

    # click the Add Colormap... item
    # NOTE: We wrap __init__ instead of patching exec directly because
    # PySide6 6.10 crashes when MetaObjectBuilder inspects mocked methods
    # during signal connection (parsePythonType segfault)
    _original_init = _cmap_combo._CmapNameDialog.__init__

    def _init_with_mock_exec(self, *args, **kwargs):
        _original_init(self, *args, **kwargs)
        self.exec = lambda: True

    with qtbot.waitSignal(wdg.currentColormapChanged):
        with patch.object(
            _cmap_combo._CmapNameDialog, "__init__", _init_with_mock_exec
        ):
            wdg._on_activated(wdg.count() - 1)

    assert wdg.count() == 5
    # this could potentially fail in the future if cmap catalog changes
    # but mocking the return value of the dialog is also annoying
    assert wdg.itemColormap(3).name.split(":")[-1] == "accent"

    # click the Add Colormap... item, but cancel the dialog
    def _init_with_mock_exec_false(self, *args, **kwargs):
        _original_init(self, *args, **kwargs)
        self.exec = lambda: False

    with patch.object(
        _cmap_combo._CmapNameDialog, "__init__", _init_with_mock_exec_false
    ):
        wdg._on_activated(wdg.count() - 1)


def test_cmap_combo_colormaps_from_colors(qtbot):
    """Colormaps made from colors (all named "custom colormap") can all be added."""
    combo = QColormapComboBox()
    qtbot.addWidget(combo)
    combo.addColormap(("red", "blue"))
    combo.addColormap(("red", "green"))
    combo.addColormap(("red", "blue"))  # (a duplicate)
    assert combo.count() == 2
    combo.setCurrentColormap(("red", "green"))
    assert combo.currentIndex() == 1


def test_cmap_combo_set_item_delegate(qtbot):
    """The delegate is also used for the completions shown while typing."""
    combo = QColormapComboBox()
    qtbot.addWidget(combo)
    delegate = QColormapItemDelegate(fractional_colormap_width=0.33)
    combo.setItemDelegate(delegate)
    assert combo.view().itemDelegate() is delegate
    assert combo.completer().popup().itemDelegate() is delegate


def test_cmap_item_delegate(qtbot):
    wdg = CmapCatalogComboBox()
    qtbot.addWidget(wdg)
    view = wdg.view()
    delegate = view.itemDelegate()
    assert isinstance(delegate, QColormapItemDelegate)

    # smoke tests:
    painter = QPainter()
    option = QStyleOptionViewItem()
    index = wdg.model().index(0, 0)
    delegate._colormap_fraction = 1
    delegate.paint(painter, option, index)
    delegate._colormap_fraction = 0.33
    delegate.paint(painter, option, index)

    assert delegate.sizeHint(option, index) == delegate._item_size


class _OpaqueStyle(QProxyStyle):
    """Paints line edits' background opaque, whatever the palette (as Qlementine)."""

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_PanelLineEdit:
            painter.fillRect(option.rect, QColor("white"))
        else:
            super().drawPrimitive(element, option, painter, widget)


@pytest.mark.parametrize("opaque", [False, True])
def test_full_width_colormap_and_name(qtbot, opaque):
    combo = QColormapComboBox()
    qtbot.addWidget(combo)
    if opaque:
        combo._style = _OpaqueStyle()  # (kept alive with the combo)
        for widget in (combo, combo.lineEdit()):  # (children don't inherit it)
            widget.setStyle(combo._style)
    combo.addColormap("viridis")
    line_edit = combo.lineEdit()
    line_edit.setFractionalColormapWidth(1)
    image = combo.grab().toImage()
    line_edit.setEchoMode(QLineEdit.EchoMode.NoEcho)  # (hides the name)
    no_name = combo.grab().toImage()
    assert no_name != image  # the name is drawn...
    assert _ends_differ(no_name, line_edit.geometry())  # ... on the colormap


def test_full_width_colormap_while_typing(qtbot):
    line_edit = QColormapLineEdit(fractional_colormap_width=1)
    qtbot.addWidget(line_edit)
    with qtbot.waitActive(line_edit):
        line_edit.show()
        line_edit.activateWindow()
    line_edit.setFocus()
    line_edit.setText("magm")
    qtbot.keyClicks(line_edit, "a")
    # while typing: the line edit as usual (with its cursor), with no colormap
    assert not _ends_differ(line_edit.grab().toImage(), line_edit.rect())
    qtbot.keyClick(line_edit, Qt.Key.Key_Return)
    assert _ends_differ(line_edit.grab().toImage(), line_edit.rect())


def _ends_differ(image: QImage, rect: QRect) -> bool:
    """Whether the ends of `rect` differ in `image` (as on a colormap)."""
    dpr = image.devicePixelRatio()
    y = int(rect.center().y() * dpr)
    left, right = (int(x * dpr) for x in (rect.left() + 4, rect.right() - 4))
    return image.pixel(left, y) != image.pixel(right, y)


def test_cmap_line_edit(qtbot, qapp):
    wdg = QColormapLineEdit()
    qtbot.addWidget(wdg)
    wdg.show()

    wdg.setColormap("viridis")
    assert wdg.colormap() == Colormap("viridis")
    wdg.setText("magma")  # also works if the name is recognized
    assert wdg.colormap() == Colormap("magma")
    qapp.processEvents()
    qtbot.wait(10)  # force the paintEvent

    wdg.setFractionalColormapWidth(1)
    assert wdg.fractionalColormapWidth() == 1
    wdg.update()
    qapp.processEvents()
    qtbot.wait(10)  # force the paintEvent

    wdg.setText("not-a-cmap")
    assert wdg.colormap() is None
    # or

    wdg.setFractionalColormapWidth(0.3)
    wdg.setColormap(None)
    assert wdg.colormap() is None
    qapp.processEvents()
    qtbot.wait(10)  # force the paintEvent
