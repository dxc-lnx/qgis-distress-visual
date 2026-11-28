import csv
import os
import re

# Pulls the frame number out of image names like "res_st_td_frame_12.jpg"
FRAME_NUM_RE = re.compile(r'frame_(\d+)', re.IGNORECASE)


def read_predict_csv(csv_path):
    """
    Read a predict.csv by header name (columns vary between files).
    Returns a list of dicts, one per row, sorted by frame_index, with:
      - lat, lon (raw strings, not yet validated)
      - image_name (raw value from Image-Name column)
      - scores: dict of all other non-empty columns (Alligator-*, Block-*, etc.)
      - frame_index: frame number parsed from image_name (e.g. ..._frame_12.jpg -> 12),
        falling back to row order in the file (0-based). Some CSVs list rows in
        alphabetical order (frame_1, frame_10, frame_2...), so row order alone is unreliable.
    """
    rows = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            lat = row.get("Latitude")
            lon = row.get("Longitude")
            image_name = row.get("Image-Name")

            # everything else that isn't lat/lon/image-name is a score column
            scores = {
                k: v for k, v in row.items()
                if k not in ("Latitude", "Longitude", "Image-Name", "PCI") and v not in (None, "")
            }

            # use the real frame number when the image name has one, else row order
            m = FRAME_NUM_RE.search(image_name or "")
            frame_index = int(m.group(1)) if m else i

            rows.append({
                "frame_index": frame_index,
                "lat": lat,
                "lon": lon,
                "image_name": image_name,
                "scores": scores,
            })
    # put rows in capture order so the jump filter (step3) and route lines (step6)
    # compare true neighbors; sort is stable, so ties keep their file order
    rows.sort(key=lambda r: r["frame_index"])
    return rows
