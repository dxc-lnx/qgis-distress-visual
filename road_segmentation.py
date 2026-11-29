"""Build junction-to-junction road sections from OpenStreetMap for a pilot area.

Examples:
    python road_segmentation.py
        (no arguments: opens a window to browse to the boundary file and enter
        the agency name)
    python road_segmentation.py --boundary inputs/boundaries/chico_city_limits.geojson --agency Chico

Outputs are named <agency>_<YYYYMMDD> under outputs/road_segments/.

The input must be a polygon or multipolygon vector layer with a defined CRS.
The script dissolves its features into one study boundary, downloads a buffered
driving network, segments it at mapped junctions/dead ends, clips sections to
the exact polygon, and writes a GeoPackage, Shapefile, and run README.
"""

import argparse
import json
import queue
import re
import sys
import threading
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
    parser.add_argument(
        "--agency", default=None,
        help="Agency name; outputs are named <agency>_<YYYYMMDD>. Overrides --name.",
    )
    parser.add_argument("--name", default="chico_pilot",
                        help="Exact output basename (used when --agency is not given).")
    parser.add_argument(
        "--include-service", action="store_true",
        help="Include highway=service (parking aisles and driveways may be included).",
    )
    parser.add_argument(
        "--overpass-url", default=None,
        help="Overpass API base URL to try first (e.g. a private instance).",
    )
    return parser.parse_args()


def output_basename(agency, when=None):
    """Return '<agency>_<YYYYMMDD>' with the agency made safe for file names."""
    safe = re.sub(r"[^A-Za-z0-9]+", "_", agency or "").strip("_")
    if not safe:
        raise SystemExit("Agency name must contain at least one letter or digit.")
    return f"{safe}_{(when or datetime.now()):%Y%m%d}"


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


def download_graph(polygon, custom_filter, first_url=None, log=print):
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
            log(f"  {url} failed ({reason}); retrying in {wait}s...")
            time.sleep(wait)
            wait = min(wait * 2, 60)
    raise SystemExit(
        f"All Overpass servers failed after {DOWNLOAD_ROUNDS} rounds. Try again later "
        f"or pass --overpass-url. Last error: {last_error}"
    )


def run_segmentation(boundary, name, output_dir=DEFAULT_OUT, buffer_m=DEFAULT_BUFFER_M,
                     boundary_layer=None, include_service=False, overpass_url=None,
                     log=print):
    """Run the whole workflow and return the path of the Shapefile written.

    Problems are reported by raising SystemExit with a readable message;
    progress messages go to ``log``.
    """
    args = argparse.Namespace(
        boundary=Path(boundary), name=name, output_dir=Path(output_dir),
        buffer_m=buffer_m, boundary_layer=boundary_layer,
        include_service=include_service, overpass_url=overpass_url,
    )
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

    log("Downloading buffered OSM driving network (this can take a few minutes)...")
    graph, overpass_url = download_graph(
        buffered_wgs84, custom_filter, args.overpass_url, log=log
    )
    log("Segmenting and clipping road sections...")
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
    log(f"Wrote {len(sections)} road sections to {gpkg_path}")
    log(f"Wrote Shapefile to {shp_path}")
    log(f"Run metadata: {readme_path}")
    return shp_path


def launch_gui():
    """Open a small window: browse to the boundary, enter the agency, run."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk

    root = tk.Tk()
    root.title("Road Segmentation")
    root.minsize(640, 420)

    boundary_var = tk.StringVar()
    agency_var = tk.StringVar()
    service_var = tk.BooleanVar(value=False)
    preview_var = tk.StringVar()
    events = queue.Queue()  # worker thread -> UI: ("log" | "done" | "error", text)

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(5, weight=1)

    def browse():
        start = PROJECT_DIR / "inputs" / "boundaries"
        path = filedialog.askopenfilename(
            parent=root,
            title="Select boundary file",
            initialdir=start if start.is_dir() else PROJECT_DIR,
            filetypes=[("GeoJSON", "*.geojson *.json"), ("All files", "*.*")],
        )
        if path:
            boundary_var.set(str(Path(path)))

    ttk.Label(frame, text="Boundary file:").grid(row=0, column=0, sticky="w", pady=4)
    ttk.Entry(frame, textvariable=boundary_var).grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Button(frame, text="Browse...", command=browse).grid(row=0, column=2)

    ttk.Label(frame, text="Agency name:").grid(row=1, column=0, sticky="w", pady=4)
    agency_entry = ttk.Entry(frame, textvariable=agency_var)
    agency_entry.grid(row=1, column=1, sticky="ew", padx=6)

    ttk.Label(frame, text="Output:").grid(row=2, column=0, sticky="w", pady=4)
    ttk.Label(frame, textvariable=preview_var, foreground="#555555").grid(
        row=2, column=1, columnspan=2, sticky="w", padx=6
    )

    ttk.Checkbutton(
        frame, text="Include service roads (driveways, parking aisles)", variable=service_var
    ).grid(row=3, column=1, columnspan=2, sticky="w", padx=6, pady=4)

    run_button = ttk.Button(frame, text="Run")
    run_button.grid(row=4, column=1, sticky="w", padx=6, pady=8)

    log_box = scrolledtext.ScrolledText(frame, height=12, state="disabled", wrap="word")
    log_box.grid(row=5, column=0, columnspan=3, sticky="nsew")

    def update_preview(*_):
        try:
            preview_var.set(str(DEFAULT_OUT / f"{output_basename(agency_var.get())}.shp"))
        except SystemExit:
            preview_var.set("(enter an agency name)")

    agency_var.trace_add("write", update_preview)
    update_preview()

    def append_log(text):
        log_box.configure(state="normal")
        log_box.insert("end", text + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def worker(boundary, name, include_service):
        try:
            shp_path = run_segmentation(
                boundary, name, include_service=include_service,
                log=lambda message: events.put(("log", str(message))),
            )
            events.put(("done", str(shp_path)))
        except SystemExit as error:
            events.put(("error", str(error)))
        except Exception as error:  # show unexpected failures instead of dying silently
            events.put(("error", f"{type(error).__name__}: {error}"))

    def start():
        boundary_text = boundary_var.get().strip().strip('"')
        if not boundary_text:
            messagebox.showwarning("Road Segmentation", "Choose a boundary file.", parent=root)
            return
        boundary = Path(boundary_text)
        if not boundary.is_file():
            messagebox.showerror(
                "Road Segmentation", f"Boundary file not found:\n{boundary}", parent=root
            )
            return
        try:
            name = output_basename(agency_var.get())
        except SystemExit as error:
            messagebox.showwarning("Road Segmentation", str(error), parent=root)
            agency_entry.focus_set()
            return
        if (DEFAULT_OUT / f"{name}.shp").exists() and not messagebox.askyesno(
            "Road Segmentation",
            f"{name} already exists in\n{DEFAULT_OUT}\n\nOverwrite it?",
            parent=root,
        ):
            return
        run_button.configure(state="disabled")
        append_log(f"--- {name} ---")
        threading.Thread(
            target=worker, args=(boundary, name, service_var.get()), daemon=True
        ).start()

    def poll():
        try:
            while True:
                kind, text = events.get_nowait()
                if kind == "log":
                    append_log(text)
                    continue
                run_button.configure(state="normal")
                if kind == "done":
                    append_log("Done.")
                    messagebox.showinfo("Road Segmentation", f"Wrote:\n{text}", parent=root)
                else:
                    append_log(f"ERROR: {text}")
                    messagebox.showerror("Road Segmentation", text, parent=root)
        except queue.Empty:
            pass
        root.after(100, poll)

    run_button.configure(command=start)
    poll()
    root.mainloop()


def main():
    if len(sys.argv) == 1:
        launch_gui()
        return
    args = parse_args()
    name = output_basename(args.agency) if args.agency else args.name
    run_segmentation(
        args.boundary, name, output_dir=args.output_dir, buffer_m=args.buffer_m,
        boundary_layer=args.boundary_layer, include_service=args.include_service,
        overpass_url=args.overpass_url,
    )


if __name__ == "__main__":
    main()
