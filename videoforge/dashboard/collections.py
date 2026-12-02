"""Shared playlist layout for the dashboard and the organized output tree."""

import csv
from pathlib import Path

from videoforge.dashboard.library import data_root

PLAYLISTS = {
    "html": "HTML",
    "css": "CSS",
    "html-quizzes": "HTML quizzes",
    "css-quizzes": "CSS quizzes",
    "python": "Python",
    "python-quizzes": "Python quizzes",
    "numpy": "NumPy",
    "numpy-quizzes": "NumPy quizzes",
    "pandas": "Pandas",
    "apis": "APIs",
    "striver-reels": "Striver 150 Reels",
    "striver-full": "Striver 150 Full",
    "leetcode": "LeetCode",
    "gpt-system-design": "GPT System Design",
    "gta6-system-design": "GTA 6 System Design",
    "top-5": "Top 5",
    "3d-explainers": "3D explainers",
    "long-form": "Long form",
    "documentaries": "Documentaries",
    "computing-history": "Computing History Season 1",
    "added": "Added MP4s",
}

INDEX_PLAYLISTS = {
    "html_reels": "html",
    "css_reels": "css",
    "html_quiz_reels": "html-quizzes",
    "css_quiz_reels": "css-quizzes",
    "api_reels": "apis",
    "gpt_system_design": "gpt-system-design",
    "gta6_system_design": "gta6-system-design",
    "top5_reels": "top-5",
    "leetcode_reels": "leetcode",
    "upload_ready": "python",
    "upload_ready_20": "python",
    "upload_ready_50": "python",
    "python_black_red_upload_ready": "python",
    "python_black_red_next_25_upload_ready": "python",
}
EPISODE_PREFIXES = {
    "html_quiz_": "html-quizzes",
    "css_quiz_": "css-quizzes",
    "html_": "html",
    "css_": "css",
    "api_": "apis",
    "pandas_": "pandas",
    "gpt_": "gpt-system-design",
    "gta6_": "gta6-system-design",
    "top5_": "top-5",
    "leetcode_": "leetcode",
}


def collection_index():
    index = data_root() / "output" / "uploading" / "index.csv"
    if not index.is_file():
        return {}
    with index.open(encoding="utf-8", newline="") as source:
        return {row["folder"]: row["source_collection"] for row in csv.DictReader(source)}


def playlist_id(key, index):
    parts = Path(key).parts
    if parts[0] == "upload_library":
        return "added"
    folder = parts[1]
    if folder == "striver_150_series":
        return "striver-reels" if any(part.endswith("_reel") for part in parts[2:-1]) else "striver-full"
    if folder == "3d_videos":
        return "3d-explainers"
    if folder == "long_form_youtube" and len(parts) > 3:
        episode = parts[2]
        if episode == "history_season_01":
            return "computing-history"
        if episode.partition("_")[2].startswith(("html_quiz_", "css_quiz_", "leetcode_")):
            return "long-form"
        return "documentaries"
    if folder == "uploading" and len(parts) > 3:
        episode = parts[2]
        if indexed := INDEX_PLAYLISTS.get(index.get(episode)):
            return indexed
        number, _, slug = episode.partition("_")
        for prefix, playlist in EPISODE_PREFIXES.items():
            if slug.startswith(prefix):
                return playlist
        if number.isdecimal():
            number = int(number)
            if number < 111:
                return "python"
            if number < 149:
                return "numpy"
            if number == 149:
                return "long-form"
            if number < 175:
                return "python-quizzes"
            if number < 181:
                return "numpy-quizzes"
    return f"output-{folder}" if len(parts) > 2 else "rendered-videos"


def playlist_name(key):
    if key in PLAYLISTS:
        return PLAYLISTS[key]
    return key.removeprefix("output-").replace("_", " ").replace("-", " ").capitalize()


def playlist_groups(keys):
    index = collection_index()
    groups = {playlist: [] for playlist in PLAYLISTS}
    for key in keys:
        if "previous_title_renders" in Path(key).parts:
            continue
        groups.setdefault(playlist_id(key, index), []).append(key)
    return {playlist: sorted(videos) for playlist, videos in groups.items() if videos}
