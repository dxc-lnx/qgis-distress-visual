import csv
import os


def export_pci_csv(records, season, output_dir):
    """Write one CSV with every frame of the season, including its PCI."""
    score_names = []
    for record in records:
        for frame in record["frames"]:
            for name in frame["scores"]:
                if name not in score_names:
                    score_names.append(name)
    score_names.sort()

    header = ["season", "group", "video", "frame_index", "lat", "lon",
              "image_path", "image_missing", "PCI"] + score_names

    csv_path = os.path.join(output_dir, "pci_" + season + ".csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for record in records:
            for frame in record["frames"]:
                row = [record["season"], record["group"], record["video"],
                       frame["frame_index"], frame["lat"], frame["lon"],
                       frame["image_path"], frame["image_missing"],
                       frame["pci"]]
                for name in score_names:
                    row.append(frame["scores"].get(name, ""))
                writer.writerow(row)
    return csv_path

def write_pci_to_inputs(records):
    """Add or update a PCI column in each video's original predict csv."""
    for record in records:
        csv_path = record["csv_path"]

        pci_by_index = {}
        for frame in record["frames"]:
            pci_by_index[frame["frame_index"]] = frame["pci"]

        with open(csv_path, "rb") as f:
            has_bom = f.read(3) == b"\xef\xbb\xbf"

        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))

        if len(rows) == 0:
            continue

        header = rows[0]
        if "PCI" in header:
            pci_col = header.index("PCI")
        else:
            header.append("PCI")
            pci_col = len(header) - 1

        out_rows = [header]
        data_index = 0
        for row in rows[1:]:
            if row == []:
                out_rows.append(row)
                continue
            value = pci_by_index.get(data_index, "")
            while len(row) < pci_col:
                row.append("")
            if len(row) == pci_col:
                row.append(value)
            else:
                row[pci_col] = value
            out_rows.append(row)
            data_index = data_index + 1

        encoding = "utf-8-sig" if has_bom else "utf-8"
        with open(csv_path, "w", newline="", encoding=encoding) as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerows(out_rows)