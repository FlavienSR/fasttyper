import json
import os
import sys

from readchar import readkey

from . import themes
from .highscores import STANDARD_TIME, STANDARD_WORDS

UP = "\x1b[A"
DOWN = "\x1b[B"
ENTER = ("\r", "\n")
ESC = "\x1b"

_ink = "\033[39m"


def _set_ink(light_background):
    global _ink
    _ink = "\033[38;5;0m" if light_background else "\033[39m"


def _is_light(hex_color):
    if not hex_color or not hex_color.startswith("#") or len(hex_color) != 7:
        return False

    red, green, blue = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue > 140


def _cached_languages():
    cache = os.path.join(os.environ.get("HOME", ""), ".cache", "fasttyper")
    try:
        names = os.listdir(cache)
    except OSError:
        return []

    return sorted(
        n
        for n in names
        if os.path.isfile(os.path.join(cache, n)) and "." not in n
    )


def _preview_lines(name):
    theme = themes.get_theme_overrides(name) or {}
    reset = "\033[0m"
    ref = f"\033[38;5;{theme.get('reference_text_color', 8)}m"
    valid = f"\033[38;5;{theme.get('user_input_valid_color', 2)}m"
    invalid = f"\033[38;5;{theme.get('user_input_invalid_color', 1)}m"
    stats = f"\033[38;5;{theme.get('stats_color', 4)}m"
    text = "the quick brown fox jumps over the lazy dog"
    return [
        f"  {ref}{text}{reset}",
        f"  {valid}{text[:19]}{reset}{invalid}borwn{reset}{valid} jumps over{reset}",
        f"  {stats}wpm: 92.40   |   acc: 98.5%   |   peak: 101.2{reset}",
    ]


def _menu(prompt, options, start=0, preview=None, on_change=None):
    index = start
    rendered = False

    while True:
        if on_change:
            on_change(index)

        lines = [f"{_ink}\033[1m{prompt}\033[0m"]
        if preview:
            lines.extend(preview(options[index]))
        for i, option in enumerate(options):
            if i == index:
                lines.append(f"  \033[1;32m❯ {option}\033[0m")
            else:
                lines.append(f"    \033[2m{_ink}{option}\033[0m")

        if rendered:
            sys.stdout.write(f"\x1b[{len(lines)}A")
        rendered = True

        for line in lines:
            sys.stdout.write(f"\x1b[2K{line}\n")
        sys.stdout.flush()

        key = readkey()
        if key in ENTER:
            return index
        if key == UP:
            index = (index - 1) % len(options)
        elif key == DOWN:
            index = (index + 1) % len(options)
        elif key == ESC:
            raise KeyboardInterrupt


def _ask_int(prompt, default, low, high):
    while True:
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()
        try:
            raw = input(f"{_ink}{prompt} [{default}]: \033[0m").strip()
        except EOFError:
            raise KeyboardInterrupt
        finally:
            sys.stdout.write("\033[?25l")
            sys.stdout.flush()
        try:
            value = int(raw)
        except ValueError:
            if raw == "":
                return default
            print(f"{_ink}  a number, please\033[0m")
            continue
        if low <= value <= high:
            return value
        print(f"{_ink}  between {low} and {high}, please\033[0m")


def _choose_theme(config):
    names = themes.theme_names()
    current = config.theme_name
    start = names.index(current) if current in names else 0

    def on_change(index):
        background = (themes.get_theme_overrides(names[index]) or {}).get(
            "background"
        )
        themes.set_terminal_background(background)
        _set_ink(_is_light(background))

    return names[_menu(
        "Theme — the terminal background follows the selection:",
        names,
        start,
        preview=_preview_lines,
        on_change=on_change,
    )]


def _choose_language(config):
    current = config.get("language")
    options = _cached_languages()
    if current not in options:
        options.append(current)
    options.append("other…")

    choice = options[_menu(
        "Language — any other name downloads on first test:",
        options,
        options.index(current) if current in options else 0,
    )]

    if choice == "other…":
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()
        try:
            choice = input(f"{_ink}Language name: \033[0m").strip()
        except EOFError:
            raise KeyboardInterrupt
        finally:
            sys.stdout.write("\033[?25l")
            sys.stdout.flush()
        if not choice:
            choice = current

    return choice


def _choose_mode_and_value(config):
    timed = config.get("time") is not None
    mode = ("time", "words")[_menu(
        "Test mode:",
        ("time", "words"),
        0 if timed else 1,
    )]

    if mode == "time":
        options = [str(s) for s in STANDARD_TIME] + ["custom…"]
        pick = options[_menu("Duration in seconds:", options, 0)]
        if pick == "custom…":
            return mode, _ask_int(
                "Duration in seconds", int(config.get("time") or 15), 1, 3600
            )
        return mode, int(pick)

    options = [str(s) for s in STANDARD_WORDS] + ["custom…"]
    pick = options[_menu("Word count:", options, 0)]
    if pick == "custom…":
        return mode, _ask_int(
            "Word count",
            config.get("amount") if config.get("time") is None else 25,
            1,
            1000,
        )
    return mode, int(pick)


def _choose_percent(config, key, label):
    current = int(config.get(key))
    options = [f"{value}%" for value in (0, 10, 25, 50, 75, 100)] + ["custom…"]
    highlighted = options.index(f"{current}%") if f"{current}%" in options else -1
    pick = options[_menu(f"{label}:", options, highlighted)]

    if pick == "custom…":
        return _ask_int(f"{label} percent", current, 0, 100)
    return int(pick.rstrip("%"))


def _questionnaire(config, raw):
    changes = {}

    theme = _choose_theme(config)
    if theme != config.theme_name:
        changes["theme"] = theme

    language = _choose_language(config)
    if language != config.get("language"):
        changes["language"] = language

    mode, value = _choose_mode_and_value(config)
    if mode == "time":
        if value != config.get("time") or "amount" in raw:
            changes["time"] = value
    else:
        if value != config.get("amount") or "time" in raw:
            changes["amount"] = value

    for key, label in (
        ("random_capitalization", "Randomly capitalized words"),
        ("random_punctuation", "Words with appended punctuation"),
    ):
        value = _choose_percent(config, key, label)
        if value != int(config.get(key)):
            changes[key] = value

    current_sm = bool(config.get("sentence_mode"))
    sm = ("no", "yes")[_menu(
        "Sentence mode, uppercase after dots:",
        ("no", "yes"),
        1 if current_sm else 0,
    )] == "yes"
    if sm != current_sm:
        changes["sentence_mode"] = sm

    values = ["all", 0, 1, 2, 3]
    labels = [
        "all lines",
        "current word only",
        "current + 1 word",
        "current + 2 words",
        "current + 3 words",
    ]
    current = config.get("visible_words")
    highlighted = values.index(current) if current in values else 0
    value = values[_menu("Words visibility:", labels, highlighted)]
    if value != current:
        changes["visible_words"] = value

    current_difficulty = (
        "master"
        if config.get("master")
        else ("expert" if config.get("expert") else "normal")
    )
    difficulty = ("normal", "expert", "master")[
        _menu(
            "Difficulty:",
            (
                "normal",
                "expert - fail on a wrong word submission",
                "master - fail on a single wrong keypress",
            ),
            ("normal", "expert", "master").index(current_difficulty),
        )
    ]
    if difficulty != current_difficulty:
        changes["expert"] = difficulty == "expert"
        changes["master"] = difficulty == "master"

    values = [None, "easy", "medium", "hard"]
    labels = [
        "off",
        "easy - current word hidden",
        "medium - current + next word hidden",
        "hard - current + next two words hidden",
    ]
    current = config.get("read_ahead")
    highlighted = values.index(current) if current in values else 0
    value = values[_menu("Read ahead:", labels, highlighted)]
    if value != current:
        changes["read_ahead"] = value

    return changes


def run_setup(config, config_path):
    path = os.path.expanduser(config_path)
    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        raw = {}

    sys.stdout.write("\033[?25l")
    try:
        changes = _questionnaire(config, raw)
    except KeyboardInterrupt:
        print("\nAborted, config unchanged")
        return False
    finally:
        themes.reset_terminal_background()
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

    if not changes:
        print("Nothing changed")
        return True

    drops = []
    if "time" in changes:
        drops.append("amount")
    if "amount" in changes:
        drops.append("time")

    for key in drops:
        raw.pop(key, None)
    raw.update(changes)

    with open(path, "w") as f:
        json.dump(raw, f, indent=2, sort_keys=True)
        f.write("\n")

    print(f"\nConfig saved to {path}")
    for key in sorted(changes):
        print(f"  {key}: {changes[key]}")
    return True
