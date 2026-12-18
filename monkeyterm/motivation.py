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
    gain = int(gain)
    progress["xp"] = int(progress.get("xp", 0)) + gain
    daily = progress.setdefault("xp_daily", {})
    today = str(date.today())
    daily[today] = daily.get(today, 0) + gain
    return progress


def daily_goal_status(progress, goal):
    if not goal or goal <= 0:
        return None
    earned = progress.get("xp_daily", {}).get(str(date.today()), 0)
    return earned, int(goal)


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


def achievement(id, name, family, description, check, xp):
    ACHIEVEMENTS.append(
        {
            "id": id,
            "name": name,
            "family": family,
            "description": description,
            "check": check,
            "xp": xp,
        }
    )


achievement("speed_20", "Kick-off", "speed", "reach 20 wpm on a standard test", lambda ctx: ctx["official_best"] >= 20, 25)
achievement("speed_40", "Warm-up", "speed", "reach 40 wpm on a standard test", lambda ctx: ctx["official_best"] >= 40, 50)
achievement("speed_60", "Steady", "speed", "reach 60 wpm on a standard test", lambda ctx: ctx["official_best"] >= 60, 100)
achievement("speed_80", "Quick", "speed", "reach 80 wpm on a standard test", lambda ctx: ctx["official_best"] >= 80, 150)
achievement("speed_100", "Century", "speed", "reach 100 wpm on a standard test", lambda ctx: ctx["official_best"] >= 100, 250)
achievement("speed_120", "Velocity", "speed", "reach 120 wpm on a standard test", lambda ctx: ctx["official_best"] >= 120, 400)
achievement("speed_150", "Blistering", "speed", "reach 150 wpm on a standard test", lambda ctx: ctx["official_best"] >= 150, 750)
achievement("speed_180", "Supersonic", "speed", "reach 180 wpm on a standard test", lambda ctx: ctx["official_best"] >= 180, 1200)
achievement("speed_200", "Inhuman", "speed", "reach 200 wpm on a standard test", lambda ctx: ctx["official_best"] >= 200, 2000)
achievement("speed_250", "Unbound", "speed", "reach 250 wpm on a standard test", lambda ctx: ctx["official_best"] >= 250, 5000)
achievement("timed_60_100", "Marathoner", "speed", "100+ wpm over a full 60 second timed test", lambda ctx: not ctx["failed"] and ctx["flags"]["time"] >= 60 and ctx["record"]["wpm"] >= 100, 500)
achievement("words_50_120", "Sprinter", "speed", "120+ wpm on a 50 words test", lambda ctx: not ctx["failed"] and ctx["flags"]["words"] >= 50 and ctx["record"]["wpm"] >= 120, 400)
achievement("acc_100", "Flawless", "accuracy", "100% accuracy on a standard test of 25 words or more", lambda ctx: ctx["perfect_25"], 300)
achievement("acc_98_60", "Sharpshooter", "accuracy", "98%+ accuracy on a 60 second timed test", lambda ctx: ctx["sharp_60"], 250)
achievement("acc_99_25", "Sniper", "accuracy", "99%+ accuracy on a 25+ words test", lambda ctx: not ctx["failed"] and ctx["record"]["accuracy"] >= 99 and ctx["record"]["total_words"] >= 25, 150)
achievement("acc_100_60", "Ice veins", "accuracy", "100% accuracy on a 60 second timed test", lambda ctx: not ctx["failed"] and ctx["flags"]["time"] >= 60 and ctx["record"]["accuracy"] >= 100, 500)
achievement("cons_70", "Metronome", "accuracy", "70%+ consistency on a 15 second or longer test", lambda ctx: ctx["record"]["consistency"] >= 70 and ctx["record"]["total_seconds"] >= 15, 75)
achievement("cons_80", "Clockwork", "accuracy", "80%+ consistency on a 30 second or longer test", lambda ctx: ctx["record"]["consistency"] >= 80 and ctx["record"]["total_seconds"] >= 30, 200)
achievement("cons_90", "Swiss watch", "accuracy", "90%+ consistency on a 30 second or longer test", lambda ctx: ctx["record"]["consistency"] >= 90 and ctx["record"]["total_seconds"] >= 30, 600)
achievement("clean_10", "Perfectionist", "accuracy", "10 finished tests in a row at 100% accuracy", lambda ctx: len(ctx["last_accs"]) >= 10 and all(acc >= 100 for acc in ctx["last_accs"][-10:]), 400)
achievement("clean_25", "Machine", "accuracy", "25 finished tests in a row at 100% accuracy", lambda ctx: len(ctx["last_accs"]) >= 25 and all(acc >= 100 for acc in ctx["last_accs"][-25:]), 1500)
achievement("tests_1", "Hello world", "volume", "finish your first test", lambda ctx: ctx["totals"]["tests"] >= 1, 25)
achievement("tests_10", "Getting started", "volume", "finish 10 tests", lambda ctx: ctx["totals"]["tests"] >= 10, 50)
achievement("tests_100", "Centurion", "volume", "finish 100 tests", lambda ctx: ctx["totals"]["tests"] >= 100, 300)
achievement("tests_500", "Devoted", "volume", "finish 500 tests", lambda ctx: ctx["totals"]["tests"] >= 500, 1000)
achievement("tests_1000", "Obsessed", "volume", "finish 1000 tests", lambda ctx: ctx["totals"]["tests"] >= 1000, 3000)
achievement("time_1h", "Warm engine", "volume", "type for 1 hour in total", lambda ctx: ctx["totals"]["seconds"] >= 3600, 100)
achievement("time_10h", "Ten hour hands", "volume", "type for 10 hours in total", lambda ctx: ctx["totals"]["seconds"] >= 36000, 500)
achievement("time_50h", "Veteran", "volume", "type for 50 hours in total", lambda ctx: ctx["totals"]["seconds"] >= 180000, 2500)
achievement("chars_100k", "Marathonist", "volume", "type 100,000 characters in total", lambda ctx: ctx["totals"]["chars"] >= 100000, 400)
achievement("chars_1m", "Millionaire", "volume", "type 1,000,000 characters in total", lambda ctx: ctx["totals"]["chars"] >= 1000000, 3000)
achievement("words_10k", "Word smith", "volume", "type 10,000 correct words in total", lambda ctx: ctx["totals"]["words"] >= 10000, 500)
achievement("streak_3", "Habit", "streaks", "type 3 days in a row", lambda ctx: ctx["streak"] >= 3, 50)
achievement("streak_7", "Weekly", "streaks", "type 7 days in a row", lambda ctx: ctx["streak"] >= 7, 150)
achievement("streak_14", "Fortnight", "streaks", "type 14 days in a row", lambda ctx: ctx["streak"] >= 14, 400)
achievement("streak_30", "Iron will", "streaks", "type 30 days in a row", lambda ctx: ctx["streak"] >= 30, 1200)
achievement("streak_100", "Unbreakable", "streaks", "type 100 days in a row", lambda ctx: ctx["streak"] >= 100, 5000)
achievement("pbs_1", "Record breaker", "pb", "beat one of your personal bests", lambda ctx: ctx["pbs"] >= 1, 50)
achievement("pbs_10", "Self improvement", "pb", "beat your personal bests 10 times", lambda ctx: ctx["pbs"] >= 10, 300)
achievement("pbs_50", "Restless", "pb", "beat your personal bests 50 times", lambda ctx: ctx["pbs"] >= 50, 1500)
achievement("expert_pass", "Expert", "difficulty", "pass an expert test", lambda ctx: ctx["flags"]["expert"] and not ctx["failed"], 200)
achievement("expert_100", "Fearless", "difficulty", "pass an expert test at 100+ wpm", lambda ctx: ctx["flags"]["expert"] and not ctx["failed"] and ctx["record"]["wpm"] >= 100, 400)
achievement("master_pass", "Master", "difficulty", "pass a master test", lambda ctx: ctx["flags"]["master"] and not ctx["failed"], 500)
achievement("master_100", "Grandmaster", "difficulty", "pass a master test at 100+ wpm", lambda ctx: ctx["flags"]["master"] and not ctx["failed"] and ctx["record"]["wpm"] >= 100, 1000)
achievement("master_120", "Untouchable", "difficulty", "pass a master test at 120+ wpm", lambda ctx: ctx["flags"]["master"] and not ctx["failed"] and ctx["record"]["wpm"] >= 120, 2000)
achievement("nospace_60", "Muscle memory", "funboxes", "60+ wpm in a nospace test", lambda ctx: ctx["flags"]["nospace"] and not ctx["failed"] and ctx["record"]["wpm"] >= 60, 150)
achievement("nospace_80", "Autopilot", "funboxes", "80+ wpm in a nospace test", lambda ctx: ctx["flags"]["nospace"] and not ctx["failed"] and ctx["record"]["wpm"] >= 80, 300)
achievement("blind_100", "Blind faith", "funboxes", "100% accuracy on a 10+ words blind test", lambda ctx: ctx["flags"]["blind"] and not ctx["failed"] and ctx["record"]["accuracy"] >= 100 and ctx["record"]["total_words"] >= 10, 300)
achievement("blind_80", "Trust", "funboxes", "80+ wpm in a blind test", lambda ctx: ctx["flags"]["blind"] and not ctx["failed"] and ctx["record"]["wpm"] >= 80, 150)
achievement("read_hard", "Third eye", "funboxes", "pass a test with hard read ahead", lambda ctx: ctx["flags"]["read_ahead"] == "hard" and not ctx["failed"], 250)
achievement("caps_60", "Caps warrior", "funboxes", "60+ wpm on a fully capitalized test", lambda ctx: ctx["flags"]["capitalization"] >= 100 and not ctx["failed"] and ctx["record"]["wpm"] >= 60, 200)
achievement("punct_60", "Grammarian", "funboxes", "60+ wpm with punctuation on", lambda ctx: ctx["flags"]["punctuation"] and not ctx["failed"] and ctx["record"]["wpm"] >= 60, 150)
achievement("punct_80", "Copy editor", "funboxes", "80+ wpm with punctuation on", lambda ctx: ctx["flags"]["punctuation"] and not ctx["failed"] and ctx["record"]["wpm"] >= 80, 300)
achievement("quote_1", "First page", "quotes", "finish your first quote", lambda ctx: ctx["quote_count"] >= 1, 50)
achievement("quote_10", "Well read", "quotes", "finish 10 quotes", lambda ctx: ctx["quote_count"] >= 10, 150)
achievement("quote_50", "Librarian", "quotes", "finish 50 quotes", lambda ctx: ctx["quote_count"] >= 50, 600)
achievement("quote_long_100", "Speed reader", "quotes", "100+ wpm on a long quote", lambda ctx: ctx["flags"]["quote_length"] == "long" and not ctx["failed"] and ctx["record"]["wpm"] >= 100, 400)
achievement("quote_thicc", "Bookworm", "quotes", "finish a thicc quote", lambda ctx: ctx["flags"]["quote_length"] == "thicc" and not ctx["failed"], 250)
achievement("zen_60", "Deep breath", "zen", "spend 60+ seconds in a single zen test", lambda ctx: ctx["flags"]["zen"] and ctx["record"]["total_seconds"] >= 60, 100)
achievement("zen_500", "Flow", "zen", "write 500+ characters in one zen test", lambda ctx: ctx["flags"]["zen"] and ctx["record"]["total_chars"] >= 500, 200)
achievement("zen_2000", "Transcendent", "zen", "write 2000+ characters in one zen test", lambda ctx: ctx["flags"]["zen"] and ctx["record"]["total_chars"] >= 2000, 800)
achievement("daily_1", "Fresh start", "challenges", "complete your first daily challenge", lambda ctx: ctx["daily_count"] >= 1, 50)
achievement("daily_7", "Dedicated", "challenges", "complete 7 daily challenges", lambda ctx: ctx["daily_count"] >= 7, 200)
achievement("daily_30", "Monthly", "challenges", "complete 30 daily challenges", lambda ctx: ctx["daily_count"] >= 30, 800)
achievement("daily_100", "Devotion", "challenges", "complete 100 daily challenges", lambda ctx: ctx["daily_count"] >= 100, 3000)
achievement("night_owl", "Night owl", "life", "finish a test between midnight and 5 am", lambda ctx: ctx["hour"] < 5, 100)
achievement("early_bird", "Early bird", "life", "finish a test before 7 am", lambda ctx: 5 <= ctx["hour"] < 7, 100)


FAMILIES = ("speed", "accuracy", "streaks", "pb", "volume", "difficulty", "funboxes", "quotes", "zen", "challenges", "life")


def evaluate_achievements(progress, ctx):
    unlocked = progress.setdefault("achievements", {})
    fresh = []

    for spec in ACHIEVEMENTS:
        if spec["id"] in unlocked:
            continue
        try:
            if spec["check"](ctx):
                unlocked[spec["id"]] = datetime.now().isoformat(timespec="seconds")
                add_xp(progress, spec["xp"])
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
    runtime = stats.runtime_config
    flags = {
        "expert": bool(getattr(runtime, "expert", False)),
        "master": bool(getattr(runtime, "master", False)),
        "nospace": bool(getattr(runtime, "nospace", False)),
        "blind": bool(config.get("blind_mode")),
        "quote_length": getattr(runtime, "quote_length", None),
        "zen": zen,
        "read_ahead": getattr(runtime, "read_ahead", None),
        "time": getattr(runtime, "time", None) or 0,
        "words": getattr(runtime, "words", None) or 0,
        "punctuation": bool(getattr(runtime, "random_punctuation", None)),
        "capitalization": getattr(runtime, "random_capitalization", None) or 0,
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

    totals = {"tests": len(rows), "seconds": 0.0, "chars": 0, "words": 0}
    for row in rows:
        try:
            totals["seconds"] += float(row.get("total_seconds") or 0)
            totals["chars"] += int(float(row.get("total_chars") or 0))
            totals["words"] += int(float(row.get("correct_words") or 0))
        except ValueError:
            continue

    quote_count = sum(1 for row in rows if row.get("mode") == "quote")
    last_accs = []
    for row in rows[-25:]:
        try:
            last_accs.append(float(row.get("accuracy") or 0))
        except ValueError:
            continue

    gain = 0
    if not failure:
        gain = xp_gain(record["wpm"], record["accuracy"], record["total_seconds"])
        add_xp(progress, gain)
        if runtime.mode == "daily":
            record_daily(progress, date.today(), record["wpm"], record["accuracy"])
        if highscore and highscore.get("beaten"):
            progress["pbs"] = progress.get("pbs", 0) + 1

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
        "pbs": progress.get("pbs", 0),
        "hour": datetime.now().hour,
        "perfect_25": perfect_25,
        "sharp_60": sharp_60,
    }

    fresh = []
    achievement_xp = 0
    if not failure:
        fresh = evaluate_achievements(progress, ctx)
        achievement_xp = sum(spec["xp"] for spec in fresh)

    save_progress(path, progress)

    level, title = level_for(progress["xp"])
    return {
        "xp_gain": gain,
        "achievement_xp": achievement_xp,
        "level": level,
        "level_title": title,
        "xp_total": progress["xp"],
        "new_achievements": fresh,
        "near_miss": near_miss_text(highscore, record["wpm"]) if not failure else None,
        "celebrate": bool(highscore and highscore.get("beaten") and not failure),
    }


def _achievement_line(spec, unlocked, color):
    reward = f"+{spec['xp']} xp"
    stamp = unlocked.get(spec["id"])
    if stamp:
        day = (stamp or "")[:10]
        if color:
            return (
                f"  \033[38;5;82m✓\033[0m \033[1m{spec['name']}\033[0m"
                f" — {spec['description']} \033[38;5;82m{reward}\033[0m"
                f" \033[90m{day}\033[0m"
            )
        return f"  ✓ {spec['name']} — {spec['description']} ({reward}, {day})"
    if color:
        return f"  \033[90m✗ {spec['name']} — {spec['description']} ({reward})\033[0m"
    return f"  ✗ {spec['name']} — {spec['description']} ({reward})"


def render_achievements(progress, color=True):
    unlocked = progress.get("achievements", {})
    lines = []

    for family in FAMILIES:
        specs = [spec for spec in ACHIEVEMENTS if spec["family"] == family]
        if not specs:
            continue
        lines.append(f"\033[1m{family}\033[0m" if color else family)
        for spec in specs:
            lines.append(_achievement_line(spec, unlocked, color))
        lines.append("")

    xp = progress.get("xp", 0)
    level, title = level_for(xp)
    header = (
        f"level {level} · {title} · {xp} xp · "
        f"{len(unlocked)}/{len(ACHIEVEMENTS)} achievements"
    )
    return "\n".join([header, ""] + lines[:-1])


def run_achievements(progress, color=True):
    """Interactive paginated achievement browser: one page per family."""
    from .tui import DOWN, ESC, LEFT, RIGHT, UP, print_frame, read_key

    unlocked = progress.get("achievements", {})
    families = [
        (family, [spec for spec in ACHIEVEMENTS if spec["family"] == family])
        for family in FAMILIES
    ]
    families = [(name, specs) for name, specs in families if specs]
    if not families:
        print("no achievements defined")
        return

    xp = progress.get("xp", 0)
    level, title = level_for(xp)
    header = (
        f"level {level} · {title} · {xp} xp · "
        f"{len(unlocked)}/{len(ACHIEVEMENTS)} achievements"
    )

    selected = 0
    last_height = 0

    try:
        while True:
            name, specs = families[selected]
            done = sum(1 for spec in specs if spec["id"] in unlocked)

            title_line = "  ~ Monkeyterm achievements ~"
            header_line = f"  {header}"
            tab_line = (
                f"  ❯ {name} ({done}/{len(specs)} unlocked)"
                f"   family {selected + 1}/{len(families)}"
            )
            footer = "  ←→ family   1-9 jump   Esc quit"
            if color:
                title_line = f"  \033[1m~ Monkeyterm achievements ~\033[0m"
                header_line = f"  \033[90m{header}\033[0m"
                tab_line = (
                    f"  \033[1;32m❯ {name}\033[0m"
                    f" \033[90m({done}/{len(specs)} unlocked)"
                    f"   family {selected + 1}/{len(families)}\033[0m"
                )
                footer = f"  \033[90m←→ family   1-9 jump   Esc quit\033[0m"

            lines = [title_line, header_line, "", tab_line, ""]
            for spec in specs:
                lines.append(_achievement_line(spec, unlocked, color))
            lines.append("")
            lines.append(footer)

            last_height = print_frame(lines, last_height)

            key = read_key()
            if key in (ESC, "q"):
                return
            elif key in (RIGHT, DOWN):
                selected = (selected + 1) % len(families)
            elif key in (LEFT, UP):
                selected = (selected - 1) % len(families)
            elif key.isdigit() and key != "0" and int(key) <= len(families):
                selected = int(key) - 1
    except KeyboardInterrupt:
        pass
