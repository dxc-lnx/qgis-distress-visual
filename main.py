import os
import sys
from datetime import datetime
from qgis.PyQt.QtWidgets import QApplication
from viz_config import INPUTS_FOLDER, OUTPUT_FOLDER, TEMPLATE_FILE

app = QApplication.instance() or QApplication(sys.argv)

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUTS_ROOT = os.path.join(PROJECT_DIR, INPUTS_FOLDER)
DEFAULT_OUTPUT_DIR = os.path.join(PROJECT_DIR, OUTPUT_FOLDER)
TEMPLATE_PATH = os.path.join(PROJECT_DIR, TEMPLATE_FILE)



def default_season_folders():
    folders = []
    if os.path.isdir(INPUTS_ROOT):
        for name in sorted(os.listdir(INPUTS_ROOT)):
            full = os.path.join(INPUTS_ROOT, name)
            if os.path.isdir(full):
                folders.append(full)
    return folders


def get_choices():
    # Season given on the command line: no window
    if len(sys.argv) >= 2:
        folders = []
        for season in sys.argv[1:]:
            folders.append(os.path.join(INPUTS_ROOT, season))
        return folders, DEFAULT_OUTPUT_DIR

    # Otherwise ask with the window (before QGIS is loaded)
    from gui import ask_paths
    choice = ask_paths(default_season_folders(), DEFAULT_OUTPUT_DIR)
    if choice is None:
        raise SystemExit("Cancelled.")
    return choice


season_folders, output_dir = get_choices()

# Everything from QGIS is imported only after the window is closed
from qgis.core import QgsApplication

qgs = QgsApplication([], False)
qgs.initQgis()

from qgis.core import QgsProject
from qgis.core import (QgsRectangle, QgsReferencedRectangle,
                       QgsCoordinateTransform, QgsCoordinateReferenceSystem)

from step1_find_files import find_video_csvs
from step2_read_csv import read_predict_csv
from step3_clean_rows import clean_frames
from step4_assemble import assemble_video_record
from step5_points_layer import build_combined_points_layer, save_layer_to_gpkg as save_points_gpkg
from step6_route_layer import build_combined_route_layer, save_layer_to_gpkg as save_route_gpkg
from step7_style import style_points, style_route
from step8_viewer_macro import add_viewer_macro
from step9_export_csv import export_pci_csv, write_pci_to_inputs
from step_pci import add_pci
from step_pci import add_pci, average_pci



def process_season(project, season_folder):
    season = os.path.basename(os.path.normpath(season_folder))
    inputs_root = os.path.dirname(os.path.normpath(season_folder))
    season_gpkg = os.path.join(output_dir, "dist-disp-layers_" + season + ".gpkg")

    root = project.layerTreeRoot()
    while True:
        old = root.findGroup(season)
        if not old:
            break
        root.removeChildNode(old)
    season_group = root.insertGroup(0, season)

    data = find_video_csvs(inputs_root, season)

    records = []
    for group, videos in data.items():
        for video, info in videos.items():
            rows = read_predict_csv(info["csv_path"])
            frames = clean_frames(rows, info["csv_path"])
            if not frames:
                continue
            add_pci(frames)
            record = assemble_video_record(info, frames)
            record["avg_pci"] = average_pci(frames)
            records.append(record)

    csv_path = export_pci_csv(records, season, output_dir)
    print("PCI CSV: " + csv_path)

    write_pci_to_inputs(records)
    print("PCI column written to the input csv files")

    points_mem = build_combined_points_layer(records, season)
    routes_mem = build_combined_route_layer(records, season)

    points_file = save_points_gpkg(points_mem, season_gpkg, season + "_points")
    style_points(points_file)
    project.addMapLayer(points_file, False)
    season_group.insertLayer(0, points_file)

    routes_file = save_route_gpkg(routes_mem, season_gpkg, season + "_routes")
    style_route(routes_file)
    project.addMapLayer(routes_file, False)
    season_group.addLayer(routes_file)

    print("Built " + season + ": " + str(len(records)) + " videos")
    return routes_mem.extent()


def main():
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(output_dir, "dist-disp-gis-map-output_" + timestamp + ".qgz")

    project = QgsProject.instance()
    project.read(TEMPLATE_PATH)

    full_extent = None
    for season_folder in season_folders:
        extent = process_season(project, season_folder)
        if extent.isNull() or extent.isEmpty():
            continue
        if full_extent is None:
            full_extent = QgsRectangle(extent)
        else:
            full_extent.combineExtentWith(extent)

    add_viewer_macro(project)

    if full_extent is not None:
        data_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        transform = QgsCoordinateTransform(data_crs, project.crs(), project)
        start_extent = transform.transformBoundingBox(full_extent)
        start_extent.scale(1.1)
        project.viewSettings().setDefaultViewExtent(
            QgsReferencedRectangle(start_extent, project.crs()))
        project.viewSettings().setPresetFullExtent(
            QgsReferencedRectangle(start_extent, project.crs()))

    project.write(output_path)
    print("Saved to " + output_path)
    print("Data stored in " + output_dir)


main()