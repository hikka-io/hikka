from .constants import CHAPTER_MINUTES, VOLUME_MINUTES


# Episodes, volumes and chapters added by history entry
def find_progress(history_entry):
    before = history_entry.get("before", {})
    after = history_entry["after"]

    progress = {"episodes": 0, "volumes": 0, "chapters": 0}

    if "episodes" in after:
        before_episodes = before.get("episodes") or 0

        # Fewer episodes than before means rewatch
        if after["episodes"] < before_episodes:
            before_episodes = 0

        progress["episodes"] = after["episodes"] - before_episodes

    if "volumes" in after:
        before_volumes = before.get("volumes") or 0

        if after["volumes"] < before_volumes:
            before_volumes = 0

        progress["volumes"] = after["volumes"] - before_volumes

    # Chapters are counted through all volumes
    if "chapters" in after:
        before_chapters = before.get("chapters") or 0

        if after["chapters"] < before_chapters:
            before_chapters = 0

        progress["chapters"] = after["chapters"] - before_chapters

    return progress


def estimate_minutes(content_type, content, progress):
    if content_type == "anime":
        return progress["episodes"] * (content.duration or 0)

    if progress["chapters"]:
        return progress["chapters"] * CHAPTER_MINUTES[content_type]

    return progress["volumes"] * VOLUME_MINUTES[content_type]
