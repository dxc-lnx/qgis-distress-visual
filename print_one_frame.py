import sys
import json
from step1_find_files import find_video_csvs
from step2_read_csv import read_predict_csv
from step3_clean_rows import clean_frames
from step4_assemble import assemble_video_record

INPUTS_ROOT = "inputs"

def main():
    season = sys.argv[1] if len(sys.argv) > 1 else "2025spring"
    data = find_video_csvs(INPUTS_ROOT, season)

    for group, videos in data.items():
        for video, info in videos.items():
            rows = read_predict_csv(info["csv_path"])
            frames = clean_frames(rows, info["csv_path"])
            record = assemble_video_record(info, frames)

            if record["frames"]:
                print(f"Video record for: {group}/{video}")
                print(f"  season:   {record['season']}")
                print(f"  group:    {record['group']}")
                print(f"  video:    {record['video']}")
                print(f"  csv_path: {record['csv_path']}")
                print(f"  total frames in this video: {len(record['frames'])}")
                print()
                print("First frame in detail:")
                print(json.dumps(record["frames"][0], indent=2))
                return  # stop after printing just one

if __name__ == "__main__":
    main()