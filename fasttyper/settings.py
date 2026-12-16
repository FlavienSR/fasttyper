import json
import os

from . import themes
from .highscores import STANDARD_TIME, STANDARD_WORDS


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


def _ask(prompt, default, input_fn):
    suffix = f" [{default}]" if default != "" else ""
    raw = input_fn(f"{prompt}{suffix}: ").strip()
    return default if raw == "" else raw


def _ask_int(prompt, default, low, high, input_fn):
    while True:
        raw = _ask(prompt, default, input_fn)
        try:
            value = int(raw)
        except ValueError:
            print(f"  a number between {low} and {high}, please")
            continue
        if low <= value <= high:
            return value
        print(f"  a number between {low} and {high}, please")


def _choose(prompt, options, current, input_fn):
    for i, option in enumerate(options, 1):
        marker = " *" if option == current else ""
        print(f"  {i}) {option}{marker}")

    while True:
        raw = _ask(prompt, "", input_fn)
        if raw == "":
            return current
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        if raw in options:
            return raw
        print(f"  pick 1-{len(options)} or a name from the list")


def run_setup(config, config_path, input_fn=input, print_fn=print):
    path = os.path.expanduser(config_path)

    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        raw = {}

    try:
        changes = _questionnaire(config, input_fn, print_fn)
    except (EOFError, KeyboardInterrupt):
        print_fn("\nAborted, config unchanged")
        return False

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

    print_fn(f"\nConfig saved to {path}")
    for key in sorted(changes):
        print_fn(f"  {key}: {changes[key]}")
    return True


def _questionnaire(config, input_fn, print_fn):
    changes = {}
    current_theme = config.get("theme")

    print_fn("FastTyper setup — Enter keeps the [current] value\n")

    names = themes.theme_names()
    print_fn(f"Themes (preview with: fasttyper -T list)")
    theme = _choose("Theme", names, current_theme, input_fn)
    if theme != current_theme:
        changes["theme"] = theme

    cached = _cached_languages()
    current_language = config.get("language")
    if cached:
        print_fn("\nLanguages (cached; any other name downloads on first test)")
        language = _choose("Language", cached, current_language, input_fn)
    else:
        language = _ask("Language (downloads on first test)", current_language, input_fn)
    if language != current_language:
        changes["language"] = language

    timed = config.get("time") is not None
    print_fn("")
    mode = _choose("Test mode", ("time", "words"), "time" if timed else "words", input_fn)

    if mode == "time":
        duration = _ask_int(
            f"Duration in seconds ({'/'.join(str(s) for s in STANDARD_TIME)} or custom)",
            str(int(config.get("time") or 15)),
            1,
            3600,
            input_fn,
        )
        changes["time"] = duration
    else:
        amount = _ask_int(
            f"Word count ({'/'.join(str(s) for s in STANDARD_WORDS)} or custom)",
            str(config.get("amount") if config.get("time") is None else 25),
            1,
            1000,
            input_fn,
        )
        changes["amount"] = amount

    print_fn("\nOptional modifiers (Enter keeps current)")
    rc = _ask_int(
        "Percent of randomly capitalized words (0-100)",
        str(config.get("random_capitalization")),
        0,
        100,
        input_fn,
    )
    if rc != config.get("random_capitalization"):
        changes["random_capitalization"] = rc

    rp = _ask_int(
        "Percent of words with appended punctuation (0-100)",
        str(config.get("random_punctuation")),
        0,
        100,
        input_fn,
    )
    if rp != config.get("random_punctuation"):
        changes["random_punctuation"] = rp

    sm_raw = _ask(
        "Sentence mode, uppercase after dots (y/N)",
        "y" if config.get("sentence_mode") else "N",
        input_fn,
    ).lower()
    sm = sm_raw in ("y", "yes", "1", "true")
    if sm != config.get("sentence_mode"):
        changes["sentence_mode"] = sm

    return changes
