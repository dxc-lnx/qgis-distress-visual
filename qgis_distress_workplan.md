# Work Plan — Pavement Distress Visualization for QGIS (Standalone Script Route)

**Project:** road inspection — distress visualization in QGIS
**Architecture:** a single standalone PyQGIS script (no plugin, no `metadata.txt`, no
Plugin Manager). The same `.py` file runs two ways:

- **In-QGIS** — open `dist-disp-gis-map.qgz`, then *Plugins → Python Console → Run Script*.
  Layers are added to the already-open project and appear live on the map canvas.
- **Headless** — run with QGIS's bundled Python from a terminal. The script opens the
  `.qgz`, adds the same layers, and saves the project. Reopen the project to see them.

**Platforms:** Windows primary (dev machine has QGIS 3.40.15 LTR). macOS works unchanged —
it is one Python file with no build step and no OS-specific code.

---

## Overview

Deliverables are organized **by season** (`2025spring`, `2026spring`). A season holds
several **group** folders (one field day per group, e.g. `2025-3-11ChicoGroup3`), and each
group holds one folder per **video** (`GX011344.MP4/`). Inside every video folder a distress
model has already written a **`predict.csv`** — one row per extracted frame, with the
frame's GPS position and per-distress-type scores. The annotated frame image sits next to
the CSV.

The script points at **one season at a time**. It walks that season, reads every video's
`predict.csv`, and builds, per video:

- a **points layer** — one point per frame, carrying the distress scores, the frame's
  timestamp/index, and the absolute path to its annotated image;
- a **route line** — the video's frames joined in capture order into a single polyline,
  readable at city/county zoom.

Layers are filed into nested layer-tree groups: **season → group → video**, so any level
can be toggled at once. Loading a second season adds a second top-level group beside the
first; re-running a season replaces its group rather than duplicating it.

The source coordinates are WGS84 lon/lat, so point layers are built in **EPSG:4326** and
QGIS reprojects on the fly to the project CRS (**EPSG:3857**, the CRS already set in
`dist-disp-gis-map.qgz`).

Because this is a plain script rather than a plugin, there is no packaging, no reload
cycle, and no `qgisMinimumVersion` to maintain — effort lands entirely on the
CSV-to-layers logic and (in-QGIS only) the click-to-image interaction.

---

## Data Organization

```
inputs/
  2025spring/                              <- a SEASON (the unit the script opens)
    2025-3-11ChicoGroup3/                  <- a GROUP (one field day)
      GX011344.MP4/                        <- a VIDEO
        processed_frames/
          Results_04-17-2026/
            predict.csv                    <- one row per frame
            res_st_td_frame_0.jpg          <- annotated frame image
            res_st_td_frame_1.jpg
            ...
      GX011345.MP4/
        ...
  2026spring/
    Group1_2026-04-02/
      GX010241.MP4/
        processed_frames/
          Results_04-07-2026/
            predict.csv
            ...
```

**Conventions the script relies on:**

- The **season folder** is what the user passes in (`2025spring`). Its name is the
  top-level group label; do not parse a year out of it.
- Each immediate subfolder of a season is a **group**; each immediate subfolder of a group
  (a `*.MP4/` directory) is a **video**. The `.MP4` folder name is the video ID.
- Inside a video, the predictions are at
  `processed_frames/Results*/predict*.csv`. The `Results*` folder name and the CSV name
  both vary in the real data — seen so far: `Results/`, `Results_04-17-2026/`,
  `Results7-5-2025/`, and CSV names `predict.csv` and `predict_DC1.csv`. **Glob for
  `processed_frames/*/predict*.csv` rather than hard-coding either name.** If a video has
  more than one match, take the newest by folder mtime and log which one was used.

**`predict.csv` schema (varies between files — read by header name, never by column index):**

| Column | Notes |
|---|---|
| `Image-Name` | A path string like `outputimages/2025spring/.../res_st_td_frame_0.jpg`. **Not a usable path on disk.** Take its basename (`res_st_td_frame_0.jpg`) and resolve it against the folder the CSV is in — that is the real annotated image. |
| `Latitude`, `Longitude` | WGS84 decimal degrees. The point geometry. |
| distress score columns | `Alligator-H/-M/-L`, `Block-H/-M/-L`, `L-T-H/-M/-L`, `Patch-H/-M/-L`, `Ravel-H/-M`, `Weather-H/-M/-L`, `Pothole`. **Not all files have all of these** — `Pothole`, `Weather-L`, and others are missing from some CSVs. Build the field list from the union of headers seen, and write `NULL` (not `0`) where a file lacks a column. |
| `Width`, `Length` | Present in some files only. Pass through if present. |

- **Frame order** for the route line: the frame index parsed from the image basename
  (`res_st_td_frame_<N>.jpg` → `N`). Rows in the CSV are already in this order in the
  samples, but sort explicitly on `N` so a shuffled file still draws a sane line. No
  timestamp column exists.
- The distress columns are model scores, kept as attributes only. **Styling by score is
  out of scope for now** (see Phase 3) — points get a plain uniform marker until the
  scoring convention is confirmed.

**Open questions to resolve by inspecting one season before Phase 1 is finalized:**

- Are `Latitude`/`Longitude` ever blank, `0,0`, or wildly out of the Chico area? Decide the
  reject rule for a bad fix so one outlier row does not stretch a route line across the state.
- Do any videos have a `processed_frames/` with no `Results*/predict*.csv` at all? Those
  are skipped and reported, not fatal.
- Confirm the annotated `res_st_td_frame_<N>.jpg` files are actually present next to every
  CSV (one sample folder had 79 images for 79 data rows). Count mismatches per video.

---

## Target Version Note

- Dev machine has many QGIS installs; the newest LTR is **QGIS 3.40.15** (`C:\Program
  Files\QGIS 3.40.15`), and the project was last saved with 3.40.15. **Target QGIS 3.40
  LTR.**
- 3.40 is **PyQt5**; a future QGIS 4 is PyQt6. Import Qt through QGIS's shim
  (`from qgis.PyQt.QtWidgets import ...`) so the same file survives that move.
- For the **headless** run, bootstrap against the same install:
  `C:\Program Files\QGIS 3.40.15\bin\python-qgis-ltr.bat` (sets `PYTHONPATH`,
  `QGIS_PREFIX_PATH`, GDAL/PROJ env for you), or a manual
  `QgsApplication.setPrefixPath(r"C:\Program Files\QGIS 3.40.15\apps\qgis-ltr")` +
  `QgsApplication([], False)` + `qgis.analysis`/`processing` init if the batch file is not
  used.
- No ABI lock, no min-version metadata — version management ends here.

---

## Script Shape (one file, two entry paths)

```
distress_layers.py

  detect run context
    - if `qgis.utils.iface` exists  -> IN-QGIS mode, use the open QgsProject.instance()
    - else                          -> HEADLESS mode, QgsApplication bootstrap +
                                       QgsProject.instance().read(QGZ_PATH)

  SEASON      = "2025spring"          # the one knob; edit here or pass as argv[1]
  QGZ_PATH    = r"D:\Apps\qgis-dist-visual\dist-disp-gis-map.qgz"
  INPUTS_ROOT = r"D:\Apps\qgis-dist-visual\inputs"

  build_season(SEASON):
      for group in season subfolders:
          for video in group subfolders (*.MP4):
              csv = find_predict_csv(video)          # glob, newest wins, skip+log if none
              rows = read_rows(csv)                  # header-name access, skip bad coords
              pts  = make_point_layer(rows)          # EPSG:4326, plain marker
              line = make_route_layer(rows)          # ordered by frame index
              file into tree group  season / group / video
      report totals: videos loaded, frames placed, frames dropped, images missing

  if HEADLESS: QgsProject.instance().write()         # save back into the .qgz
```

- **Pure helpers stay QGIS-free** so they can be unit-tested without launching QGIS:
  `find_predict_csv(dir)`, `parse_row(dict)`, `frame_index(image_name)`,
  `ordered_coords(rows)`.
- **Dependency discipline:** standard library (`csv`, `os`, `glob`, `pathlib`) + PyQGIS
  only. No `pandas`, `pillow`, `exifread`. Nothing to install into QGIS's Python on either
  OS.

---

## Phase 1 — Season → Layers

**Goal:** running the script on `2025spring` builds that season's full layer tree.

- Resolve the season folder under `INPUTS_ROOT`. Its name is the top-level group.
- Walk groups, then videos. For each video, glob `processed_frames/*/predict*.csv`, pick
  the newest, and read it with `csv.DictReader` (access columns by header name).
- Per row: parse `Latitude`/`Longitude`; reject blank / non-numeric / out-of-area fixes and
  count them. Resolve the annotated image path from the `Image-Name` basename against the
  CSV's folder; if the file is absent, keep the row but flag `image_missing = True`.
- Build the field schema from the **union** of distress columns across all CSVs in the
  season so every points layer has the same attributes; missing columns are `NULL`.
- **Points layer** per video: memory layer, `Point?crs=EPSG:4326`, fields = distress
  columns + `frame_index` + `image_path` + `image_missing` + `video_id` + `group` +
  `season`. Plain uniform marker.
- **Route layer** per video: memory layer, `LineString?crs=EPSG:4326`, one feature from the
  frame coordinates ordered by `frame_index`, attributed with `video_id`, `group`,
  `season`, and the frame count. Skip the line if fewer than 2 valid points.
- File both into `QgsLayerTreeGroup`s: `season / group / video`, points above line.
  Re-running a season removes and rebuilds its top-level group; a second season adds a
  second top-level group.
- **Skip and report, never abort.** A missing CSV, a video with zero valid rows, an
  unreadable file — log a warning and keep the rest of the season loadable. End with a
  summary: videos loaded / skipped, frames placed / dropped, images missing.

**Deliverable:** one run on `2025spring` produces `2025spring` in the layer panel, holding a
points layer and a route line for every video, grouped by field day.

---

## Phase 2 — Scale-Dependent Display

**Goal:** county/city zoom shows the routes; street zoom reveals the frame points.

- **Route layers:** visible at all working scales — no lower zoom cutoff. This is the
  season overview seen at county extent.
- **Points layers:** `setScaleBasedVisibility(True)`, hidden when zoomed out past a
  street-level denominator — start near **1:5000** and tune against the real frame spacing.
  Note the QGIS naming trap: `setMinimumScale` takes the *larger* (zoomed-out) denominator,
  `setMaximumScale` the *smaller* one. Points want a minimum-scale limit and no maximum.
- Keep the threshold a single named constant at the top of the script — it is the first
  number anyone will want to change.
- Above the threshold the points are **unrendered**, not just hidden, which is what keeps a
  season of frames off a county-wide view.

**Deliverable:** the season's routes draw at county extent; zooming to a street brings that
street's frame points in with no manual toggling.

---

## Phase 3 — Styling (deferred)

Points get a **plain uniform marker** for now — deliberately. Score-based symbology waits
on confirming what the distress columns mean (raw pixel counts? percentages? per-frame or
per-segment?). Once that is settled, the likely options are:

- **graduated** on a summed distress score (green → yellow → red), or
- **categorized** by the highest-scoring distress type per frame.

Both are a renderer swap on the already-built points layers — no change to Phases 1–2.
Route lines can later be categorized by `video_id` so adjacent runs are distinguishable.

---

## Phase 4 — Click-to-Image (in-QGIS run only)

**Goal:** click a frame point on the canvas → its annotated distress image opens in a dock.

This phase only exists when the script is run **inside QGIS** (Python Console → Run Script).
The headless run has no `QgsMapCanvas`, no `iface`, and no event loop to service clicks, so
everything below is skipped there.

### 4.1 The run-context guard

- At the top of the script, resolve the context once:

  ```python
  try:
      from qgis.utils import iface        # only importable inside the QGIS app
  except ImportError:
      iface = None
  IN_QGIS = iface is not None and iface.mapCanvas() is not None
  ```

- Phases 1–3 use `IN_QGIS` only to choose `QgsProject.instance()` (open project) vs.
  `QgsProject.instance().read(QGZ_PATH)` (headless). **Phase 4 is wrapped entirely in
  `if IN_QGIS:`** — the `QgsMapTool` subclass, the dock class, and the activation call are
  all inside that branch or in a module the branch imports. Nothing in Phases 1–3 imports
  from the Phase 4 code, so a headless run never touches `QgsMapTool`, `QDockWidget`, or any
  GUI symbol.
- All Qt imports go through the shim — `from qgis.PyQt.QtWidgets import QDockWidget`,
  `from qgis.PyQt.QtGui import QImageReader`, `from qgis.PyQt.QtCore import Qt` — so the file
  still parses and Phases 1–3 still run under a future PyQt6 QGIS even if Phase 4 needs a
  tweak.

### 4.2 The map tool

- Subclass `QgsMapTool` (bound to `iface.mapCanvas()`). Implement `canvasReleaseEvent` —
  release, not press, so a drag-pan is not misread as a click.
- On release:
  1. Take the event point in map coordinates:
     `pt = self.toMapCoordinates(event.pos())`.
  2. Build a search rectangle from a **pixel tolerance** (start at 6 px) converted to map
     units via `canvas.mapUnitsPerPixel()`, centred on `pt`.
  3. For each **candidate points layer** (see 4.3), run
     `layer.getFeatures(QgsFeatureRequest().setFilterRect(rect_in_layer_crs))`. The rect
     must be transformed into each layer's CRS (`QgsCoordinateTransform`, project layers are
     EPSG:4326, canvas is EPSG:3857) — do not assume they match.
  4. Among all hits, keep the one whose geometry is nearest to `pt` (compare
     `geom.distance(QgsGeometry.fromPointXY(pt))` after transforming the click into the
     layer CRS, or compare in a common CRS). Ties → first found.
  5. No hit within tolerance → do nothing (no dock, no beep).
- **Keep the tool alive.** A `QgsMapTool` created in a script is garbage-collected the
  moment the script's frame exits, and the canvas silently drops back to pan. Stash it:
  `iface.mainWindow()._distress_tool = tool` (or a module global that the Console keeps in
  its namespace). Same for the dock.
- **Activate it** at the end of the script: `canvas.setMapTool(tool)`. Also add a small
  toolbar toggle (`QAction` on `iface.addToolBarIcon` / a dedicated `QToolBar`) so the user
  can switch between "inspect frame" and normal pan/identify without re-running the script.
  Restore the previous tool on toggle-off (`canvas.unsetMapTool(tool)`).

### 4.3 Which layers are searched

- Only the **per-video points layers** built in Phase 1 — never the route lines, never the
  basemap.
- Only those under a **season group that is currently visible** (checked in the layer
  tree). With `2025spring` and `2026spring` both loaded, unticking a season's group must
  stop its points from responding to clicks. Walk `QgsProject.instance().layerTreeRoot()`:
  for each top-level season group with `isVisible()`, collect the point layers in its
  subtree whose own node is checked.
- Rebuild this candidate list on every click (cheap), so toggling groups takes effect
  immediately without re-running the script.
- Identify the layer's season / video from the layer's own attributes or name (Phase 1
  stamps `season`, `group`, `video_id` on every feature), so the dock title does not depend
  on walking the tree back up.

### 4.4 The image viewer dock

- **One reusable dock**, not a new one per click. On first use, create a `QDockWidget`
  titled `"Distress Frame"`, `iface.addDockWidget(Qt.RightDockWidgetArea, dock)`; on later
  clicks just swap its contents and `dock.raise_()`. Stash the reference next to the tool.
- Contents: a `QGraphicsView` + `QGraphicsScene` holding a single `QGraphicsPixmapItem`,
  so the user gets **wheel-zoom and drag-pan on the photo** itself. A plain
  `QLabel.setPixmap` is acceptable as a first cut but gives no zoom on these large frames.
- Load with `QImageReader(path)` rather than `QPixmap(path)` directly: it lets you check
  `canRead()`, read `size()` before decoding, and honour `setAutoTransform(True)` for EXIF
  orientation. Frames here are full-resolution GoPro stills — decode once per click, and
  call `view.fitInView(item, Qt.KeepAspectRatio)` so the whole frame shows first, then let
  the user zoom in.
- **Title bar** — set `dock.setWindowTitle(f"{season} / {video_id} / frame {n}")` so a
  frame on screen is traceable to its file. Optionally show the resolved absolute path in a
  read-only line under the image, and add a "copy path" / "open folder" button.
- Optional: an attribute strip (or `QTableWidget`) under the image listing that frame's
  non-zero distress scores, read straight off the clicked feature.

### 4.5 Missing / unreadable image

- Phase 1 stamped `image_missing` on the feature and, where possible, the path it expected.
- If `image_missing` is true, or `QImageReader.canRead()` is false, show a text panel in
  the dock: the expected absolute path, the video folder, and a one-line reason
  ("file not found" / "unreadable / not an image"). Never an empty pane, never a traceback
  in the Python Console.

### 4.6 Re-run behaviour

- The script is expected to be re-run (new season, tweaked code). At the **start** of the
  `if IN_QGIS:` block, tear down a previous instance: if
  `iface.mainWindow()._distress_tool` exists, `canvas.unsetMapTool(old_tool)` and delete
  it; if the dock exists, `iface.removeDockWidget(old_dock)` and `old_dock.deleteLater()`;
  remove the old toolbar action. Then recreate. This keeps repeated runs from stacking
  duplicate docks and dead tools.

### 4.7 Testing this phase

- The hit-testing math (pixel tolerance → map rect, CRS transform of the search rect,
  nearest-of-N selection) can be pulled into a small pure function
  `nearest_feature(candidate_layers, map_point, tol_px, mupp, transforms)` and unit-tested
  with fake layer stubs — no canvas, no click.
- The tool wiring, the dock, and the toggle are verified by hand in QGIS: run the script on
  `2025spring`, zoom to a street, click a point (dock opens, correct title), untick the
  season group and click again (nothing happens), re-run the script (no duplicate dock).

**Deliverable:** in QGIS, clicking a roadside frame point opens that frame's annotated
distress image in a single reusable dock — pan/zoomable, titled with season / video /
frame, scoped to visible season groups, graceful on a missing file, and clean across
re-runs. The headless run is entirely unaffected.

---

## Phase 5 — Testing, Docs, Handoff

- Unit-test the QGIS-free helpers with a few tiny fixture folders: a normal `predict.csv`,
  one missing the `Pothole`/`Weather-L` columns, one with a blank coordinate row, one video
  folder with no `Results*/predict*.csv`. Cover `find_predict_csv`, `frame_index`,
  `parse_row`, `ordered_coords`.
- Optional fuller coverage with `pytest-qgis`.
- A short README: how to run in QGIS (Run Script) and headless (`python-qgis-ltr.bat
  distress_layers.py 2025spring`), the one-knob `SEASON` variable, and the paths.
- A dev note recording the target QGIS version (3.40 LTR), the run-context detection, and
  the season → group → video layer-tree layout.

---

## Risks to Plan Around

- **Inconsistent CSV schema** — `predict.csv` files differ in which distress columns they
  carry and in the `Results*/predict*.csv` path. Read by header name, glob for the CSV,
  and build a union field list. Column-index access will silently misalign attributes.
- **`Image-Name` is not a path** — it is a synthetic `outputimages/...` string. Resolve the
  real image from its basename against the CSV's own folder, and handle the file being
  absent.
- **Bad GPS fixes** — a blank, zero, or out-of-area `Latitude`/`Longitude` will misplace a
  point and stretch a route line. Reject and count them per video; do not let one row
  redraw the line.
- **Headless bootstrap fragility** — prefix path, PyQGIS `PYTHONPATH`, and GDAL/PROJ env
  must match the 3.40.15 install. Prefer `python-qgis-ltr.bat`, which sets all of it.
- **Memory-layer volume** — a season is thousands of frame points held in memory and
  rebuilt every run. The scale cutoff keeps them off the county view; if a run gets slow,
  cache each season to a GeoPackage next to `inputs/` instead of rebuilding.
- **Qt 5 / Qt 6 split** — handled by the `qgis.PyQt` shim; the only code affected is the
  Phase 4 dock.
- **Cross-season confusion** — with two seasons loaded, click hit-testing and any future
  symbology must stay season-scoped. Restrict identify to visible groups; give each
  season's routes a distinct color when styling lands.

---

## Sequencing

Setup is a single file with no packaging, so effort concentrates on **Phase 1** (the
season → layers walk and the schema union) and **Phase 4** (click-to-image, in-QGIS only).
Phase 3 is deliberately parked until the distress-score convention is confirmed.
