"""Build junction-to-junction road sections from OpenStreetMap for a pilot area.

Example:
    python road_segmentation.py --boundary inputs/chico_pilot_boundary.geojson

The input must be a polygon or multipolygon vector layer with a defined CRS.
The script dissolves its features into one study boundary, downloads a buffered
driving network, segments it at mapped junctions/dead ends, clips sections to
the exact polygon, and writes a GeoPackage, Shapefile, and run README.
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import requests
from osmnx._errors import ResponseStatusCodeError
from shapely.ops import unary_union


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = PROJECT_DIR / "outputs" / "road_segments"
DEFAULT_BUFFER_M = 250
# Public Overpass servers, tried in order; each is retried when busy.
OVERPASS_URLS = [
    "https://overpass-api.de/api",
    "https://overpass.private.coffee/api",
    "https://maps.mail.ru/osm/tools/overpass/api",
]
DOWNLOAD_ROUNDS = 3


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--boundary", type=Path, required=True,
        help="Input polygon boundary file (Shapefile, GeoPackage, or GeoJSON).",
    )
    parser.add_argument("--boundary-layer", default=None,
                        help="Layer name when --boundary is a multi-layer GeoPackage.")
    parser.add_argument("--buffer-m", type=float, default=DEFAULT_BUFFER_M)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--name", default="chico_pilot", help="Output basename.")
    parser.add_argument(
        "--include-service", action="store_true",
        help="Include highway=service (parking aisles and driveways may be included).",
    )
    parser.add_argument(
        "--overpass-url", default=None,
        help="Overpass API base URL to try first (e.g. a private instance).",
    )
    return parser.parse_args()


def edge_value(value):
    """Turn list-valued OSMnx attributes into readable stable text."""
    if isinstance(value, (list, tuple, set)):
        values = sorted({str(v) for v in value if v not in (None, "")})
        return "; ".join(values) if values else None
    return None if value in (None, "") else str(value)


def undirected_geometry_key(geometry, precision=7):
    """Canonical coordinate sequence so reverse directed edges share a key."""
    coords = tuple((round(x, precision), round(y, precision)) for x, y, *rest in geometry.coords)
    reverse = tuple(reversed(coords))
    return min(coords, reverse)


def as_lines(geometry):
    if geometry is None or geometry.is_empty:
        return []
    if geometry.geom_type == "LineString":
        return [geometry]
    if geometry.geom_type == "MultiLineString":
        return [part for part in geometry.geoms if not part.is_empty and part.length > 0]
    if geometry.geom_type == "GeometryCollection":
        return [line for part in geometry.geoms for line in as_lines(part)]
    return []


def download_graph(polygon, custom_filter, first_url=None):
    """Download the network, rotating Overpass servers with exponential backoff.

    The public servers regularly answer 429/502/504 when busy, so a single
    failed request is not fatal. Returns (graph, url that succeeded).
    """
    urls = ([first_url] if first_url else []) + [u for u in OVERPASS_URLS if u != first_url]
    wait = 5
    last_error = None
    for attempt in range(1, DOWNLOAD_ROUNDS * len(urls) + 1):
        url = urls[(attempt - 1) % len(urls)]
        ox.settings.overpass_url = url
        try:
            graph = ox.graph.graph_from_polygon(
                polygon,
                network_type="drive",
                custom_filter=custom_filter,
                simplify=True,
                retain_all=True,
                truncate_by_edge=True,
            )
            return graph, url
        except (ResponseStatusCodeError, requests.exceptions.RequestException) as error:
            last_error = error
            reason = str(error).strip().splitlines()[0][:120]
            print(f"  {url} failed ({reason}); retrying in {wait}s...")
            time.sleep(wait)
            wait = min(wait * 2, 60)
    raise SystemExit(
        f"All Overpass servers failed after {DOWNLOAD_ROUNDS} rounds. Try again later "
        f"or pass --overpass-url. Last error: {last_error}"
    )


def main():
    args = parse_args()
    if args.buffer_m < 0:
        raise SystemExit("Invalid buffer: require buffer>=0.")
    if not args.boundary.is_file():
        raise SystemExit(f"Boundary file not found: {args.boundary}")

    read_options = {}
    if args.boundary_layer:
        read_options["layer"] = args.boundary_layer
    try:
        source_boundary = gpd.read_file(args.boundary, **read_options)
    except Exception as error:
        raise SystemExit(f"Could not read boundary file {args.boundary}: {error}")
    if source_boundary.empty:
        raise SystemExit("Boundary file has no features.")
    if source_boundary.crs is None:
        raise SystemExit("Boundary file has no CRS; assign its source CRS before running.")

    polygon_geometries = [
        geometry for geometry in source_boundary.geometry
        if geometry is not None and not geometry.is_empty
        and geometry.geom_type in ("Polygon", "MultiPolygon")
    ]
    if not polygon_geometries:
        raise SystemExit("Boundary layer contains no Polygon or MultiPolygon features.")
    boundary_geometry = unary_union(polygon_geometries)
    if not boundary_geometry.is_valid:
        raise SystemExit("Boundary polygon is invalid; repair it in QGIS before running.")

    boundary = gpd.GeoDataFrame(
        {"name": [args.name]}, geometry=[boundary_geometry], crs=source_boundary.crs
    ).to_crs("EPSG:4326")
    boundary_m = boundary.to_crs(boundary.estimate_utm_crs())
    buffered = boundary_m.geometry.iloc[0].buffer(args.buffer_m)
    buffered_wgs84 = gpd.GeoSeries([buffered], crs=boundary_m.crs).to_crs("EPSG:4326").iloc[0]

    highway_values = (
        "motorway|motorway_link|trunk|trunk_link|primary|primary_link|"
        "secondary|secondary_link|tertiary|tertiary_link|unclassified|"
        "residential|living_street"
    )
    if args.include_service:
        highway_values += "|service"
    custom_filter = f'["highway"~"^({highway_values})$"]'

    print("Downloading buffered OSM driving network...")
    graph, overpass_url = download_graph(buffered_wgs84, custom_filter, args.overpass_url)
    _, edges = ox.convert.graph_to_gdfs(graph, nodes=True, edges=True)
    if edges.empty:
        raise SystemExit("OpenStreetMap returned no road edges for this pilot bbox.")

    # One directed graph edge per direction is common for two-way roads. Keep one
    # copy of coincident reverse geometries; separate carriageways remain distinct.
    seen = set()
    unique_rows = []
    for _, row in edges.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty or geom.geom_type != "LineString":
            continue
        # Include OSM way identity so unrelated coincident ways are not
        # collapsed merely because their geometries happen to overlap.
        way_ids = edge_value(row.get("osmid"))
        key = (way_ids, undirected_geometry_key(geom))
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(row)
    edges = gpd.GeoDataFrame(unique_rows, geometry="geometry", crs=edges.crs)

    # Clip only after graph simplification so boundary cuts do not become false
    # network junctions during segmentation.
    edges_m = edges.to_crs(boundary_m.crs)
    clipped_rows = []
    for _, row in edges_m.iterrows():
        clipped = row.geometry.intersection(boundary_m.geometry.iloc[0])
        pieces = as_lines(clipped)
        for part_index, line in enumerate(pieces):
            if line.length <= 0:
                continue
            data = row.drop(labels=["geometry"]).to_dict()
            data["name"] = edge_value(data.get("name"))
            data["road_type"] = edge_value(data.get("highway"))
            data["oneway"] = edge_value(data.get("oneway"))
            data["bdy_cut"] = not row.geometry.within(boundary_m.geometry.iloc[0])
            data["length_m"] = float(line.length)
            data["piece"] = part_index
            data["geometry"] = line
            clipped_rows.append(data)

    if not clipped_rows:
        raise SystemExit("No road sections intersect the exact pilot boundary.")

    sections = gpd.GeoDataFrame(clipped_rows, geometry="geometry", crs=boundary_m.crs)
    endpoint_keys = {}

    def endpoint_id(coord):
        key = (round(coord[0], 2), round(coord[1], 2))
        if key not in endpoint_keys:
            endpoint_keys[key] = f"N{len(endpoint_keys) + 1:06d}"
        return endpoint_keys[key]

    sections["from_id"] = [endpoint_id(geom.coords[0]) for geom in sections.geometry]
    sections["to_id"] = [endpoint_id(geom.coords[-1]) for geom in sections.geometry]
    sections["seg_id"] = [f"S{i:07d}" for i in range(1, len(sections) + 1)]
    sections["bdy_cut"] = sections["bdy_cut"].astype(bool)

    keep = ["seg_id", "name", "road_type", "oneway", "from_id", "to_id", "length_m", "bdy_cut", "geometry"]
    # Shapefile-compatible field names are kept even in this pilot GeoPackage.
    sections = sections[keep].to_crs("EPSG:4326")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = args.output_dir / f"{args.name}.gpkg"
    shp_path = args.output_dir / f"{args.name}.shp"
    sections.to_file(gpkg_path, layer="road_sections", driver="GPKG")
    boundary.to_file(gpkg_path, layer="pilot_boundary", driver="GPKG", mode="a")
    sections.to_file(shp_path, driver="ESRI Shapefile", encoding="UTF-8")

    metadata = {
        "name": args.name,
        "source": "OpenStreetMap via OSMnx / Overpass API",
        "overpass_url": overpass_url,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "boundary_file": str(args.boundary.resolve()),
        "boundary_layer": args.boundary_layer,
        "boundary_source_crs": str(source_boundary.crs),
        "boundary_geometry_type": boundary.geometry.iloc[0].geom_type,
        "boundary_bbox_wgs84": list(boundary.total_bounds),
        "boundary_feature_count": int(len(polygon_geometries)),
        "buffer_m": args.buffer_m,
        "network_type": "drive",
        "highway_filter": custom_filter,
        "retain_all": True,
        "segmentation": "OSMnx simplified graph edges, clipped to exact input polygon",
        "output_crs": "EPSG:4326",
        "source_attribution": "© OpenStreetMap contributors",
        "license": "Open Database License (ODbL)",
        "section_count": int(len(sections)),
        "shapefile": str(shp_path),
        "shapefile_components": [
            f"{args.name}.shp", f"{args.name}.shx", f"{args.name}.dbf",
            f"{args.name}.prj", f"{args.name}.cpg",
        ],
    }
    readme_path = args.output_dir / f"{args.name}_README.json"
    readme_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Wrote {len(sections)} road sections to {gpkg_path}")
    print(f"Wrote Shapefile to {shp_path}")
    print(f"Run metadata: {readme_path}")


if __name__ == "__main__":
    main()
