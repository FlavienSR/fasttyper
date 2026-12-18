import json
import os
import sys

from .tui import DOWN, ENTER, ESC, LEFT, RIGHT, UP, read_key

from . import themes
from .highscores import STANDARD_TIME, STANDARD_WORDS, QUOTE_LENGTHS
from .motivation import KEYBOARD_LAYOUTS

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
    cache = os.path.join(os.environ.get("HOME", ""), ".cache", "monkeyterm")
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


def _prompt_line(prompt, default, error=""):
    buffer = ""
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()
    try:
        while True:
            sys.stdout.write(
                f"\r\x1b[2K{_ink}{prompt} [{default}]: {buffer}\033[0m{_ink}{error}\033[0m"
            )
            sys.stdout.flush()

            key = read_key()
            if key in ENTER:
                return buffer
            if key == ESC:
                return None
            if key in ("\x7f", "\x08"):
                buffer = buffer[:-1]
            elif len(key) == 1 and key >= " " and len(buffer) < 40:
                buffer += key
    finally:
        sys.stdout.write("\r\x1b[2K\033[?25l")
        sys.stdout.flush()


def _ask_int(prompt, default, low, high):
    error = ""
    while True:
        raw = _prompt_line(prompt, default, error)
        if raw is None:
            return None
        if raw == "":
            return default
        try:
            value = int(raw)
        except ValueError:
            error = "  a number, please"
            continue
        if low <= value <= high:
            return value
        error = f"  between {low} and {high}, please"


def _input_text(prompt, default):
    raw = _prompt_line(prompt, default)
    if raw is None:
        return None
    return raw or default


PERCENT_STEPS = list(range(0, 101, 10))
VISIBILITIES = [
    ("all", "all lines"),
    (0, "current word only"),
    (1, "current + 1 word"),
    (2, "current + 2 words"),
    (3, "current + 3 words"),
]
READ_AHEADS = [
    (None, "off"),
    ("easy", "easy"),
    ("medium", "medium"),
    ("hard", "hard"),
]
DIFFICULTIES = ["normal", "expert", "master"]


def _sync_theme(name):
    background = (themes.get_theme_overrides(name) or {}).get("background")
    themes.set_terminal_background(background)
    _set_ink(_is_light(background))


def _cycle(row, direction):
    choices = row["choices"]()
    current = row["get"]()

    if current in choices:
        index = (choices.index(current) + direction) % len(choices)
        value = choices[index]
    else:
        value = choices[0] if direction > 0 else choices[-1]

    row["apply"](value)
    if row.get("on_apply"):
        row["on_apply"](value)


def _run_table(rows):
    selected = 0
    rendered = False

    while True:
        lines = [f"{_ink}\033[1m ~ Monkeyterm setup ~ \033[0m", ""]

        for index, row in enumerate(rows):
            label = row["label"]() if callable(row["label"]) else row["label"]
            value = row["format"](row["get"]())
            if index == selected:
                lines.append(f"  \033[1;32m❯ {label:<17}{value}\033[0m")
            else:
                lines.append(f"    {_ink}{label:<17}\033[2m{value}\033[0m")

        lines.append("")
        lines.extend(_preview_lines(rows[0]["get"]()))
        lines.append("")
        lines.append(
            f"  \033[2m{_ink}↑↓ move   ←→ change   Enter edit   Esc save & quit\033[0m"
        )

        if rendered:
            sys.stdout.write(f"\x1b[{len(lines)}A")
        rendered = True

        for line in lines:
            sys.stdout.write(f"\x1b[2K{line}\n")
        sys.stdout.flush()

        key = read_key()
        if key in ENTER:
            editor = rows[selected].get("editor")
            if editor:
                editor()
                continue
            _cycle(rows[selected], 1)
        elif key == UP:
            selected = (selected - 1) % len(rows)
        elif key == DOWN:
            selected = (selected + 1) % len(rows)
        elif key in (LEFT, RIGHT):
            _cycle(rows[selected], 1 if key == RIGHT else -1)
        elif key == ESC:
            return


def _edit_language(state):
    value = _input_text("Language name", state["language"])
    if value is not None:
        state["language"] = value
    return True


def _build_rows(state):
    def language_choices():
        options = _cached_languages()
        if state["language"] not in options:
            options.append(state["language"])
        return options

    def visibility_label(value):
        for raw, label in VISIBILITIES:
            if raw == value:
                return label
        return str(value)

    def read_ahead_label(value):
        for raw, label in READ_AHEADS:
            if raw == value:
                return label
        return "off"

    def boolean_row(key, label):
        return {
            "label": label,
            "get": lambda: state[key],
            "choices": lambda: [False, True],
            "format": lambda value: "yes" if value else "no",
            "apply": lambda value, key=key: state.__setitem__(key, value),
        }

    def scope_label():
        if state["mode"] == "quote":
            return "Quote length"
        if state["mode"] == "time":
            return "Duration"
        if state["mode"] == "zen":
            return "Duration"
        return "Word count"

    def scope_choices():
        if state["mode"] == "quote":
            return list(QUOTE_LENGTHS)
        if state["mode"] == "zen":
            return [None]
        return list(STANDARD_TIME if state["mode"] == "time" else STANDARD_WORDS)

    def scope_format(value):
        if state["mode"] == "quote":
            return str(value)
        if state["mode"] == "zen":
            return "unlimited"
        return f"{value}s" if state["mode"] == "time" else str(value)

    def scope_editor():
        if state["mode"] == "quote":
            value = _input_text("Quote length", state["quote_length"] or "medium")
            if value is not None and value in QUOTE_LENGTHS:
                state["quote_length"] = value
            return True
        if state["mode"] == "zen":
            return True
        value = _ask_int(
            "Duration in seconds" if state["mode"] == "time" else "Word count",
            state["time"] if state["mode"] == "time" else state["amount"],
            1,
            3600 if state["mode"] == "time" else 1000,
        )
        if value is not None:
            state["time" if state["mode"] == "time" else "amount"] = value
        return True

    def scope_apply(value):
        if state["mode"] == "quote":
            state["quote_length"] = value
        elif state["mode"] == "zen":
            pass
        else:
            state["time" if state["mode"] == "time" else "amount"] = value

    def percent_row(key, label):
        def editor():
            value = _ask_int(label, state[key], 0, 100)
            if value is not None:
                state[key] = value
            return True

        return {
            "label": label,
            "get": lambda: state[key],
            "choices": lambda: PERCENT_STEPS,
            "format": lambda value: f"{value}%",
            "apply": lambda value, key=key: state.__setitem__(key, value),
            "editor": editor,
        }

    return [
        {
            "label": "Test mode",
            "get": lambda: state["mode"],
            "choices": lambda: ["time", "words", "quote", "zen"],
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("mode", value),
        },
        {
            "label": scope_label,
            "get": lambda: state["quote_length"]
            if state["mode"] == "quote"
            else (state["time"] if state["mode"] == "time" else state["amount"]),
            "choices": scope_choices,
            "format": scope_format,
            "apply": scope_apply,
            "editor": scope_editor,
        },
        {
            "label": "Language",
            "get": lambda: state["language"],
            "choices": language_choices,
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("language", value),
            "editor": lambda: _edit_language(state),
        },
        {
            "label": "Difficulty",
            "get": lambda: state["difficulty"],
            "choices": lambda: DIFFICULTIES,
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("difficulty", value),
        },
        {
            "label": "Theme",
            "get": lambda: state["theme"],
            "choices": lambda: themes.theme_names(),
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("theme", value),
            "on_apply": _sync_theme,
        },
        boolean_row("blind_mode", "Blind mode"),
        {
            "label": "Words visibility",
            "get": lambda: state["visible_words"],
            "choices": lambda: [raw for raw, _ in VISIBILITIES],
            "format": visibility_label,
            "apply": lambda value: state.__setitem__("visible_words", value),
        },
        {
            "label": "Read ahead",
            "get": lambda: state["read_ahead"],
            "choices": lambda: [raw for raw, _ in READ_AHEADS],
            "format": read_ahead_label,
            "apply": lambda value: state.__setitem__("read_ahead", value),
        },
        boolean_row("weak_spots", "Weak spots"),
        boolean_row("weak_words", "Weak words"),
        boolean_row("ghost", "Ghost PB"),
        percent_row("random_capitalization", "Capitalization"),
        percent_row("random_punctuation", "Punctuation"),
        {
            "label": "Sentence mode",
            "get": lambda: state["sentence_mode"],
            "choices": lambda: [False, True],
            "format": lambda value: "yes" if value else "no",
            "apply": lambda value: state.__setitem__("sentence_mode", value),
        },
        boolean_row("nospace", "Nospace"),
        {
            "label": "Keyboard",
            "get": lambda: state["keyboard_layout"],
            "choices": lambda: list(KEYBOARD_LAYOUTS),
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("keyboard_layout", value),
        },
        {
            "label": "Cursor",
            "get": lambda: state["cursor_style"],
            "choices": lambda: ("default", "block", "underline", "bar"),
            "format": lambda value: value,
            "apply": lambda value: state.__setitem__("cursor_style", value),
        },
    ]


def _collect_changes(config):
    state = {
        "theme": config.theme_name,
        "keyboard_layout": config.get("keyboard_layout")
        if config.get("keyboard_layout") in KEYBOARD_LAYOUTS
        else "qwerty",
        "language": config.get("language"),
        "mode": "quote"
        if config.get("quote_length")
        else ("zen" if config.get("zen") else ("time" if config.get("time") is not None else "words")),
        "time": int(config.get("time") or 30),
        "amount": int(config.get("amount") or 25),
        "random_capitalization": int(config.get("random_capitalization") or 0),
        "random_punctuation": int(config.get("random_punctuation") or 0),
        "sentence_mode": bool(config.get("sentence_mode")),
        "visible_words": config.get("visible_words"),
        "blind_mode": bool(config.get("blind_mode")),
        "nospace": bool(config.get("nospace")),
        "quote_length": config.get("quote_length")
        if config.get("quote_length") in QUOTE_LENGTHS
        else "medium",
        "weak_spots": bool(config.get("weak_spots")),
        "weak_words": bool(config.get("weak_words")),
        "ghost": bool(config.get("ghost")),
        "cursor_style": config.get("cursor_style")
        if config.get("cursor_style") in ("default", "block", "underline", "bar")
        else "default",
        "difficulty": "master"
        if config.get("master")
        else ("expert" if config.get("expert") else "normal"),
        "read_ahead": config.get("read_ahead")
        if config.get("read_ahead") in (None, "easy", "medium", "hard")
        else None,
    }

    _run_table(_build_rows(state))
    return _diff(config, state)


def _diff(config, state):
    changes = {}

    if state["theme"] != config.theme_name:
        changes["theme"] = state["theme"]
    if state["keyboard_layout"] != config.get("keyboard_layout"):
        changes["keyboard_layout"] = state["keyboard_layout"]
    if state["language"] != config.get("language"):
        changes["language"] = state["language"]

    timed_before = config.get("time") is not None
    if state["mode"] == "time":
        if not timed_before or state["time"] != config.get("time"):
            changes["time"] = state["time"]
    else:
        if timed_before or state["amount"] != config.get("amount"):
            changes["amount"] = state["amount"]

    for key in ("random_capitalization", "random_punctuation"):
        if state[key] != int(config.get(key) or 0):
            changes[key] = state[key]
    if state["sentence_mode"] != bool(config.get("sentence_mode")):
        changes["sentence_mode"] = state["sentence_mode"]
    if state["visible_words"] != config.get("visible_words"):
        changes["visible_words"] = state["visible_words"]
    if state["blind_mode"] != bool(config.get("blind_mode")):
        changes["blind_mode"] = state["blind_mode"]
    if state["nospace"] != bool(config.get("nospace")):
        changes["nospace"] = state["nospace"]

    difficulty_before = (
        "master"
        if config.get("master")
        else ("expert" if config.get("expert") else "normal")
    )
    if state["difficulty"] != difficulty_before:
        changes["expert"] = state["difficulty"] == "expert"
        changes["master"] = state["difficulty"] == "master"
    if state["read_ahead"] != (
        config.get("read_ahead")
        if config.get("read_ahead") in (None, "easy", "medium", "hard")
        else None
    ):
        changes["read_ahead"] = state["read_ahead"]

    if state["mode"] == "quote":
        if config.get("quote_length") != state["quote_length"]:
            changes["quote_length"] = state["quote_length"]
    elif config.get("quote_length") is not None:
        changes["quote_length"] = None

    if state["mode"] == "zen":
        if not config.get("zen"):
            changes["zen"] = True
    elif config.get("zen"):
        changes["zen"] = False

    if state["weak_spots"] != bool(config.get("weak_spots")):
        changes["weak_spots"] = state["weak_spots"]
    if state["weak_words"] != bool(config.get("weak_words")):
        changes["weak_words"] = state["weak_words"]
    if state["cursor_style"] != config.get("cursor_style"):
        changes["cursor_style"] = state["cursor_style"]
    if state["ghost"] != bool(config.get("ghost")):
        changes["ghost"] = state["ghost"]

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
        changes = _collect_changes(config)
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
