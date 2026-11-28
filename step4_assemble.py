def assemble_video_record(info, frames):
    """
    Combine step1 info + step3 frames into one clean per-video record.
    This is the final data structure that layer-building steps consume —
    no more CSV/file logic after this point.
    """
    return {
        "season": info["season"],
        "group": info["group"],
        "video": info["video"],
        "csv_path": info["csv_path"],
        "frames": frames,
    }