from qgis.core import (QgsMarkerSymbol, QgsLineSymbol, QgsAction,
                       QgsEditorWidgetSetup,
                       QgsGraduatedSymbolRenderer, QgsRendererRange)

import viz_config as cfg


def make_pci_renderer():
    ranges = []
    for lower, upper, color, label in cfg.PCI_CLASSES:
        symbol = QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": color,
            "size": str(cfg.POINT_RADIUS_MM * 2),
            "outline_color": cfg.POINT_OUTLINE_COLOR,
            "outline_width": str(cfg.POINT_OUTLINE_WIDTH_MM),
        })
        ranges.append(QgsRendererRange(lower, upper, symbol, label))
    return QgsGraduatedSymbolRenderer("PCI", ranges)


def make_route_renderer():
    ranges = []
    for lower, upper, color, label in cfg.PCI_CLASSES:
        symbol = QgsLineSymbol.createSimple({
            "color": color,
            "width": str(cfg.ROAD_LINE_WIDTH_MM),
        })
        ranges.append(QgsRendererRange(lower, upper, symbol, label))
    return QgsGraduatedSymbolRenderer("avg_pci", ranges)


def use_text_box(layer, field_name):
    index = layer.fields().indexOf(field_name)
    setup = QgsEditorWidgetSetup("TextEdit", {"IsMultiline": False})
    layer.setEditorWidgetSetup(index, setup)


def style_points(layer):
    layer.setRenderer(make_pci_renderer())
    layer.setMinimumScale(cfg.POINT_MAX_SCALE_DENOMINATOR)
    layer.setMaximumScale(0)
    layer.setScaleBasedVisibility(True)

    mac_action = QgsAction(
        QgsAction.Mac,
        "Open image",
        'open "[% "image_path" %]"',
        False
    )
    windows_action = QgsAction(
        QgsAction.Windows,
        "Open image",
        'cmd /c start "" "[% "image_path" %]"',
        False
    )
    linux_action = QgsAction(
        QgsAction.Unix,
        "Open image",
        'xdg-open "[% "image_path" %]"',
        False
    )
    layer.actions().addAction(mac_action)
    layer.actions().addAction(windows_action)
    layer.actions().addAction(linux_action)

    layer.setMapTipTemplate('<img src="file://[% "image_path" %]" width="400">')

    index = layer.fields().indexOf("image_path")
    setup = QgsEditorWidgetSetup("ExternalResource", {
        "DocumentViewer": 1,
        "DocumentViewerHeight": 300,
        "DocumentViewerWidth": 400,
        "FileWidget": False,
        "RelativeStorage": 0
    })
    layer.setEditorWidgetSetup(index, setup)

    use_text_box(layer, "PCI")
    use_text_box(layer, "frame_index")


def style_route(layer):
    layer.setRenderer(make_route_renderer())
    layer.setScaleBasedVisibility(False)

    use_text_box(layer, "avg_pci")
    use_text_box(layer, "n_frames")