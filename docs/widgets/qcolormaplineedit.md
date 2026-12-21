# QColormapLineEdit

A [`QLineEdit`](https://doc.qt.io/qt-6/qlineedit.html) that shows the colormap
named by its text, as you type: a swatch next to the name, or, if
`fractional_colormap_width` is 0.75 or more, behind it. When the text isn't the
name of a colormap in the [cmap catalog](https://cmap-docs.readthedocs.io/en/latest/catalog/),
it shows a fallback colormap (gray, by default) with a question mark icon on it
(unless the swatch would be behind the name). It's the
line edit of [`QColormapComboBox`](qcolormap.md) and
[`CmapCatalogComboBox`](colormap_catalog.md).

!!! note "Requires cmap"

    Colormaps come from the [cmap](https://cmap-docs.readthedocs.io/) library,
    which you can install with the `cmap` extra:

    {{ install("cmap") | indent(4) }}

{{ show_widget() }}

```python
--8<--
examples/qcolormaplineedit.py
--8<--
```

{{ show_members('superqt.cmap.QColormapLineEdit') }}
