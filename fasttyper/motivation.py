import json
import os
import pathlib
from datetime import date, datetime, timedelta

from .weakspots import PENALTY

SPARK_CHARS = "▁▂▃▄▅▆▇█"

PROGRESS_DEFAULTS = {"xp": 0, "achievements": {}, "daily": {}}

LEVEL_TITLES = [
    "turtle",
    "walker",
    "jogger",
    "runner",
    "sprinter",
    "hare",
    "cheetah",
    "falcon",
    "comet",
    "meteor",
    "lightning",
    "rocket",
    "jet",
    "sonic",
    "warp speed",
]

MILESTONES = tuple(range(40, 210, 10))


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


def xp_gain(wpm, accuracy, seconds):
    if seconds <= 0:
        return 0
    return max(1, int(wpm * (accuracy / 100) ** 2 * (seconds / 60) * 10))


def level_for(xp):
    thresholds = [0, 500, 1500, 3000, 5000, 8000, 12000, 17000, 23000, 30000, 40000, 55000, 75000, 100000, 150000]
    level = 1
    for index, threshold in enumerate(thresholds):
        if xp >= threshold:
            level = index + 1
    title = LEVEL_TITLES[min(level - 1, len(LEVEL_TITLES) - 1)]
    return level, title


def progress_path(config):
    return config.get("progress_datafile")


def load_progress(path):
    try:
        with open(os.path.expanduser(path)) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return dict(PROGRESS_DEFAULTS)

    if not isinstance(data, dict):
        return dict(PROGRESS_DEFAULTS)

    merged = dict(PROGRESS_DEFAULTS)
    merged.update({key: value for key, value in data.items() if isinstance(value, (dict, int, float))})
    return merged


def save_progress(path, progress):
    target = os.path.expanduser(path)
    pathlib.Path(target).parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w") as f:
        json.dump(progress, f, indent=2, sort_keys=True)
        f.write("\n")


def add_xp(progress, gain):
    progress["xp"] = int(progress.get("xp", 0)) + int(gain)
    return progress


def record_daily(progress, day, wpm, accuracy):
    daily = progress.setdefault("daily", {})
    key = day.isoformat()
    previous = daily.get(key)
    entry = {"wpm": round(wpm, 2), "acc": round(accuracy, 2)}
    if previous is None or entry["wpm"] > previous.get("wpm", 0):
        daily[key] = entry
    return daily[key]


def official_rows(rows, language=None):
    from .highscores import categorize, row_category_key

    official = []

    for row in rows:
        key = row_category_key(row)
        if key and categorize(key, language) in ("time", "words"):
            try:
                official.append((row.get("start_dtime") or "", float(row.get("wpm") or 0)))
            except ValueError:
                continue

    return official


def milestones(rows, thresholds=MILESTONES):
    reached = {}

    for start_dtime, wpm in official_rows(rows):
        for threshold in thresholds:
            if wpm >= threshold and threshold not in reached:
                reached[threshold] = (start_dtime or "")[:10]

    result = []
    for threshold in thresholds:
        result.append((threshold, reached.get(threshold)))
    return result


def current_streak(days, today=None):
    today = today or date.today()
    streak = 0
    day = today

    if str(day) not in days:
        day = today - timedelta(days=1)

    while str(day) in days:
        streak += 1
        day = day - timedelta(days=1)

    return streak


def weekly_report(rows, today=None):
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    prev_monday = monday - timedelta(days=7)

    buckets = {"this": [], "prev": []}

    for row in rows:
        raw = row.get("start_dtime") or ""
        try:
            day = date.fromisoformat(raw[:10])
        except ValueError:
            continue
        try:
            wpm = float(row.get("wpm") or 0)
        except ValueError:
            continue
        seconds = float(row.get("total_seconds") or 0)

        if monday <= day <= today:
            buckets["this"].append((wpm, seconds))
        elif prev_monday <= day < monday:
            buckets["prev"].append((wpm, seconds))

    def summarize(entries):
        if not entries:
            return (0, 0.0, 0.0)
        wpms = [wpm for wpm, _ in entries]
        return (
            len(entries),
            sum(seconds for _, seconds in entries),
            sum(wpms) / len(wpms),
        )

    tests, seconds, avg = summarize(buckets["this"])
    prev_tests, prev_seconds, prev_avg = summarize(buckets["prev"])

    return {
        "tests": tests,
        "seconds": seconds,
        "avg": avg,
        "prev_tests": prev_tests,
        "prev_seconds": prev_seconds,
        "prev_avg": prev_avg,
        "delta": avg - prev_avg if prev_avg else 0.0,
    }


KEYBOARD_ROWS = {
    "qwerty": ("qwertyuiop", "asdfghjkl", "zxcvbnm"),
    "azerty": ("azertyuiop", "qsdfghjklm", "wxcvbn,"),
    "qwertz": ("qwertzuiop", "asdfghjkl", "yxcvbnm"),
    "colemak": ("qwfpgjluy", "arstdhneio", "zxcvbkm"),
    "dvorak": ("',.pyfgcrl", "aoeuidhtns", "qjkxbmwvz"),
}
KEYBOARD_LAYOUTS = tuple(KEYBOARD_ROWS)

LEVEL_CODES = ("236", "22", "28", "34", "46")


def letter_scores(weakspots_data, min_samples=1):
    scores = {}

    for letter, entry in weakspots_data.items():
        samples = entry.get("samples", 0)
        if samples < min_samples:
            continue
        scores[letter] = entry.get("seconds", 0.0) / samples + PENALTY * entry.get(
            "errors", 0.0
        ) / samples

    return scores


def keyboard_heatmap(weakspots_data, layout="qwerty", color=False):
    rows = KEYBOARD_ROWS.get(layout) or KEYBOARD_ROWS["qwerty"]
    scores = letter_scores(weakspots_data)

    if not scores:
        return None

    ordered = sorted(scores.values())
    thresholds = (
        [ordered[int(len(ordered) * q)] for q in (0.25, 0.5, 0.75)]
        if len(ordered) >= 4
        else []
    )

    def level(letter):
        if letter not in scores:
            return None
        for index, threshold in enumerate(thresholds):
            if scores[letter] <= threshold:
                return index
        return 3

    lines = []
    for indent, row in enumerate(rows):
        cells = []
        for letter in row:
            letter_level = level(letter)
            if letter_level is None:
                cells.append(f" {letter} ")
            elif color:
                cells.append(
                    f"\033[48;5;{LEVEL_CODES[letter_level + 1]}m {letter} \033[0m"
                )
            else:
                cells.append(f"[{letter}]")
        lines.append(" " * indent + "  ".join(cells))

    return "\n".join(lines)


def near_miss_text(highscore, current_wpm, threshold=2.0):
    if not highscore or highscore.get("failed") or highscore.get("beaten"):
        return None

    previous = highscore.get("previous")
    if not previous:
        return None

    gap = previous.get("wpm", 0) - current_wpm
    if 0 < gap <= threshold:
        return f"{gap:.1f} wpm from your record!"

    return None


ACHIEVEMENTS = []


def achievement(id, name, family, description, check):
    ACHIEVEMENTS.append(
        {
            "id": id,
            "name": name,
            "family": family,
            "description": description,
            "check": check,
        }
    )


achievement("speed_40", "Warm-up", "speed", "reach 40 wpm in an official test", lambda ctx: ctx["official_best"] >= 40)
achievement("speed_60", "Steady", "speed", "reach 60 wpm in an official test", lambda ctx: ctx["official_best"] >= 60)
achievement("speed_80", "Quick", "speed", "reach 80 wpm in an official test", lambda ctx: ctx["official_best"] >= 80)
achievement("speed_100", "Century", "speed", "reach 100 wpm in an official test", lambda ctx: ctx["official_best"] >= 100)
achievement("speed_120", "Velocity", "speed", "reach 120 wpm in an official test", lambda ctx: ctx["official_best"] >= 120)
achievement("speed_150", "Blistering", "speed", "reach 150 wpm in an official test", lambda ctx: ctx["official_best"] >= 150)
achievement("speed_200", "Inhuman", "speed", "reach 200 wpm in an official test", lambda ctx: ctx["official_best"] >= 200)
achievement("acc_100", "Flawless", "accuracy", "100% accuracy on an official test of 25+ words", lambda ctx: ctx["perfect_25"])
achievement("acc_98_60", "Sharpshooter", "accuracy", "98%+ accuracy on a 60s timed test", lambda ctx: ctx["sharp_60"])
achievement("cons_90", "Metronome", "accuracy", "90%+ consistency on a 15s+ test", lambda ctx: ctx["record"]["consistency"] >= 90 and ctx["record"]["total_seconds"] >= 15)
achievement("tests_100", "Centurion", "volume", "finish 100 tests", lambda ctx: ctx["totals"]["tests"] >= 100)
achievement("tests_1000", "Obsessed", "volume", "finish 1000 tests", lambda ctx: ctx["totals"]["tests"] >= 1000)
achievement("time_10h", "Ten hour hands", "volume", "type for 10 hours in total", lambda ctx: ctx["totals"]["seconds"] >= 36000)
achievement("time_50h", "Veteran", "volume", "type for 50 hours in total", lambda ctx: ctx["totals"]["seconds"] >= 180000)
achievement("chars_100k", "Marathonist", "volume", "type 100,000 characters in total", lambda ctx: ctx["totals"]["chars"] >= 100000)
achievement("streak_3", "Habit", "streaks", "type 3 days in a row", lambda ctx: ctx["streak"] >= 3)
achievement("streak_7", "Weekly", "streaks", "type 7 days in a row", lambda ctx: ctx["streak"] >= 7)
achievement("streak_30", "Iron will", "streaks", "type 30 days in a row", lambda ctx: ctx["streak"] >= 30)
achievement("expert_pass", "Expert", "difficulty", "pass an expert test", lambda ctx: ctx["flags"]["expert"] and not ctx["failed"])
achievement("master_pass", "Master", "difficulty", "pass a master test", lambda ctx: ctx["flags"]["master"] and not ctx["failed"])
achievement("master_100", "Grandmaster", "difficulty", "pass a master test at 100+ wpm", lambda ctx: ctx["flags"]["master"] and not ctx["failed"] and ctx["record"]["wpm"] >= 100)
achievement("nospace_80", "Autopilot", "funboxes", "80+ wpm in a nospace test", lambda ctx: ctx["flags"]["nospace"] and not ctx["failed"] and ctx["record"]["wpm"] >= 80)
achievement("blind_100", "Blind faith", "funboxes", "a perfect blind test", lambda ctx: ctx["flags"]["blind"] and not ctx["failed"] and ctx["record"]["accuracy"] >= 100 and ctx["record"]["total_words"] >= 10)
achievement("quote_thicc", "Bookworm", "quotes", "finish a thicc quote", lambda ctx: ctx["flags"]["quote_length"] == "thicc" and not ctx["failed"])
achievement("quote_10", "Well read", "quotes", "finish 10 quotes", lambda ctx: ctx["quote_count"] >= 10)
achievement("zen_500", "Flow", "zen", "write 500+ characters in one zen test", lambda ctx: ctx["flags"]["zen"] and ctx["record"]["total_chars"] >= 500)
achievement("clean_10", "Perfectionist", "accuracy", "10 tests in a row at 100% accuracy", lambda ctx: len(ctx["last_accs"]) >= 10 and all(acc >= 100 for acc in ctx["last_accs"][-10:]))
achievement("daily_7", "Dedicated", "challenges", "complete 7 daily challenges", lambda ctx: ctx["daily_count"] >= 7)
achievement("daily_1", "Fresh start", "challenges", "complete your first daily challenge", lambda ctx: ctx["daily_count"] >= 1)


FAMILIES = ("speed", "accuracy", "streaks", "volume", "difficulty", "funboxes", "quotes", "zen", "challenges")


def evaluate_achievements(progress, ctx):
    unlocked = progress.setdefault("achievements", {})
    fresh = []

    for spec in ACHIEVEMENTS:
        if spec["id"] in unlocked:
            continue
        try:
            if spec["check"](ctx):
                unlocked[spec["id"]] = datetime.now().isoformat(timespec="seconds")
                fresh.append(spec)
        except (KeyError, TypeError, ValueError):
            continue

    return fresh


def summarize_motivation(config, stats, highscore, failure, zen, rows=None):
    """Compute everything the summary screen needs after a finished test."""
    from .highscores import category_key, official_best, load_highscores
    from .report import load_rows

    path = progress_path(config)
    progress = load_progress(path)
    record = stats.produce_record(for_csv=True)
    flags = {
        "expert": bool(getattr(stats.runtime_config, "expert", False)),
        "master": bool(getattr(stats.runtime_config, "master", False)),
        "nospace": bool(getattr(stats.runtime_config, "nospace", False)),
        "blind": bool(config.get("blind_mode")),
        "quote_length": getattr(stats.runtime_config, "quote_length", None),
        "zen": zen,
        "read_ahead": getattr(stats.runtime_config, "read_ahead", None),
    }

    rows = rows if rows is not None else load_rows(config.get("summary_datafile"))
    highscores = load_highscores(config.get("highscores_datafile"))
    language = config.get("language")
    official = official_best(highscores, language)
    official_best_wpm = float(official[1]["wpm"]) if official else 0.0

    days = {}
    for row in rows:
        raw = (row.get("start_dtime") or "")[:10]
        if raw:
            days[raw] = True

    key = category_key(config, stats.runtime_config)
    from .highscores import categorize

    perfect_25 = (
        not failure
        and categorize(key, language) in ("time", "words")
        and record["accuracy"] >= 100
        and record["total_words"] >= 25
    )
    sharp_60 = (
        not failure
        and record["accuracy"] >= 98
        and stats.runtime_config.mode == "time"
        and (stats.runtime_config.time or 0) >= 60
    )

    totals = {"tests": len(rows), "seconds": 0.0, "chars": 0}
    for row in rows:
        try:
            totals["seconds"] += float(row.get("total_seconds") or 0)
            totals["chars"] += int(float(row.get("total_chars") or 0))
        except ValueError:
            continue

    quote_count = sum(1 for row in rows if row.get("mode") == "quote")
    last_accs = []
    for row in rows[-10:]:
        try:
            last_accs.append(float(row.get("accuracy") or 0))
        except ValueError:
            continue

    gain = 0
    if not failure:
        gain = xp_gain(record["wpm"], record["accuracy"], record["total_seconds"])
        add_xp(progress, gain)
        if stats.runtime_config.mode == "daily":
            record_daily(progress, date.today(), record["wpm"], record["accuracy"])

    ctx = {
        "record": record,
        "flags": flags,
        "failed": bool(failure),
        "official_best": official_best_wpm,
        "totals": totals,
        "streak": current_streak(days),
        "last_accs": last_accs,
        "quote_count": quote_count,
        "daily_count": len(progress.get("daily", {})),
    }

    fresh = []
    if not failure:
        fresh = evaluate_achievements(progress, ctx)

    save_progress(path, progress)

    level, title = level_for(progress["xp"])
    return {
        "xp_gain": gain,
        "level": level,
        "level_title": title,
        "xp_total": progress["xp"],
        "new_achievements": fresh,
        "near_miss": near_miss_text(highscore, record["wpm"]) if not failure else None,
        "celebrate": bool(highscore and highscore.get("beaten") and not failure),
    }


def render_achievements(progress, color=True):
    unlocked = progress.get("achievements", {})
    lines = []

    for family in FAMILIES:
        specs = [spec for spec in ACHIEVEMENTS if spec["family"] == family]
        if not specs:
            continue
        lines.append(f"\033[1m{family}\033[0m" if color else family)
        for spec in specs:
            stamp = unlocked.get(spec["id"])
            if stamp:
                day = (stamp or "")[:10]
                line = f"  ✓ {spec['name']} — {spec['description']}"
                line = f"  \033[38;5;82m✓\033[0m \033[1m{spec['name']}\033[0m — {spec['description']} \033[90m{day}\033[0m" if color else f"  ✓ {spec['name']} — {spec['description']} ({day})"
            else:
                line = f"  ✗ {spec['name']} — {spec['description']}"
                if color:
                    line = f"  \033[90m✗ {spec['name']} — {spec['description']}\033[0m"
            lines.append(line)
        lines.append("")

    level, title = level_for(progress.get("xp", 0))
    header = f"level {level} · {title} · {progress.get('xp', 0)} xp"
    return "\n".join([header, ""] + lines[:-1])
