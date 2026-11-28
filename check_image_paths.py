import sys
from step1_find_files import find_video_csvs
from step2_read_csv import read_predict_csv
from step3_clean_rows import clean_frames

INPUTS_ROOT = "inputs"

def main():
    season = sys.argv[1] if len(sys.argv) > 1 else "2025spring"
    data = find_video_csvs(INPUTS_ROOT, season)

    total_valid = 0
    total_with_path = 0
    total_without_path = 0

    for group, videos in data.items():
        for video, info in videos.items():
            rows = read_predict_csv(info["csv_path"])
            frames = clean_frames(rows, info["csv_path"])

            for f in frames:
                total_valid += 1
                if f["image_path"]:
                    total_with_path += 1
                else:
                    total_without_path += 1
                    print(f"NO PATH: {group}/{video} frame_index={f['frame_index']}")

    print(f"\nTotal valid frames: {total_valid}")
    print(f"With image_path set: {total_with_path}")
    print(f"Without image_path (None): {total_without_path}")

if __name__ == "__main__":
    main()