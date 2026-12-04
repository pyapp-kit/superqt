from __future__ import annotations

from typing import TYPE_CHECKING, Any

from qtpy.QtCore import QRect, QRectF, Qt
from qtpy.QtGui import QColor, QIcon, QPainter, QPaintEvent, QTextOption
from qtpy.QtWidgets import (
    QLineEdit,
    QStyle,
    QStyleOptionFrame,
    QWidget,
)

from ._cmap_utils import draw_colormap, pick_font_color, try_cast_colormap

if TYPE_CHECKING:
    from cmap import Colormap

MISSING = QStyle.StandardPixmap.SP_TitleBarContextHelpButton


class QColormapLineEdit(QLineEdit):
    """A QLineEdit that shows a colormap swatch.

    When the current text is a valid colormap name from the `cmap` package, a swatch
    of the colormap will be shown to the left of the text (if `fractionalColormapWidth`
    is less than .75) or behind the text (for when the colormap fills the full width).

    If the current text is not a valid colormap name, a swatch of the fallback colormap
    will be shown instead (by default, a gray colormap) if `fractionalColormapWidth` is
    less than .75.

    Parameters
    ----------
    parent : QWidget, optional
        The parent widget.
    fractional_colormap_width : float, optional
        The fraction of the widget width to use for the colormap swatch. If the
        colormap is full width (greater than 0.75), the swatch will be drawn behind
        the text. Otherwise, the swatch will be drawn to the left of the text.
        Default is 0.33.
    fallback_cmap : Colormap | str | None, optional
        The colormap to use when the current text is not a recognized colormap.
        by default "gray".
    missing_icon : QIcon | QStyle.StandardPixmap, optional
        The icon to show when the current text is not a recognized colormap and
        `fractionalColormapWidth` is less than .75. Default is a question mark.
    checkerboard_size : int, optional
        Size (in pixels) of the checkerboard pattern to draw behind colormaps with
        transparency, by default 4. If 0, no checkerboard is drawn.
    allow_invalid : bool, optional
        If True, the user can enter any text, even if it does not represent a valid
        colormap (and `fallback_cmap` will be shown if it's invalid). If False, the text
        will be validated when editing is finished or focus is lost, and if the text is
        not a valid colormap, it will be reverted to the first available valid option
        from the completer, or, if that's not available, the last valid colormap.
        Default is True.  This is only settable at initialization.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        fractional_colormap_width: float = 0.35,
        fallback_cmap: Colormap | str | None = "gray",
        missing_icon: QIcon | QStyle.StandardPixmap = MISSING,
        checkerboard_size: int = 4,
        allow_invalid: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setFractionalColormapWidth(fractional_colormap_width)
        self.setMissingColormap(fallback_cmap)
        self._checkerboard_size = checkerboard_size

        if isinstance(missing_icon, QStyle.StandardPixmap):
            self._missing_icon: QIcon = self.style().standardIcon(missing_icon)
        elif isinstance(missing_icon, QIcon):
            self._missing_icon = missing_icon
        else:  # pragma: no cover
            raise TypeError("missing_icon must be a QIcon or QStyle.StandardPixmap")

        self._cmap: Colormap | None = None  # current colormap
        self.textChanged.connect(self.setColormap)
        self.editingFinished.connect(self._on_editing_finished)

        self._lastValidColormap: Colormap | None = None
        if not allow_invalid:
            self.editingFinished.connect(self._validate)

    def _validate(self) -> None:
        """Called when editing is finished or focus is lost.

        If the current text does not represent a valid colormap, revert to the first
        available valid option from the completer, or, if that's not available, revert
        to the last valid colormap.
        """
        if self._cmap is None:
            candidate = self._fist_completer_option()
            if candidate is not None:
                self.setColormap(candidate)
                self.setText(candidate.name.rsplit(":", 1)[-1])
            elif self._lastValidColormap is not None:
                self.setColormap(self._lastValidColormap)
                self.setText(self._lastValidColormap.name.rsplit(":", 1)[-1])
            # Optionally, if neither is available, you might decide to clear the text.
        else:
            # Update the last valid value.
            self._lastValidColormap = self._cmap

    def _fist_completer_option(self) -> Colormap | None:
        """Return the first valid Colormap from the completer's current filtered list.

        or None if no valid option is available.
        """
        if (
            (completer := self.completer()) is None
            or (model := completer.model()) is None
            or model.rowCount() == 0
        ):
            return None

        first_item = model.index(0, 0).data(Qt.ItemDataRole.DisplayRole)
        return try_cast_colormap(first_item)

    def setFractionalColormapWidth(self, fraction: float) -> None:
        self._colormap_fraction: float = float(fraction)
        align = Qt.AlignmentFlag.AlignVCenter
        if self._cmap_is_full_width():
            align |= Qt.AlignmentFlag.AlignCenter
        else:
            align |= Qt.AlignmentFlag.AlignLeft
        self.setAlignment(align)

    def fractionalColormapWidth(self) -> float:
        return self._colormap_fraction

    def setMissingColormap(self, cmap: Colormap | str | None) -> None:
        self._missing_cmap: Colormap | None = try_cast_colormap(cmap)

    def colormap(self) -> Colormap | None:
        return self._cmap

    def setColormap(self, cmap: Colormap | str | None) -> None:
        self._cmap = try_cast_colormap(cmap)
        self.update()

    def _on_editing_finished(self) -> None:
        self.setModified(False)  # (see `_is_typing`)
        self.update()

    def _is_typing(self) -> bool:
        """Whether the user is typing (and the line edit shows the text as usual)."""
        return self.hasFocus() and self.isModified()

    def _cmap_is_full_width(self):
        return self._colormap_fraction >= 0.75

    def _content_rect(self) -> QRect:
        """Return the style-aware content rect for this line edit."""
        opt = QStyleOptionFrame()
        self.initStyleOption(opt)
        return self.style().subElementRect(
            QStyle.SubElement.SE_LineEditContents, opt, self
        )

    def _cmap_rect(self) -> QRect:
        cr = self._content_rect()
        # Apply the horizontal content inset as vertical padding too,
        # so the swatch sits inside the style's painted background.
        v_pad = cr.x() - self.rect().x()
        return QRect(
            max(cr.x(), 2),
            v_pad,
            int(cr.width() * self._colormap_fraction),
            self.rect().height() - 2 * v_pad,
        )

    def _draw_text(self, color: QColor) -> None:
        margins = self.textMargins()
        rect = self._content_rect().adjusted(
            margins.left(), margins.top(), -margins.right(), -margins.bottom()
        )
        rect = rect.intersected(self._cmap_rect())  # (only on the colormap)
        text = self.fontMetrics().elidedText(
            self.displayText(), Qt.TextElideMode.ElideRight, rect.width()
        )
        painter = QPainter(self)
        painter.setPen(color)
        painter.drawText(QRectF(rect), text, QTextOption(self.alignment()))

    def resizeEvent(self, e: Any) -> None:
        left_margin = 6
        if not self._cmap_is_full_width():
            left_margin = self._cmap_rect().right() + 4 - self.rect().x()
        self.setTextMargins(left_margin, 2, 0, 0)
        super().resizeEvent(e)

    def paintEvent(self, e: QPaintEvent) -> None:
        super().paintEvent(e)  # let the style paint background + text first

        cmap_rect = self._cmap_rect()
        if self._cmap:
            if self._cmap_is_full_width() and self._is_typing():
                return  # (with the cursor, and the selection)
            draw_colormap(
                self, self._cmap, cmap_rect, checkerboard_size=self._checkerboard_size
            )
            if self._cmap_is_full_width():  # (it covers the text: draw it again)
                self._draw_text(pick_font_color(self._cmap))
        elif not self._cmap_is_full_width():
            if self._missing_cmap:
                draw_colormap(self, self._missing_cmap, cmap_rect)
            self._missing_icon.paint(QPainter(self), cmap_rect.adjusted(4, 4, 0, -4))
