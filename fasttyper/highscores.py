import json
import os
import pathlib
import sys
from datetime import datetime

from .tui import DOWN, ENTER, ESC, UP, read_key


def _modifier(runtime_config, config, name):
    value = getattr(runtime_config, name, None)
    return config.get(name) if value is None else value


def category_key(config, runtime_config):
    mode = runtime_config.mode

    if mode == "time":
        key = f"time {int(runtime_config.time)}"
    elif mode == "words":
        key = f"words {runtime_config.words}"
    elif mode == "quote":
        return f"quote {getattr(runtime_config, 'quote_length', None) or 'medium'} {runtime_config.language}"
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

    if _modifier(runtime_config, config, "nospace"):
        key += " nospace"

    return key


def _csv_bool(value):
    return str(value).strip().lower() in ("true", "1")


def _csv_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def row_category_key(row):
    """Category key for a CSV data row, mirroring category_key()."""
    mode = (row.get("mode") or "").strip()

    if mode == "time":
        key = f"time {_csv_int(row.get('time'))}"
    elif mode == "words":
        key = f"words {_csv_int(row.get('words'))}"
    elif mode == "zen":
        return "text"
    elif mode == "quote":
        return f"quote {(row.get('quote_length') or 'medium').strip()} {row.get('language') or ''}"
    elif mode:
        return mode
    else:
        return None

    key += f" {row.get('language') or ''}"

    rc = _csv_int(row.get("random_capitalization"))
    rp = _csv_int(row.get("random_punctuation"))
    sm = _csv_bool(row.get("sentence_mode"))

    if rc:
        key += f" rc={rc}%"
    if rp:
        key += f" rp={rp}%"
    if sm:
        key += " sm"
    if rp:
        key += f" punctuation={row.get('punctuation') or ',.?!;:'}"
    if sm:
        key += f" sentence_ending={row.get('sentence_ending') or '.?!'}"

    if _csv_bool(row.get("master")):
        key += " master"
    elif _csv_bool(row.get("expert")):
        key += " expert"

    if _csv_bool(row.get("nospace")):
        key += " nospace"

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
QUOTE_LENGTHS = ("short", "medium", "long", "thicc")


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


def _dim(text, color):
    return f"\033[2m{text}\033[0m" if color else text


def _bold(text, color):
    return f"\033[1m{text}\033[0m" if color else text


def _green(text, color):
    return f"\033[38;5;82m{text}\033[0m" if color else text


MISC_GROUPS = ("modifiers", "difficulty", "quotes", "other languages", "custom", "text")


def misc_group(key, language=None):
    parts = key.split()

    if parts and parts[-1] in ("expert", "master"):
        return "difficulty"

    if parts[0] == "text":
        return "text"

    if parts[0] == "quote":
        return "quotes"

    if "nospace" in parts:
        return "modifiers"

    if any("=" in part or part == "sm" for part in parts[3:]):
        return "modifiers"

    if language and len(parts) >= 3 and parts[2] != language:
        return "other languages"

    return "custom"


def _section_lines(section, entries, limit, color, with_title=True, trends=None):
    from .report import sparkline

    entries = sorted(entries, key=lambda item: (-item[1].get("wpm", 0), item[0]))
    shown = entries[: limit or None]
    hidden = len(entries) - len(shown)

    def trend_cell(key):
        values = trends.get(key, [])[-10:]
        if len(values) < 2:
            return ""
        return sparkline(values)

    has_trend = trends is not None
    table = []
    for rank, (key, entry) in enumerate(shown, 1):
        cells = [
            f"{rank:>2}",
            key,
            f"{entry.get('wpm', 0):.1f}",
            f"{entry.get('acc', 0):.1f}%",
            f"{entry.get('raw_wpm', 0):.1f}",
            _format_date(entry.get("date")),
        ]
        if has_trend:
            cells.append(trend_cell(key))
        table.append(tuple(cells))

    if not table:
        return []

    widths = [max(len(cell) for cell in column) for column in zip(*table)]
    widths[1] = max(widths[1], len("category"))
    numeric = (True, False, True, True, True, False) + ((False,) if has_trend else ())
    header_cells = ("#", "category", "wpm", "acc", "raw", "date") + (
        ("trend",) if has_trend else ()
    )

    def line(cells, paint=None):
        parts = []
        for index, cell in enumerate(cells):
            padded = (
                cell.rjust(widths[index])
                if numeric[index]
                else cell.ljust(widths[index])
            )
            if paint:
                padded = paint[index](padded)
            parts.append(padded)
        return ("  " + "  ".join(parts)).rstrip()

    header = line(header_cells)
    body = [line(cells) for cells in table]
    width = max(len(header), max(len(row) for row in body))

    lines = []
    if with_title:
        count = f"{len(entries)} record" + ("s" if len(entries) > 1 else "")
        title = "  " + _bold(section, color)
        padding = width - 2 - len(section)
        if padding > 0:
            title += _dim(count.rjust(padding), color)
        lines.append(title)

    lines.append(_dim("  " + "─" * (width - 2), color))
    lines.append(_dim(header, color))
    lines.append(_dim("  " + "─" * (width - 2), color))

    plain = lambda text: text
    dim_trend = lambda text: _dim(text, color)
    for rank, cells in enumerate(table):
        if rank == 0:
            paint = (
                lambda text: _dim(text, color),
                lambda text: _bold(text, color),
                lambda text: _bold(_green(text, color), color),
                plain,
                lambda text: _dim(text, color),
                lambda text: _dim(text, color),
            )
        else:
            paint = (
                lambda text: _dim(text, color),
                plain,
                lambda text: _green(text, color),
                plain,
                lambda text: _dim(text, color),
                lambda text: _dim(text, color),
            )
        if has_trend:
            paint = paint + (dim_trend,)
        lines.append(line(cells, paint))

    if hidden:
        lines.append(
            _dim(f"  + {hidden} more (fasttyper -H <filter> shows all)", color)
        )

    return lines


def render_highscores(
    highscores,
    limit=5,
    sections=("time", "words", "misc"),
    language=None,
    color=None,
    trends=None,
):
    if color is None:
        color = sys.stdout.isatty()

    if not highscores:
        return "no highscores yet"

    groups = {"time": [], "words": [], "misc": []}
    for key, entry in highscores.items():
        groups[categorize(key, language)].append((key, entry))

    lines = []

    for section in sections:
        if section == "misc":
            sub_groups = {}
            for key, entry in groups["misc"]:
                sub_groups.setdefault(misc_group(key, language), []).append(
                    (key, entry)
                )
            parts = [
                (name, sub_groups[name]) for name in MISC_GROUPS if sub_groups.get(name)
            ]
        else:
            parts = [(section, groups[section])]

        for name, entries in parts:
            section_lines = _section_lines(name, entries, limit, color, trends=trends)
            if not section_lines:
                continue
            if lines:
                lines.append("")
            lines.extend(section_lines)

    return "\n".join(lines) if lines else "no highscores yet"


def run_leaderboard(highscores, limit=5, language=None, only_misc=False, trends=None):
    import shutil

    categorized = {"time": [], "words": [], "misc": []}
    for key, entry in highscores.items():
        categorized[categorize(key, language)].append((key, entry))

    if only_misc:
        sub_groups = {}
        for key, entry in categorized["misc"]:
            sub_groups.setdefault(misc_group(key, language), []).append(
                (key, entry)
            )
        panels = [
            (name, sub_groups[name])
            for name in MISC_GROUPS
            if sub_groups.get(name)
        ]
    else:
        panels = [
            (name, categorized[name])
            for name in ("time", "words")
            if categorized[name]
        ]

    if not panels:
        if only_misc:
            print("no misc records yet")
        else:
            print("no official highscores yet (fasttyper -H misc shows the rest)")
        return

    selected = 0
    show_all = False
    last_height = 0

    try:
        while True:
            lines = ["  " + _bold("~ FastTyper highscores ~", True), ""]

            name_width = max(len(name) for name, _ in panels)
            for index, (name, entries) in enumerate(panels):
                count = f"{len(entries)} record" + ("s" if len(entries) > 1 else "")
                label = f"{name:<{name_width}}  {count}"
                if index == selected:
                    lines.append(f"  \033[1;32m❯ {label}\033[0m")
                else:
                    lines.append(f"    {_dim(label, True)}")

            lines.append("")

            term_rows = shutil.get_terminal_size().lines
            available = max(3, term_rows - len(lines) - 4)
            cap = available if show_all else min(limit or available, available)
            lines.extend(
                _section_lines(
                    panels[selected][0],
                    panels[selected][1],
                    cap,
                    True,
                    with_title=False,
                    trends=trends,
                )
            )

            lines.append("")
            lines.append(
                _dim("  ↑↓ section   Enter all/top-N   Esc quit", True)
            )

            if last_height:
                sys.stdout.write(f"\x1b[{last_height - 1}A")
            sys.stdout.write("\r")

            for line_text in lines[:-1]:
                sys.stdout.write(f"\x1b[2K{line_text}\n")
            sys.stdout.write(f"\x1b[2K{lines[-1]}")

            new_height = len(lines)
            if last_height > new_height:
                extra = last_height - new_height
                sys.stdout.write(f"\x1b[{extra}B")
                for _ in range(extra):
                    sys.stdout.write("\x1b[2K\x1b[1A")
            last_height = new_height
            sys.stdout.flush()

            key = read_key()
            if key in ENTER:
                show_all = not show_all
            elif key == UP:
                selected = (selected - 1) % len(panels)
            elif key == DOWN:
                selected = (selected + 1) % len(panels)
            elif key in (ESC, "q"):
                return
    except KeyboardInterrupt:
        pass
