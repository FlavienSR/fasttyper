import csv
import os
import sys
from datetime import date, datetime, timedelta

from .highscores import official_best, row_category_key
from .motivation import sparkline  # noqa: F401  (re-exported)
from . import motivation
from . import weakspots

LEVEL_CHARS = "·░▒▓█"
LEVEL_CODES = ("236", "22", "28", "34", "46")
WEEKDAY_LABELS = ("Mon", "", "Wed", "", "Fri", "", "")


def _dim(text, color):
    return f"\033[90m{text}\033[0m" if color else text


def _bold(text, color):
    return f"\033[1m{text}\033[0m" if color else text


def _green(text, color):
    return f"\033[38;5;82m{text}\033[0m" if color else text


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


def build_stats_pages(
    datafile,
    today=None,
    color=None,
    highscores=None,
    language=None,
    progress_path=None,
    weakspots_path=None,
    keyboard_layout="qwerty",
):
    """Returns a list of (title, lines) stat pages, or [] when no data."""
    if color is None:
        color = sys.stdout.isatty()

    rows = load_rows(datafile)
    if not rows:
        return []

    days = activity_by_day(rows)
    total_seconds = sum(seconds for _, seconds in days.values())
    wpms = [float(row["wpm"]) for row in rows]
    official = official_best(highscores or {}, language)
    recent = wpms[-10:]
    today = today or date.today()

    if official:
        best_part = (
            f"{_dim('best wpm:', color)} {_green(f'{float(official[1]['wpm']):.1f}', color)} "
            f"{_dim(f'({official[0]})', color)}"
        )
    else:
        best_part = f"{_dim('best wpm:', color)} {_dim('-- (no official highscore yet)', color)}"

    overview = [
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
        *render_heatmap(days, today, color).splitlines(),
    ]

    streak = motivation.current_streak(days, today)
    if streak:
        at_risk = "" if str(today) in days else _dim(" — type today to keep it!", color)
        overview.append("")
        overview.append(
            f"{_dim('streak:', color)} {_bold(f'{streak} day' + ('s' if streak > 1 else ''), color)} 🔥 "
            f"{_dim(f'(best {longest_streak(days)})', color)}{at_risk}"
        )

    pages = [("overview", overview)]

    progression = _progression_lines(
        rows, today, color, progress_path
    )
    if progression:
        pages.append(("progression", progression))

    if weakspots_path:
        board = motivation.keyboard_heatmap(
            weakspots.load(weakspots_path), keyboard_layout, color
        )
        if board:
            pages.append(
                (
                    "keyboard",
                    [
                        _dim("weakest keys (slow / error-prone):", color),
                        "",
                        *board.splitlines(),
                    ],
                )
            )

    return pages


def render_stats(
    datafile,
    today=None,
    color=None,
    highscores=None,
    language=None,
    progress_path=None,
    weakspots_path=None,
    keyboard_layout="qwerty",
):
    pages = build_stats_pages(
        datafile,
        today=today,
        color=color,
        highscores=highscores,
        language=language,
        progress_path=progress_path,
        weakspots_path=weakspots_path,
        keyboard_layout=keyboard_layout,
    )

    if not pages:
        return "no tests recorded yet"

    return "\n".join(
        "\n".join(lines) for _, lines in pages
    )


def run_stats_browser(pages, color=True):
    import shutil

    from .tui import DOWN, ESC, LEFT, RIGHT, UP, print_frame, read_key

    selected = 0
    last_height = 0

    try:
        while True:
            lines = ["  " + _bold("~ FastTyper stats ~", True), ""]

            tabs = []
            for index, (name, _) in enumerate(pages):
                if index == selected:
                    tabs.append(f"\033[1;32m❯ {name}\033[0m")
                else:
                    tabs.append(_dim(name, True))
            lines.append("  " + "   ".join(tabs))
            lines.append("")
            lines.extend(pages[selected][1])
            lines.append("")
            lines.append(_dim("  ←→ section   Esc quit", True))

            term_rows = shutil.get_terminal_size().lines
            if len(lines) > term_rows - 1:
                keep = term_rows - len(lines) + 1
                lines = lines[: len(lines) - len(pages[selected][1]) + max(keep, 3)]

            last_height = print_frame(lines, last_height)

            key = read_key()
            if key in (ESC, "q"):
                return
            elif key in (RIGHT, DOWN):
                selected = (selected + 1) % len(pages)
            elif key in (LEFT, UP):
                selected = (selected - 1) % len(pages)
            elif key in ("1", "2", "3", "4", "5") and int(key) <= len(pages):
                selected = int(key) - 1
    except KeyboardInterrupt:
        pass


def _progression_lines(rows, today, color, progress_path):
    plain_lines = []

    weekly = motivation.weekly_report(rows, today)
    if weekly["tests"] or weekly["prev_tests"]:
        if weekly["prev_tests"] and weekly["prev_avg"]:
            delta = weekly["delta"]
            arrow = "↑" if delta >= 0 else "↓"
            prev_part = (
                f"   {_dim('vs last week:', color)} "
                f"{_bold(f'{delta:+.1f} {arrow}', color)}"
            )
        else:
            prev_part = ""
        avg = weekly["avg"]
        plain_lines.append(
            f"{_dim('this week:', color)} {_bold(weekly['tests'], color)} tests · "
            f"{_bold(human_duration(weekly['seconds']), color)} · "
            f"{_dim('avg', color)} {_bold(f'{avg:.1f} wpm', color)}{prev_part}"
        )

    mstones = motivation.milestones(rows)
    reached = []
    for threshold, day in mstones:
        if not day:
            continue
        try:
            short = datetime.strptime(day, "%Y-%m-%d").strftime("%d/%m")
        except ValueError:
            short = day
        reached.append(f"{_green(str(threshold), color)} {_dim(short, color)}")
    if reached:
        next_milestone = next((threshold for threshold, day in mstones if not day), None)
        line = (
            f"{_dim('milestones (wpm):', color)} "
            + _dim(" · ", color).join(reached[-4:])
        )
        if next_milestone:
            line += f"   {_dim(f'next {next_milestone}', color)}"
        plain_lines.append(line)

    official_wpms = [wpm for _, wpm in motivation.official_rows(rows)]
    if len(official_wpms) >= 2:
        window = official_wpms[-50:]
        delta = window[-1] - window[0]
        plain_lines.append(
            f"{_dim('progress:', color)} {_bold(f'{delta:+.1f} wpm', color)} "
            f"{_bold(sparkline(window, limit=50), color)} "
            f"{_dim(f'(last {len(window)} official tests)', color)}"
        )

    if progress_path:
        progress = motivation.load_progress(progress_path)
        level, title = motivation.level_for(progress.get("xp", 0))
        entry = progress.get("daily", {}).get(str(today))
        if entry:
            daily_line = f"daily challenge: {_green('done', color)} — {entry['wpm']:.1f} wpm"
        else:
            daily_line = f"daily challenge: {_dim('not done yet', color)} (fasttyper -d)"
        xp_total = progress.get("xp", 0)
        plain_lines.append(
            f"{_dim('level:', color)} {_bold(f'{level} · {title}', color)} "
            f"{_dim(f'({xp_total} xp)', color)}   {daily_line}"
        )

    return plain_lines
