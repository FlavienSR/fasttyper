import csv
import os
from datetime import date, datetime, timedelta

SPARK_CHARS = "▁▂▃▄▅▆▇█"
LEVEL_CHARS = "·░▒▓█"


def sparkline(values, limit=40):
    if not values:
        return "n/a"

    values = values[-limit:]
    lowest, highest = min(values), max(values)
    span = highest - lowest

    if span == 0:
        return SPARK_CHARS[3] * len(values)

    return "".join(
        SPARK_CHARS[int((value - lowest) / span * (len(SPARK_CHARS) - 1))]
        for value in values
    )


def format_worst_words(entries):
    if not entries:
        return "n/a"

    return ", ".join(
        f"{word}{'✗' if not correct else ''} {duration:.1f}s"
        for word, duration, correct in entries
    )


def category_label(record):
    scope = record.get("time") if record.get("mode") == "time" else record.get("words")
    return f"{record.get('mode')} {scope} {record.get('language')}"


def human_duration(seconds):
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def render_session(records):
    if not records:
        return ""

    count = len(records)
    total = sum(float(record["total_seconds"]) for record in records)
    best = max(records, key=lambda record: float(record["wpm"]))

    return (
        f"session: {count} tests in {human_duration(total)} | "
        f"avg wpm {sum(float(record['wpm']) for record in records) / count:.1f} | "
        f"best {float(best['wpm']):.1f} ({category_label(best)})"
    )


def load_rows(datafile):
    datafile = os.path.expanduser(datafile)
    if not os.path.isfile(datafile):
        return []

    with open(datafile) as f:
        return [row for row in csv.DictReader(f) if row.get("start_dtime")]


def activity_by_day(rows):
    days = {}
    for row in rows:
        day = row["start_dtime"][:10]
        count, seconds = days.get(day, (0, 0.0))
        days[day] = (count + 1, seconds + float(row.get("total_seconds") or 0))
    return days


def render_heatmap(days, today=None):
    today = today or date.today()
    grid_start = today - timedelta(days=today.weekday() + 52 * 7)

    counts = [
        days.get(str(grid_start + timedelta(days=offset)), (0, 0.0))[0]
        for offset in range(52 * 7 + today.weekday() + 1)
    ]
    nonzero = [count for count in counts if count]
    sorted_nonzero = sorted(nonzero)
    thresholds = (
        [sorted_nonzero[int(len(sorted_nonzero) * q)] for q in (0.25, 0.5, 0.75)]
        if nonzero
        else []
    )

    def level(count):
        if not count:
            return LEVEL_CHARS[0]
        for index, threshold in enumerate(thresholds):
            if count <= threshold:
                return LEVEL_CHARS[index + 1]
        return LEVEL_CHARS[4]

    lines = []
    for weekday in range(7):
        line = ""
        for offset in range(weekday, len(counts), 7):
            line += level(counts[offset])
        lines.append(line)

    lines.append("less " + " ".join(LEVEL_CHARS) + " more")
    return "\n".join(lines)


def longest_streak(days):
    active = sorted(date.fromisoformat(day) for day in days)
    best = 0
    streak = 0
    previous = None

    for day in active:
        streak = streak + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, streak)
        previous = day

    return best


def render_stats(datafile, today=None):
    rows = load_rows(datafile)
    if not rows:
        return "no tests recorded yet"

    days = activity_by_day(rows)
    total_seconds = sum(seconds for _, seconds in days.values())
    wpms = [float(row["wpm"]) for row in rows]
    best = max(rows, key=lambda row: float(row["wpm"]))
    recent = wpms[-10:]

    lines = [
        f"tests: {len(rows)}   time typed: {human_duration(total_seconds)}   "
        f"days active: {len(days)}   longest streak: {longest_streak(days)} days",
        f"best wpm: {float(best['wpm']):.1f} ({category_label(best)})   "
        f"avg wpm: {sum(wpms) / len(wpms):.1f}   "
        f"last {len(recent)}: {sum(recent) / len(recent):.1f}",
        "",
        render_heatmap(days, today),
    ]
    return "\n".join(lines)
