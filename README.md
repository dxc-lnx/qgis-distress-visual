# qgis-dist-visual

Visualize pavement-distress survey results on a map in QGIS.

## Objective

Field crews drive routes with a GoPro; a distress model turns each video into a
`predict.csv` — one row per extracted frame, with the frame's GPS position, an annotated
image, and a score for each distress type (alligator, block, longitudinal/transverse
cracking, patching, raveling, weathering, pothole).

This project turns those CSVs into map layers in the QGIS project
[`dist-disp-gis-map.qgz`](dist-disp-gis-map.qgz):

- **route lines** — one polyline per video, readable at city/county zoom;
- **frame points** — one point per frame, appearing at street-level zoom, each clickable to
  open its annotated distress image.

It is a **single standalone script**, not a QGIS plugin. The same file runs from the QGIS
Python Console (layers appear live on the open map) or headless from a terminal (layers are
written into the `.qgz` and saved).

## Data layout

Deliverables are organized by **season → group (field day) → video**:

```
inputs/
  2025spring/
    2025-3-11ChicoGroup3/
      GX011344.MP4/
        processed_frames/
          Results_04-17-2026/
            predict.csv               <- one row per frame
            res_st_td_frame_0.jpg     <- annotated frame image
            res_st_td_frame_1.jpg
            ...
  2026spring/
    Group1_2026-04-02/
      ...
```

`predict.csv` columns (they vary between files — read by header name):

| Column | Meaning |
|---|---|
| `Image-Name` | annotated frame path (resolve its basename against the CSV's folder for the real file) |
| `Latitude`, `Longitude` | WGS84 decimal degrees — the point location |
| `Alligator-H/-M/-L`, `Block-*`, `L-T-*`, `Patch-*`, `Ravel-H/-M`, `Weather-*`, `Pothole` | per-frame distress scores |
| `Width`, `Length` | present in some files only |

## Process

1. **Pick a season** — the script processes one season at a time (`2025spring` or
   `2026spring`), set with a single `SEASON` variable (or passed as an argument).
2. **Walk the season** — for each group, for each `*.MP4` video folder, find the newest
   `processed_frames/*/predict*.csv`.
3. **Read frames** — parse each row: reject blank / out-of-area GPS fixes, resolve the
   annotated image path, flag frames whose image is missing.
4. **Build layers per video** —
   - a **points** layer (EPSG:4326) with the distress scores, frame index, and image path
     as attributes; plain marker for now;
   - a **route line** joining the frames in capture order.
5. **File into the layer tree** — nested groups `season / group / video`, points above
   lines. Re-running a season replaces its group; running a second season adds a second
   top-level group.
6. **Scale-based display** — routes show at all zooms; points appear only below ~1:5000.
7. **Click-to-image** (in-QGIS run only) — clicking a frame point opens its annotated
   image in a dockable, pan/zoom viewer, scoped to the seasons currently visible.

## Running

Run `main.py` from a terminal in the project folder, passing the season to process
(`2025spring` or `2026spring`).

The script needs **QGIS's own bundled Python**, which includes PyQGIS. A regular `python`
or a virtualenv fails with `ModuleNotFoundError: No module named 'qgis'`, and pip can't
fix that. You don't need a venv. If the bundled Python does not work on your machine, use
the conda option below.

**Windows (PowerShell)**

```powershell
cd D:\Apps\qgis-dist-visual
& "C:\Program Files\QGIS 3.40.15\bin\python-qgis-ltr.bat" .\main.py 2026spring
```

The `&` at the start is required: without it, PowerShell reads the quoted path as a
string and stops with `Unexpected token '.\main.py'`. In `cmd.exe`, leave the `&` out.
If QGIS is installed somewhere else, change the version number in the path to match.

To skip typing the long path, add an alias. Put the `Set-Alias` line in your profile
(`notepad $PROFILE`) to keep it for every new window:

```powershell
Set-Alias qpy "C:\Program Files\QGIS 3.40.15\bin\python-qgis-ltr.bat"
qpy .\main.py 2026spring
```

**macOS (Terminal)**

Use the Python inside the QGIS app bundle:

```bash
cd ~/path/to/qgis-dist-visual
/Applications/QGIS-LTR.app/Contents/MacOS/bin/python3 main.py 2026spring
```

The app name depends on which installer you used (`QGIS-LTR.app`, `QGIS.app`, or
`QGIS-3.40.app`). To find the right Python, run
`ls /Applications/QGIS*.app/Contents/MacOS/bin/python3*`. If you still get
`No module named 'qgis'`, add QGIS's Python folder to `PYTHONPATH` before running:

```bash
export PYTHONPATH=/Applications/QGIS-LTR.app/Contents/Resources/python
```

On some macOS installs (for example a plain `QGIS.app` download) the bundled Python cannot
start from the terminal and fails with `ModuleNotFoundError: No module named 'encodings'`.
If that happens, use the conda option below.

**conda (macOS, Linux, Windows)**

This installs its own copy of QGIS and PyQGIS, so it does not depend on the QGIS app.

One-time setup:

```bash
conda create -n qgis-env -c conda-forge qgis python=3.12
```

Then, each time you run the script:

```bash
conda activate qgis-env
cd ~/path/to/qgis-dist-visual
python main.py 2026spring
```

If you see `No module named 'qgis'`, your terminal shows `(base)` instead of `(qgis-env)`.
Run `conda activate qgis-env` first. Messages like
`(PDAL Error) Can't load library ... libpdal_plugin_reader_hdf.dylib` are harmless
warnings about optional point-cloud plugins and can be ignored.

Don't have conda? Install Miniconda (for example `brew install miniconda` on macOS), run
`conda init zsh` (or your shell), and open a new terminal.

**Output**

The script reads `dist-disp-gis-map.qgz` as a template and adds the layers. It writes:

- `dist-disp-gis-map-output_<timestamp>.qgz`: the new project. Open it in QGIS to see the
  map.
- `dist-disp-layers.gpkg`: the layer data.

All paths are relative to the folder `main.py` is in, so the project runs from anywhere it
is cloned. Running it from the QGIS Python Console is not supported yet, because the
script starts its own QGIS instance and reads the season from the command line.

To see an annotated image, zoom in until the red points appear, use the Identify tool on
a point, expand **(Actions)**, and choose **View feature form** (image shown inside QGIS)
or **Open image** (opens in your image viewer).

## Requirements

- **QGIS 3.40 LTR** (developed against 3.40.15). No plugins, no `pip` packages — the script
  uses only the Python standard library and PyQGIS.

### Optional: road segmentation

`road_segmentation.py` is a separate workflow that uses OSMnx and GeoPandas. Use QGIS
to create or inspect its polygon boundary and outputs. Install the Python packages into
the active Conda environment:

```bash
conda activate qgis-env
conda install -c conda-forge osmnx geopandas
```

Pass a polygon boundary file instead of a rectangular extent. Supported vector formats
include Shapefile, GeoPackage, and GeoJSON; the layer must have a defined CRS and contain
Polygon or MultiPolygon features. For a GeoPackage with multiple layers, also pass
`--boundary-layer`.

The Chico jurisdiction boundary is saved at
[`inputs/boundaries/chico_city_limits.geojson`](inputs/boundaries/chico_city_limits.geojson).
It is the Chico feature from Butte County/LAFCO's City Limits GIS layer (`LABEL = Chico`),
not the rectangular downtown pilot boundary. Source details are in
[`inputs/boundaries/README.md`](inputs/boundaries/README.md).

```bash
python road_segmentation.py \
  --boundary inputs/boundaries/chico_city_limits.geojson \
  --name chico_city_limits_roads
```
For windows:
```bash
python road_segmentation.py --boundary inputs/boundaries/chico_city_limits.geojson --name chico_city_limits_roads
```
To use a window instead of typing arguments, run the script with no arguments:
```bash
python road_segmentation.py
```
Browse to the boundary `.geojson`, enter the agency name, and click **Run**. Outputs are
named `<agency>_<YYYYMMDD>` (for example `Tehama_County_20261128.shp`). The same naming
is available on the command line with `--agency "Tehama County"` in place of `--name`.

The script buffers the polygon for the OpenStreetMap download, segments the network, then
clips the resulting road sections to the original polygon. It writes both a GeoPackage
and a Shapefile under `outputs/road_segments/`. The Shapefile's `.shp`, `.shx`, `.dbf`,
`.prj`, and `.cpg` files must stay together. Add `--include-service` to include
`highway=service` roads such as some driveways and parking aisles.

To manually divide a road section or remove an unwanted road in QGIS, follow
[`QGIS_EDIT_ROADS_README.md`](QGIS_EDIT_ROADS_README.md). The script's initial sections
are created at mapped junctions and dead ends; use QGIS editing when you need a different
split or need to remove a feature from the saved output.

## Status

Planning stage. The full design — data quirks, layer construction, the click-to-image map
tool, testing — is in [`qgis_distress_workplan.md`](qgis_distress_workplan.md).


## Next Steps

https://excalidraw.com/#room=b93006a39e24979ff5fd,quWi5BMIQ5B-0-yd4Dee1Q

<img width="1030" height="534" alt="Screenshot 2026-09-29 at 11 51 48" src="https://github.com/user-attachments/assets/296bd9a3-db48-485e-8c0f-858f82722490" />
