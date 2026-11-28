# Road Segmentation Work Plan

## Objective

Develop a Python script that exports mapped roads within a city or county as a line shapefile. Each feature represents a road section between connected junctions, dead ends, or boundary crossings. Retain the full road geometry, including curves, between those endpoints.

Use OpenStreetMap for the road network, OSMnx for graph processing, GeoPandas for GIS operations and export, and QGIS for visual review.

## Development steps

1. **Define the area and road coverage.** Accept a fully qualified place name or a boundary polygon from a GIS file. Use an official city or county boundary when the legal boundary matters. Start with motor-vehicle roads, including ramps and service roads. Provide explicit options for private roads, driveways, and trails. Record the filters used for each run.

2. **Acquire road data for the area and a buffer.** Use OSMnx to download the pilot city's network from OpenStreetMap. Keep disconnected components so isolated roads and small networks are retained. Add support for processing a dated regional `.osm.pbf` extract locally for large counties and recurring runs. Record the source and data date. [OSMnx reference](https://osmnx.readthedocs.io/en/stable/user-reference.html) · [Geofabrik downloads](https://www.geofabrik.de/data/download.html)

3. **Build road sections from network connectivity.** Simplify the graph through intermediate shape points while preserving the road geometry, junctions, dead ends, and isolated loops. Use mapped connections to distinguish junctions from grade-separated crossings. Collapse reciprocal graph edges for the same physical two-way centerline into one feature. Keep separately mapped carriageways and ramps as separate features. [OSMnx simplification reference](https://osmnx.readthedocs.io/en/stable/user-reference.html#osmnx.simplification.simplify_graph)

4. **Clip the sections to the exact boundary.** Segment the buffered network first to preserve the context of junctions near the boundary. Clip the completed lines to the original polygon. Export disconnected clipped pieces as separate records, assign IDs to newly created endpoints, and flag the affected sections. Calculate lengths from the clipped geometry in a suitable projected coordinate system.

5. **Export the shapefile and document the run.** Use the fields below and write the `.shp`, `.shx`, `.dbf`, `.prj`, and `.cpg` files with a common basename. Package them with a README recording the boundary source, road filters, data date, coordinate system, and OpenStreetMap attribution and license. Keep field names within 10 characters for shapefile compatibility. [GDAL shapefile reference](https://gdal.org/en/stable/drivers/vector/shapefile.html) · [OpenStreetMap licensing](https://www.openstreetmap.org/copyright)

6. **Validate a pilot city, then run a county.** In QGIS, inspect a four-way junction, T-junction, overpass, roundabout, divided road, cul-de-sac, and boundary crossing. Automate checks for empty or zero-length lines, duplicate segment IDs or centerlines, and geometry outside the boundary. Where an open local road-centerline layer exists, compare coverage by road class and investigate gaps. Coverage depends on what the source has mapped and which road classes the script includes.

## Output fields

- `seg_id` — Unique ID for each exported section.
- `name` — Mapped road name, when available.
- `road_type` — Road classification from the source.
- `oneway` — Whether the road is mapped as one-way, when known.
- `from_id` and `to_id` — IDs for the endpoints in geometry order, including junctions, dead ends, and boundary cuts.
- `length_m` — Length of the final section in meters.
- `bdy_cut` — Whether clipping created an endpoint for the section.

## Pilot decision

Use mapped connections as the default definition of a junction. A roundabout or divided-road intersection can therefore contain several short sections. If the intended analysis requires one record per logical intersection, evaluate grouping those junction nodes after the pilot.
