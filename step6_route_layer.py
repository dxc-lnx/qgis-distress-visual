from qgis.core import (QgsVectorLayer, QgsField, QgsFeature,
                       QgsGeometry, QgsPointXY, QgsVectorFileWriter)
from qgis.PyQt.QtCore import QVariant


def build_combined_route_layer(records, season):
    """One line layer for all videos in this season: one line per video."""
    layer = QgsVectorLayer("LineString?crs=EPSG:4326", season + "_routes", "memory")
    pr = layer.dataProvider()
    pr.addAttributes([
        QgsField("season", QVariant.String),
        QgsField("grp", QVariant.String),
        QgsField("video", QVariant.String),
        QgsField("avg_pci", QVariant.Int),
        QgsField("n_frames", QVariant.Int),
    ])
    layer.updateFields()

    features = []
    for record in records:
        frames = sorted(record["frames"], key=lambda f: f["frame_index"])
        if len(frames) < 2:
            continue
        points = []
        for f in frames:
            points.append(QgsPointXY(f["lon"], f["lat"]))
        feat = QgsFeature(layer.fields())
        feat.setGeometry(QgsGeometry.fromPolylineXY(points))
        feat.setAttributes([record["season"], record["group"], record["video"],
                            record["avg_pci"], len(frames)])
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
        print("ERROR writing " + layer_name + ": " + str(error))
        return None

    uri = gpkg_path + "|layername=" + layer_name
    return QgsVectorLayer(uri, layer_name, "ogr")