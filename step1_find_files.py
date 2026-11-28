import os
import glob


def _is_video_dir(path):
    return path.upper().endswith(".MP4") and os.path.isdir(path)


def _video_info(video_path, season, group_name):
    """Info for one video folder, or None when it has no predict*.csv."""
    pattern = os.path.join(video_path, "processed_frames", "*", "predict*.csv")
    csv_candidates = glob.glob(pattern)

    if not csv_candidates:
        print(f"WARNING: no predict.csv found for {video_path}")
        return None

    newest_csv = max(csv_candidates, key=lambda p: os.path.getmtime(os.path.dirname(p)))
    return {
        "csv_path": newest_csv,
        "season": season,
        "group": group_name,
        "video": os.path.basename(video_path),
    }


def find_video_csvs(inputs_root, season):
    """
    Find each video's newest predict*.csv under inputs/<season>/.
    Two layouts are supported, and may be mixed in one season:
      inputs/<season>/<group>/<video>.MP4/   (videos sorted into group folders)
      inputs/<season>/<video>.MP4/           (videos directly in the season folder;
                                              the season name is used as the group)
    'season' is not validated or assumed — just the folder name to look under,
    and it's attached to every record as metadata for downstream steps.

    Returns: {group_name: {video_name: {"csv_path": ..., "season": season}}}
    """
    season_path = os.path.join(inputs_root, season)
    result = {}

    for name in sorted(os.listdir(season_path)):
        path = os.path.join(season_path, name)
        if not os.path.isdir(path):
            continue

        if _is_video_dir(path):
            # video folder directly under the season
            info = _video_info(path, season, season)
            if info:
                result.setdefault(season, {})[name] = info
            continue

        # group folder holding video folders
        for video_name in sorted(os.listdir(path)):
            video_path = os.path.join(path, video_name)
            if not _is_video_dir(video_path):
                continue
            info = _video_info(video_path, season, name)
            if info:
                result.setdefault(name, {})[video_name] = info

    if not result:
        print(f"WARNING: no video folders (*.MP4) found under {season_path}")

    return result
