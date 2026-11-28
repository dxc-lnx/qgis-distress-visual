import os
import re
import math
from viz_config import LAT_MIN, LAT_MAX, LON_MIN, LON_MAX, MAX_JUMP_METERS

FRAME_RE = re.compile(r'(frame_\d+)\.\w+$', re.IGNORECASE)


def _haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def resolve_image_path(image_name, csv_dir, files_on_disk):
    if not image_name:
        return None, True
    basename = os.path.basename(image_name)
    if basename in files_on_disk:
        return os.path.join(csv_dir, basename), False
    m = FRAME_RE.search(basename)
    if m:
        suffix = m.group(1)
        ext = os.path.splitext(basename)[1].lower()
        for f in files_on_disk:
            if f.lower().endswith(suffix.lower() + ext):
                return os.path.join(csv_dir, f), False
    return None, True


def clean_frames(rows, csv_path):
    csv_dir = os.path.dirname(csv_path)
    files_on_disk = set(os.listdir(csv_dir))
    clean = []
    prev_lat, prev_lon = None, None

    for row in rows:
        lat_raw, lon_raw = row["lat"], row["lon"]
        try:
            lat = float(lat_raw)
            lon = float(lon_raw)
        except (TypeError, ValueError):
            continue

        if not (LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX):
            continue

        if prev_lat is not None:
            dist = _haversine_m(prev_lat, prev_lon, lat, lon)
            if dist > MAX_JUMP_METERS:
                continue

        prev_lat, prev_lon = lat, lon

        image_path, image_missing = resolve_image_path(
            row["image_name"], csv_dir, files_on_disk
        )

        clean.append({
            "frame_index": row["frame_index"],
            "lat": lat,
            "lon": lon,
            "image_path": image_path,
            "image_missing": image_missing,
            "scores": row["scores"],
        })

    return clean