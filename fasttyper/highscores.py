import json
import os
import pathlib
from datetime import datetime


def _modifier(runtime_config, config, name):
    value = getattr(runtime_config, name, None)
    return config.get(name) if value is None else value


def category_key(config, runtime_config):
    mode = runtime_config.mode

    if mode == "time":
        key = f"time {int(runtime_config.time)}"
    elif mode == "words":
        key = f"words {runtime_config.words}"
    else:
        return "text"

    key = f"{key} {runtime_config.language}"

    for name, default in (
        ("random_capitalization", 0),
        ("random_punctuation", 0),
        ("sentence_mode", False),
    ):
        value = _modifier(runtime_config, config, name)
        if value != default:
            key += f" {name}={value}"

    if _modifier(runtime_config, config, "random_punctuation"):
        key += f" punctuation={_modifier(runtime_config, config, 'punctuation')}"
    if _modifier(runtime_config, config, "sentence_mode"):
        key += f" sentence_ending={_modifier(runtime_config, config, 'sentence_ending')}"

    return key


def load_highscores(path):
    path = os.path.expanduser(path)
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def update_highscore(config, stats):
    path = config.get("highscores_datafile")
    highscores = load_highscores(path)
    key = category_key(config, stats.runtime_config)

    current = {
        "wpm": round(stats.wpm, 2),
        "acc": round(stats.accuracy, 2),
        "raw_wpm": round(stats.raw_wpm, 2),
        "date": datetime.now().isoformat(timespec="seconds"),
    }

    previous = highscores.get(key)
    beaten = previous is None or current["wpm"] > previous.get("wpm", 0)

    if beaten:
        highscores[key] = current
        target = os.path.expanduser(path)
        pathlib.Path(target).parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w") as f:
            json.dump(highscores, f, indent=2, sort_keys=True)

    return {"key": key, "beaten": beaten, "previous": previous, "current": current}


def highscore_text(result):
    if result is None:
        return ""

    current = result["current"]

    if result["beaten"]:
        text = f"new highscore! {current['wpm']:.1f} wpm"
        previous = result["previous"]
        if previous:
            text += f" (old {previous.get('wpm', 0):.1f})"
        return text

    best = result["previous"].get("wpm", 0)
    return f"highscore: {best:.1f} wpm"


STANDARD_TIME = (15, 30, 60, 120)
STANDARD_WORDS = (10, 25, 50, 100)


def categorize(key):
    parts = key.split(" ")

    if len(parts) == 3:
        mode, scope, _ = parts
        if mode == "time":
            try:
                if int(scope) in STANDARD_TIME:
                    return "time"
            except ValueError:
                pass
        elif mode == "words":
            try:
                if int(scope) in STANDARD_WORDS:
                    return "words"
            except ValueError:
                pass

    return "misc"


def _scope_sort_key(key):
    parts = key.split(" ")
    try:
        scope = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        scope = 0
    language = parts[2] if len(parts) > 2 else ""
    return scope, language


def render_highscores(highscores):
    if not highscores:
        return "no highscores yet"

    groups = {"time": [], "words": [], "misc": []}
    for key, entry in highscores.items():
        groups[categorize(key)].append((key, entry))

    width = max(len(key) for key in highscores)
    lines = []

    for section in ("time", "words", "misc"):
        entries = groups[section]
        if not entries:
            continue

        if lines:
            lines.append("")

        lines.append(section)
        lines.append(f"{'category':<{width}}  {'wpm':>7} {'acc':>7} {'raw':>7}  date")
        lines.append("-" * (width + 38))

        if section == "misc":
            entries.sort(key=lambda item: item[0].lower())
        else:
            entries.sort(key=lambda item: _scope_sort_key(item[0]))

        for key, entry in entries:
            lines.append(
                f"{key:<{width}}  {entry.get('wpm', 0):>7.1f} {entry.get('acc', 0):>7.1f}"
                f" {entry.get('raw_wpm', 0):>7.1f}  {entry.get('date', '')[:16]}"
            )

    return "\n".join(lines)
