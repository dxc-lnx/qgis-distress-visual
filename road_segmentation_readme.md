# Road Segmentation

`road_segmentation.py` builds junction-to-junction road sections for an agency from
OpenStreetMap. You give it a polygon boundary (for example a city limit or county
boundary) and an agency name; it downloads the driving network inside that boundary,
splits it at mapped junctions and dead ends, and writes the sections as a Shapefile and a
GeoPackage.

It is a separate workflow from the main distress pipeline (`main.py`) and does not need
QGIS to run. Use QGIS to create or inspect the boundary and to view or edit the outputs.

## Setup

The script needs Python with `geopandas`, `osmnx`, `requests` and `shapely`. The window
uses Tkinter, which ships with the standard Windows Python installer.

With a virtual environment in the project folder:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Or with Conda:

```bash
conda activate qgis-env
conda install -c conda-forge osmnx geopandas
```

An internet connection is required: the road network is downloaded from the public
OpenStreetMap Overpass servers each time the script runs.

## Boundary file

The boundary must be a vector layer with a defined CRS that contains Polygon or
MultiPolygon features. GeoJSON, Shapefile and GeoPackage all work. If the file has several
features they are dissolved into one study boundary.

Boundaries already in this repository:

| File | Area |
| --- | --- |
| [`inputs/boundaries/chico_city_limits.geojson`](inputs/boundaries/chico_city_limits.geojson) | City of Chico city limits |
| [`inputs/boundaries/tehama_county_boundary.geojson`](inputs/boundaries/tehama_county_boundary.geojson) | Tehama County |

Source details for the Chico boundary are in
[`inputs/boundaries/README.md`](inputs/boundaries/README.md).

## Run with the window

Run the script with no arguments:

```bash
python road_segmentation.py
```

1. Click **Browse...** and select the boundary `.geojson` file.
2. Type the **Agency name** (for example `Tehama County`). The **Output** line shows the
   file that will be written.
3. Optionally tick **Include service roads** to add `highway=service` roads such as
   driveways and parking aisles.
4. Click **Run**. Progress appears in the log box. The download can take a few minutes
   for a large area; the window stays responsive while it runs.

A message box reports the output path when the run finishes, or the reason if it fails.
If outputs for the same agency and date already exist, the window asks before
overwriting them.

## Run from the command line

```bash
python road_segmentation.py --boundary inputs/boundaries/chico_city_limits.geojson --agency Chico
```

| Option | Meaning |
| --- | --- |
| `--boundary PATH` | Boundary file. Required. |
| `--agency NAME` | Agency name; outputs are named `<agency>_<YYYYMMDD>`. |
| `--name NAME` | Exact output base name, used when `--agency` is not given (default `chico_pilot`). |
| `--boundary-layer NAME` | Layer to read when the boundary is a multi-layer GeoPackage. |
| `--buffer-m METERS` | Buffer around the boundary for the download (default `250`). |
| `--output-dir PATH` | Output folder (default `outputs/road_segments`). |
| `--include-service` | Include `highway=service` roads. |
| `--overpass-url URL` | Overpass server to try first, such as a private instance. |

## Outputs

Files are written to `outputs/road_segments/` and named `<agency>_<YYYYMMDD>`, using the
date of the run. Spaces and punctuation in the agency name become underscores, so
`Tehama County` run on 28 November 2026 gives `Tehama_County_20261128`.

| File | Contents |
| --- | --- |
| `<agency>_<date>.shp`, `.shx`, `.dbf`, `.prj`, `.cpg` | Road sections as a Shapefile. Keep these five files together. |
| `<agency>_<date>.gpkg` | GeoPackage with two layers: `road_sections` and `pilot_boundary` (the dissolved boundary). |
| `<agency>_<date>_README.json` | Run details: boundary file, date retrieved, server used, road filter, section count. |

All outputs are in WGS 84 (EPSG:4326). Each road section has these fields:

| Field | Meaning |
| --- | --- |
| `seg_id` | Section ID, `S0000001` onward. |
| `name` | Street name from OpenStreetMap, if any. |
| `road_type` | OpenStreetMap `highway` class (residential, primary, ...). |
| `oneway` | Whether the road is mapped as one-way. |
| `from_id`, `to_id` | IDs of the section's two end points; sections that meet share an ID. |
| `length_m` | Section length in meters. |
| `bdy_cut` | `True` if the section was cut by the boundary rather than ending at a junction. |

## How it works

1. The boundary is buffered (250 m by default) and the driving network inside the
   buffered area is downloaded from OpenStreetMap.
2. The network is split into sections at mapped junctions and dead ends. Two-way roads
   are kept as one section, not one per direction.
3. Sections are clipped to the original, unbuffered boundary. Buffering first means the
   boundary cut does not create false junctions.

The public Overpass servers are sometimes busy. The script retries automatically across
three servers; if all of them fail, wait a few minutes and run it again, or pass
`--overpass-url`.

## Editing the result in QGIS

- To divide a section or remove an unwanted road, follow
  [`QGIS_EDIT_ROADS_README.md`](QGIS_EDIT_ROADS_README.md).
- To merge sections, follow [`QGIS_MERGE_ROADS_README.md`](QGIS_MERGE_ROADS_README.md).

## Data source and license

Road data is © OpenStreetMap contributors, available under the Open Database License
(ODbL). Keep this attribution with any product made from the outputs.
