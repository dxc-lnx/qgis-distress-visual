from qgis.core import (QgsVectorLayer, QgsField, QgsFeature,
                       QgsGeometry, QgsPointXY, QgsVectorFileWriter)
from qgis.PyQt.QtCore import QVariant


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_combined_points_layer(records, season):
    """One in-memory EPSG:4326 point layer for ALL videos in this season,
    with a 'video' attribute so you can tell them apart / filter them."""
    all_score_names = set()
    for record in records:
        for f in record["frames"]:
            all_score_names.update(f["scores"].keys())
    score_names = sorted(all_score_names)

    layer = QgsVectorLayer("Point?crs=EPSG:4326", f"{season}_points", "memory")
    pr = layer.dataProvider()

    fields = [
        QgsField("season", QVariant.String),
        QgsField("grp", QVariant.String),
        QgsField("video", QVariant.String),
        QgsField("PCI", QVariant.Int),
        QgsField("frame_index", QVariant.Int),
        QgsField("image_path", QVariant.String),
        QgsField("image_missing", QVariant.Bool),
    ] + [QgsField(n, QVariant.Double) for n in score_names]
    pr.addAttributes(fields)
    layer.updateFields()

    features = []
    for record in records:
        for f in record["frames"]:
            feat = QgsFeature(layer.fields())
            feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(f["lon"], f["lat"])))
            feat.setAttributes(
                [record["season"], record["group"], record["video"],
                 f["pci"], f["frame_index"], f["image_path"], f["image_missing"]]
                + [_to_float(f["scores"].get(n)) for n in score_names]
            )
            features.append(feat)

    pr.addFeatures(features)
    layer.updateExtents()
    return layer


def save_layer_to_gpkg(layer, gpkg_path, layer_name):
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = layer_name
    options.createSpatialIndex = False
    import os
    if os.path.exists(gpkg_path):
        options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer

    error = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, gpkg_path, layer.transformContext(), options
    )
    if error[0] != QgsVectorFileWriter.NoError:
        print(f"ERROR writing {layer_name}: {error}")
        return None

    uri = f"{gpkg_path}|layername={layer_name}"
    return QgsVectorLayer(uri, layer_name, "ogr")
