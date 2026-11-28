import csv
import os
import re
from step1_find_files import find_video_csvs

FRAME_RE = re.compile(r'(frame_\d+)\.\w+$', re.IGNORECASE)

def check_video(csv_path):
    csv_dir = os.path.dirname(csv_path)
    files_on_disk = set(os.listdir(csv_dir))

    exact = 0
    frame_match_only = 0
    no_match = 0
    total = 0

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            image_name = row.get("Image-Name")
            if not image_name:
                continue
            total += 1
            basename = os.path.basename(image_name)

            if basename in files_on_disk:
                exact += 1
                continue

            m = FRAME_RE.search(basename)
            if m:
                suffix = m.group(1)  # e.g. "frame_0"
                if any(f.lower().endswith(suffix.lower() + os.path.splitext(basename)[1].lower())
                       for f in files_on_disk):
                    frame_match_only += 1
                    continue

            no_match += 1

    return total, exact, frame_match_only, no_match


if __name__ == "__main__":
    season = "2025spring"
    data = find_video_csvs("inputs", season)
    for group, videos in data.items():
        for video, info in videos.items():
            total, exact, frame_only, none = check_video(info["csv_path"])
            if total == 0:
                continue
            print(f"{group}/{video}: total={total} exact={exact} frame_suffix_only={frame_only} no_match={none}")