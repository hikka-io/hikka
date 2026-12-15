from .constants import MIN_BINGE_DAYS
from datetime import timedelta


# Runs of consecutive active Kyiv days
def find_binges(states):
    days = sorted({day for state in states for day in state["days"]})

    runs = []

    for day in days:
        if runs and runs[-1][-1] == day - timedelta(days=1):
            runs[-1].append(day)

        else:
            runs.append([day])

    return [
        {"start_date": run[0], "end_date": run[-1], "count": len(run)}
        for run in runs
        if len(run) >= MIN_BINGE_DAYS
    ]
