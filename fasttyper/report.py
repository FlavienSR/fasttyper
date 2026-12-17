import csv
import os
import sys
from datetime import date, datetime, timedelta

from .highscores import official_best, row_category_key

SPARK_CHARS = "▁▂▃▄▅▆▇█"
LEVEL_CHARS = "·░▒▓█"
LEVEL_CODES = ("236", "22", "28", "34", "46")
WEEKDAY_LABELS = ("Mon", "", "Wed", "", "Fri", "", "")


def _dim(text, color):
    return f"\033[90m{text}\033[0m" if color else text


def _bold(text, color):
    return f"\033[1m{text}\033[0m" if color else text


def _green(text, color):
    return f"\033[38;5;82m{text}\033[0m" if color else text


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


def trends_from_datafile(datafile):
    trends = {}

    for row in load_rows(datafile):
        key = row_category_key(row)
        if not key:
            continue
        try:
            wpm = float(row.get("wpm") or 0)
        except ValueError:
            continue
        trends.setdefault(key, []).append(wpm)

    return trends


def activity_by_day(rows):
    days = {}
    for row in rows:
        day = row["start_dtime"][:10]
        count, seconds = days.get(day, (0, 0.0))
        days[day] = (count + 1, seconds + float(row.get("total_seconds") or 0))
    return days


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


def render_heatmap(days, today=None, color=False):
    today = today or date.today()
    grid_start = today - timedelta(days=today.weekday() + 52 * 7)
    columns = 53
    total_days = columns * 7

    counts = []
    for offset in range(total_days):
        day = grid_start + timedelta(days=offset)
        counts.append((day, days.get(str(day), (0, 0.0))[0]))

    nonzero = sorted(count for _, count in counts if count)
    thresholds = (
        [nonzero[int(len(nonzero) * q)] for q in (0.25, 0.5, 0.75)]
        if nonzero
        else []
    )

    def level(count):
        if not count:
            return 0
        for index, threshold in enumerate(thresholds):
            if count <= threshold:
                return index + 1
        return 4

    def cell(count):
        if color:
            return f"\033[48;5;{LEVEL_CODES[level(count)]}m \033[0m"
        return LEVEL_CHARS[level(count)]

    label_chars = [" "] * columns
    previous_month = None
    for column in range(columns):
        day = grid_start + timedelta(days=column * 7)
        if day.month != previous_month:
            label = day.strftime("%b")
            for offset, char in enumerate(label):
                if column + offset < columns:
                    label_chars[column + offset] = char
            previous_month = day.month

    lines = ["    " + "".join(label_chars).rstrip()]
    for weekday in range(7):
        prefix = f"{WEEKDAY_LABELS[weekday]:>3} "
        row = "".join(cell(count) for _, count in counts[weekday::7])
        lines.append(prefix + row)

    if color:
        legend_cells = "".join(
            f"\033[48;5;{LEVEL_CODES[index]}m \033[0m" for index in range(5)
        )
    else:
        legend_cells = LEVEL_CHARS
    lines.append("    less " + legend_cells + " more")

    return "\n".join(lines)


def render_stats(datafile, today=None, color=None, highscores=None, language=None):
    if color is None:
        color = sys.stdout.isatty()

    rows = load_rows(datafile)
    if not rows:
        return "no tests recorded yet"

    days = activity_by_day(rows)
    total_seconds = sum(seconds for _, seconds in days.values())
    wpms = [float(row["wpm"]) for row in rows]
    official = official_best(highscores or {}, language)
    recent = wpms[-10:]

    if official:
        best_part = (
            f"{_dim('best wpm:', color)} {_green(f'{float(official[1]['wpm']):.1f}', color)} "
            f"{_dim(f'({official[0]})', color)}"
        )
    else:
        best_part = f"{_dim('best wpm:', color)} {_dim('-- (no official highscore yet)', color)}"

    lines = [
        (
            f"{_dim('tests:', color)} {_bold(len(rows), color)}   "
            f"{_dim('time typed:', color)} {_bold(human_duration(total_seconds), color)}   "
            f"{_dim('days active:', color)} {_bold(len(days), color)}   "
            f"{_dim('longest streak:', color)} {_bold(f'{longest_streak(days)} days', color)}"
        ),
        (
            f"{best_part}   "
            f"{_dim('avg wpm:', color)} {_bold(f'{sum(wpms) / len(wpms):.1f}', color)}   "
            f"{_dim(f'last {len(recent)}:', color)} {_bold(f'{sum(recent) / len(recent):.1f}', color)}"
        ),
        "",
        render_heatmap(days, today, color),
    ]
    return "\n".join(lines)
