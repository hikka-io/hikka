from . import constants as summary_constants


# Episodes, volumes and chapters added by history entry
def find_progress(history_entry):
    before = history_entry.get("before", {})
    after = history_entry["after"]

    # Lower count is a correction unless rewatch or reread was counted
    restarted = any(
        (after.get(field) or 0) > (before.get(field) or 0)
        for field in ["rewatches", "rereads"]
    )

    progress = {field: 0 for field in summary_constants.PROGRESS_FIELDS}

    for field in summary_constants.PROGRESS_FIELDS:
        if field not in after:
            continue

        before_value = before.get(field) or 0
        after_value = after[field] or 0

        if after_value >= before_value:
            progress[field] = after_value - before_value

        elif restarted:
            progress[field] = after_value

    return progress


def estimate_minutes(content_type, title, progress):
    if content_type == "anime":
        return progress["episodes"] * (title["duration"] or 0)

    if progress["chapters"]:
        return (
            progress["chapters"]
            * summary_constants.CHAPTER_MINUTES[content_type]
        )

    return progress["volumes"] * summary_constants.VOLUME_MINUTES[content_type]
