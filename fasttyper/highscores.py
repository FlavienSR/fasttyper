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
            if name == "sentence_mode":
                key += " sm"
            else:
                key += f" {MODIFIER_ALIASES[name]}={value}%"

    if _modifier(runtime_config, config, "random_punctuation"):
        key += f" punctuation={_modifier(runtime_config, config, 'punctuation')}"
    if _modifier(runtime_config, config, "sentence_mode"):
        key += f" sentence_ending={_modifier(runtime_config, config, 'sentence_ending')}"

    if _modifier(runtime_config, config, "master"):
        key += " master"
    elif _modifier(runtime_config, config, "expert"):
        key += " expert"

    return key


MODIFIER_ALIASES = {"random_capitalization": "rc", "random_punctuation": "rp"}


def _shorten_key(key):
    parts = []
    changed = False

    for part in key.split(" "):
        name, sep, value = part.partition("=")

        if name in MODIFIER_ALIASES and sep:
            parts.append(f"{MODIFIER_ALIASES[name]}={value}%")
            changed = True
        elif part == "sentence_mode=True":
            parts.append("sm")
            changed = True
        else:
            parts.append(part)

    return " ".join(parts), changed


def load_highscores(path):
    path = os.path.expanduser(path)
    try:
        with open(path) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    if not isinstance(data, dict):
        return {}

    migrated = {}
    changed = False

    for key, entry in data.items():
        new_key, was_changed = _shorten_key(key)
        changed = changed or was_changed
        migrated[new_key] = entry

    if changed:
        try:
            with open(path, "w") as f:
                json.dump(migrated, f, indent=2, sort_keys=True)
        except OSError:
            pass

    return migrated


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

    if result.get("failed"):
        return f"test failed ({result['failed']} mode)"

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


def categorize(key, language=None):
    parts = key.split(" ")

    if len(parts) == 3:
        mode, scope, key_language = parts
        if language is None or key_language == language:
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


def official_best(highscores, language=None):
    """Best record among the standard time/words sections (official PBs)."""
    best = None

    for key, entry in highscores.items():
        if categorize(key, language) not in ("time", "words"):
            continue

        if best is None or entry.get("wpm", 0) > best[1].get("wpm", 0):
            best = (key, entry)

    return best


def _format_date(raw):
    try:
        return datetime.fromisoformat(raw).strftime("%d/%m/%Y %Hh%M")
    except (TypeError, ValueError):
        return (raw or "")[:16]


def render_highscores(
    highscores, limit=5, sections=("time", "words", "misc"), language=None
):
    if not highscores:
        return "no highscores yet"

    groups = {"time": [], "words": [], "misc": []}
    for key, entry in highscores.items():
        groups[categorize(key, language)].append((key, entry))

    lines = []

    for section in sections:
        entries = sorted(
            groups[section],
            key=lambda item: (-item[1].get("wpm", 0), item[0]),
        )
        if not entries:
            continue

        if lines:
            lines.append("")

        width = max(len(key) for key, _ in entries)
        lines.append(section)
        lines.append(f"{'category':<{width}}  {'wpm':>7} {'acc':>7} {'raw':>7}  date")
        lines.append("-" * (width + 43))

        shown = entries[: limit or None]
        for key, entry in shown:
            lines.append(
                f"{key:<{width}}  {entry.get('wpm', 0):>7.1f} {entry.get('acc', 0):>6.1f}%"
                f" {entry.get('raw_wpm', 0):>7.1f}  {_format_date(entry.get('date'))}"
            )

        hidden = len(entries) - len(shown)
        if hidden > 0:
            lines.append(f"+ {hidden} autres (tout voir : fasttyper -H <mot-cle>)")

    if not lines:
        return "no highscores yet"

    return "\n".join(lines)
