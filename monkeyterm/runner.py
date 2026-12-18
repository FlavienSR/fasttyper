from .cli import (
    initialize,
    get_parser,
    RuntimeConfig,
    get_config,
    ValueFromConfig,
    migrate_legacy_files,
)
from . import motivation
from . import themes
from . import weakspots
from . import weakwords
from . import replay
from .highscores import load_highscores, render_highscores, run_leaderboard, QUOTE_LENGTHS
from .report import (
    build_stats_pages,
    render_session,
    run_stats_browser,
    trends_from_datafile,
)
from .settings import run_setup
from .tui import reset_cursor_shape
from datetime import date
from random import Random, choice, choices, random
import argparse
import json
import os
import sys
import re
import sys
import requests
import pathlib


MONKEYTYPE_WORDS_PATT = "https://raw.githubusercontent.com/Miodec/monkeytype/master/frontend/static/languages/{language}.json"
MONKEYTYPE_QUOTES_PATT = "https://raw.githubusercontent.com/monkeytypegame/monkeytype/master/frontend/static/quotes/{language}.json"

QUOTE_BANDS = {
    "short": (0, 100),
    "medium": (101, 300),
    "long": (301, 600),
    "thicc": (601, 9999),
}


def get_words(language):
    home = os.environ.get("HOME", "")
    sfile = os.path.join(home, ".cache", "monkeyterm", language)
    words = None

    try:
        with open(sfile) as f:
            words = f.read().splitlines()
    except FileNotFoundError:
        pass

    if words is None:
        source_path = MONKEYTYPE_WORDS_PATT.format(language=language)

        words = requests.get(source_path).json()["words"]

        p = pathlib.Path(os.path.join(home, ".cache", "monkeyterm"))
        p.mkdir(parents=True, exist_ok=True)

        with open(sfile, "w") as f:
            f.write("\n".join(words))

    return words


def get_quotes(language):
    home = os.environ.get("HOME", "")
    sfile = os.path.join(home, ".cache", "monkeyterm", f"quotes_{language}")
    data = None

    try:
        with open(sfile) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    if data is None:
        source_path = MONKEYTYPE_QUOTES_PATT.format(language=language)
        data = requests.get(source_path).json()

        if not isinstance(data, dict) or "quotes" not in data:
            raise ValueError(f"no quotes available for language '{language}'")

        p = pathlib.Path(os.path.join(home, ".cache", "monkeyterm"))
        p.mkdir(parents=True, exist_ok=True)

        with open(sfile, "w") as f:
            json.dump(data, f)

    return data


def pick_quote(data, length):
    quotes = data.get("quotes", [])
    low, high = QUOTE_BANDS[length]
    candidates = [
        quote
        for quote in quotes
        if low <= quote.get("length", len(quote.get("text", ""))) <= high
    ]

    if not candidates:
        candidates = quotes

    if not candidates:
        raise ValueError("no quotes found")

    return choice(candidates)["text"]


def generate_text(
    words,
    amount,
    capitalization_factor,
    punctuation_factor,
    sentence_mode,
    punctuation,
    sentence_ending,
    weights=None,
    rng=None,
):
    if rng is None:
        rng = Random()

    chosen_words = []

    new_sentence = True
    for _ in range(amount):
        if weights:
            word = rng.choices(words, weights=weights)[0]
        else:
            word = rng.choice(words)

        if sentence_mode and new_sentence:
            word = word.capitalize()
            new_sentence = False
        elif capitalization_factor and capitalization_factor / 100 > rng.random():
            word = word.capitalize()

        if punctuation_factor and punctuation_factor / 100 > rng.random():
            chosen_punctuation = rng.choice(punctuation)
            word = "".join((word, chosen_punctuation))

        new_sentence = word[-1] in sentence_ending
        chosen_words.append(word)

    return " ".join(chosen_words)


GREEN = "\033[32m"
RESET = "\033[0m"


def _green(match):
    return f"{GREEN}-{match.group(1)}{RESET}"


def _colorize_help(text):
    if not sys.stdout.isatty():
        return text

    text = re.sub(
        r"\x1b\[([0-9;]*)m(?=-(?:rc|rp|sm|ra|ws|ww)\b)",
        lambda match: f"\x1b[{match.group(1).replace('36', '32')}m",
        text,
    )
    return re.sub(r"(?<![\w-])-(rc|rp|sm|ra|ws|ww)\b", _green, text)


def _alphabetize_options(parser):
    for group in parser._action_groups:
        group._group_actions.sort(
            key=lambda action: (
                action.option_strings[-1].lstrip("-").lower()
                if action.option_strings
                else ""
            )
        )


def runner():
    migrate_legacy_files()
    parser = get_parser(
        epilog="""\
examples:
  monkeyterm -w 10               10-word test
  monkeyterm -t 30 french        30-second test in french
  monkeyterm -w 25 -rc 50        25 words, half of them capitalized
  monkeyterm -T list             preview the color themes
  monkeyterm -S                  interactive setup wizard
  monkeyterm -H                  highscores ('monkeyterm -H misc' shows the misc section)
  monkeyterm -s                  lifetime stats and activity heatmap
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "language",
        type=str,
        default=ValueFromConfig("language"),
        help="language (word list) to use, fetched from monkeytype on first use",
        nargs="?",
    )
    parser.add_argument(
        "-t",
        "--time",
        type=float,
        default=ValueFromConfig("time"),
        metavar="SECONDS",
        help="time limit of the test in seconds, overrides the config time",
        action="store",
    )
    parser.add_argument(
        "-w",
        "--words",
        type=int,
        default=ValueFromConfig("amount"),
        metavar="COUNT",
        help="word count of the test, overrides the config amount (no effect with --time)",
        action="store",
    )
    parser.add_argument(
        "-rc",
        "--random-capitalization",
        type=int,
        default=ValueFromConfig("random_capitalization"),
        metavar="PCT",
        help="percent of words randomly capitalized",
        action="store",
    )
    parser.add_argument(
        "-rp",
        "--random-punctuation",
        type=int,
        default=ValueFromConfig("random_punctuation"),
        metavar="PCT",
        help="percent of words with a random punctuation appended",
        action="store",
    )
    parser.add_argument(
        "-sm",
        "--sentence-mode",
        default=ValueFromConfig("sentence_mode"),
        help="force uppercase after sentence endings",
        action="store_true",
    )
    parser.add_argument(
        "-e",
        "--expert",
        default=ValueFromConfig("expert"),
        help="expert difficulty: fail the test when a wrong word is submitted",
        action="store_true",
    )
    parser.add_argument(
        "-m",
        "--master",
        default=ValueFromConfig("master"),
        help="master difficulty: fail the test on a single wrong keypress",
        action="store_true",
    )
    parser.add_argument(
        "-ra",
        "--read-ahead",
        default=ValueFromConfig("read_ahead"),
        choices=("easy", "medium", "hard", "off"),
        metavar="LEVEL",
        help="read ahead funbox: hide the untyped letters of the current word (easy), plus the next (medium) or next two (hard)",
        action="store",
    )
    parser.add_argument(
        "--blind",
        default=ValueFromConfig("blind_mode"),
        help="blind funbox: typos are not highlighted in red",
        action="store_true",
    )
    parser.add_argument(
        "--nospace",
        default=ValueFromConfig("nospace"),
        help="nospace funbox: words are joined, the next word starts automatically",
        action="store_true",
    )
    parser.add_argument(
        "-q",
        "--quote",
        nargs="?",
        const="medium",
        default=ValueFromConfig("quote_length"),
        choices=QUOTE_LENGTHS,
        metavar="LENGTH",
        help="quote mode: type a random monkeytype quote (short, medium, long or thicc)",
        action="store",
    )
    parser.add_argument(
        "-z",
        "--zen",
        default=ValueFromConfig("zen"),
        help="zen mode: no text shown, type freely, Esc ends the test",
        action="store_true",
    )
    parser.add_argument(
        "-ws",
        "--weak-spots",
        default=ValueFromConfig("weak_spots"),
        help="bias words towards your slowest and most error-prone letters",
        action="store_true",
    )
    parser.add_argument(
        "-ww",
        "--weak-words",
        default=ValueFromConfig("weak_words"),
        help="bias words towards the words you type slowest and get wrong most",
        action="store_true",
    )
    parser.add_argument(
        "--ghost",
        default=ValueFromConfig("ghost"),
        help="race a ghost cursor moving at your personal best pace",
        action="store_true",
    )
    parser.add_argument(
        "-d",
        "--daily",
        action="store_true",
        help="daily challenge: the same 25 words for everyone today",
    )
    parser.add_argument(
        "-A",
        "--achievements",
        action="store_true",
        help="browse your achievements by family (level, xp and rewards)",
    )
    parser.add_argument(
        "--punctuation",
        type=str,
        default=ValueFromConfig("punctuation"),
        metavar="CHARS",
        help="punctuation characters used by --random-punctuation",
        action="store",
    )
    parser.add_argument(
        "--sentence-ending",
        type=str,
        default=ValueFromConfig("sentence_ending"),
        metavar="CHARS",
        help="characters that end a sentence in --sentence-mode",
        action="store",
    )
    parser.add_argument(
        "-H",
        "--highscores",
        nargs="?",
        const=True,
        default=None,
        metavar="FILTER",
        help="print the highscores table and exit; optional filter, 'misc' shows the misc section",
    )
    parser.add_argument(
        "-s",
        "--stats",
        action="store_true",
        help="print lifetime stats with an activity heatmap and exit",
    )
    parser.add_argument(
        "-T",
        "--theme",
        default=ValueFromConfig("theme"),
        metavar="NAME",
        help="color theme name ('list' previews them all)",
        action="store",
    )
    parser.add_argument(
        "-S",
        "--settings",
        action="store_true",
        help="interactive setup wizard: theme, language, test mode, saved to the config",
    )

    if "-h" in sys.argv or "--help" in sys.argv:
        _alphabetize_options(parser)
        help_text = parser.format_help()
        head, separator, tail = help_text.partition("examples:")
        print(_colorize_help(head) + separator + tail, end="")
        return 0

    args = parser.parse_args()
    config = get_config(args.config)

    if args.achievements:
        progress = motivation.load_progress(motivation.progress_path(config))
        if sys.stdout.isatty():
            motivation.run_achievements(progress)
        else:
            print(motivation.render_achievements(progress, color=False))
        return 0

    if args.highscores:
        highscores = load_highscores(config.get("highscores_datafile"))
        limit = config.get("highscores_limit")
        language = config.get("language")
        trends = trends_from_datafile(config.get("summary_datafile"))

        if args.highscores is True:
            if sys.stdout.isatty():
                run_leaderboard(
                    highscores, limit=limit, language=language, trends=trends
                )
            else:
                print(
                    render_highscores(
                        highscores,
                        limit=limit,
                        sections=("time", "words"),
                        language=language,
                        trends=trends,
                    )
                )
            return 0

        if args.highscores.lower() == "misc":
            if sys.stdout.isatty():
                run_leaderboard(
                    highscores,
                    limit=limit,
                    language=language,
                    only_misc=True,
                    trends=trends,
                )
            else:
                print(
                    render_highscores(
                        highscores,
                        limit=limit,
                        sections=("misc",),
                        language=language,
                        trends=trends,
                    )
                )
            return 0

        needle = args.highscores.lower()
        highscores = {
            key: entry
            for key, entry in highscores.items()
            if needle in key.lower()
        }
        print(
            render_highscores(
                highscores,
                limit=None,
                sections=("time", "words", "misc"),
                language=language,
                trends=trends,
            )
        )
        return 0

    if args.stats:
        pages = build_stats_pages(
            config.get("summary_datafile"),
            highscores=load_highscores(config.get("highscores_datafile")),
            language=config.get("language"),
            progress_path=motivation.progress_path(config),
            weakspots_path=config.get("weakspots_datafile"),
            keyboard_layout=config.get("keyboard_layout"),
            daily_goal=config.get("daily_goal"),
        )

        if not pages:
            print("no tests recorded yet")
        elif sys.stdout.isatty():
            run_stats_browser(pages)
        else:
            print("\n".join("\n".join(lines) for _, lines in pages))
        return 0

    if args.settings:
        if not sys.stdin.isatty():
            print("settings wizard needs an interactive terminal", file=sys.stderr)
            return 1
        if not run_setup(config, args.config):
            return 1
        return 0

    theme_arg = args.theme(config) if callable(args.theme) else args.theme
    if theme_arg == "list":
        for name in themes.theme_names():
            overrides = themes.get_theme_overrides(name)

            def paint(key, text):
                return f"\033[38;5;{overrides[key]}m{text}\033[0m"

            print(
                f"{name:<12} {paint('reference_text_color', 'text to type')} "
                f"{paint('user_input_valid_color', 'typed')} "
                f"{paint('user_input_invalid_color', 'typo')} "
                f"{paint('stats_color', 'wpm: 94.0')} "
                f"{paint('summary_color', 'summary')}"
            )
        return 0

    if theme_arg and not callable(args.theme):
        if not config.set_theme(theme_arg):
            parser.error(
                f"unknown theme '{theme_arg}' "
                f"(available: {', '.join(themes.theme_names())}, list with -T list)"
            )
    elif config.theme_overrides is None and config.theme_name != "default":
        parser.error(
            f"unknown theme '{config.theme_name}' in config "
            f"(available: {', '.join(themes.theme_names())}, list with -T list)"
        )

    random_punctuation = (
        args.random_punctuation(config)
        if callable(args.random_punctuation)
        else args.random_punctuation
    )
    random_capitalization = (
        args.random_capitalization(config)
        if callable(args.random_capitalization)
        else args.random_capitalization
    )
    sentence_mode = (
        args.sentence_mode(config)
        if callable(args.sentence_mode)
        else args.sentence_mode
    )
    punctuation = (
        args.punctuation(config) if callable(args.punctuation) else args.punctuation
    )
    sentence_ending = (
        args.sentence_ending(config)
        if callable(args.sentence_ending)
        else args.sentence_ending
    )
    expert = args.expert(config) if callable(args.expert) else args.expert
    master = args.master(config) if callable(args.master) else args.master
    read_ahead = (
        args.read_ahead(config) if callable(args.read_ahead) else args.read_ahead
    )
    blind = args.blind(config) if callable(args.blind) else args.blind
    nospace = args.nospace(config) if callable(args.nospace) else args.nospace
    quote_length = args.quote(config) if callable(args.quote) else args.quote
    zen = args.zen(config) if callable(args.zen) else args.zen
    weak_spots = (
        args.weak_spots(config) if callable(args.weak_spots) else args.weak_spots
    )
    weak_words = (
        args.weak_words(config) if callable(args.weak_words) else args.weak_words
    )
    ghost = args.ghost(config) if callable(args.ghost) else args.ghost
    daily = bool(args.daily)
    if daily and (quote_length or zen):
        parser.error("--daily cannot be combined with --quote or --zen")
    if master:
        expert = True
    if read_ahead == "off":
        read_ahead = None

    config.configmap["blind_mode"] = bool(blind)
    config.configmap["nospace"] = bool(nospace)
    config.configmap["ghost"] = bool(ghost)
    config.configmap["read_ahead"] = read_ahead
    config.configmap["weak_words"] = bool(weak_words)
    language = args.language(config) if callable(args.language) else args.language
    language_given = not callable(args.language)

    if language_given and str(language).lstrip("-").isdigit():
        parser.error(
            "the positional argument is a language; use --words/-w for the word count"
        )

    amount = config.get("amount")

    words_arg = args.words(config) if callable(args.words) else args.words
    words_given = not callable(args.words)
    if words_given:
        if words_arg < 1:
            parser.error("argument --words/-w: must be at least 1")
        amount = words_arg

    time_limit = args.time(config) if callable(args.time) else args.time
    time_given = not callable(args.time)

    words = None
    quote_data = None

    if zen:
        pass
    elif daily:
        words = get_words(language)
    elif quote_length:
        quote_data = get_quotes(language)
    else:
        words = get_words(language)

    timed = time_limit is not None and time_limit > 0
    if words_given and not time_given:
        timed = False
    if quote_length or daily or zen:
        timed = False

    if timed:
        config.configmap.setdefault(
            "stats_template",
            "wpm: {stats.wpm:0.2f}, time left: {stats.remaining_seconds:0.0f}s, {stats.pb_short}",
        )
        amount = max(25, int(time_limit * 6))

    weak_letters = []
    if weak_spots and words and not daily:
        weak_letters = weakspots.weak_letters(
            weakspots.load(config.get("weakspots_datafile"))
        )
    if weak_letters:
        config.configmap["weak_letters"] = ",".join(weak_letters)

    weak_word_scores = {}
    if weak_words and words and not daily and not weak_letters:
        weak_word_scores = weakwords.worst_words(
            weakwords.load(config.get("weakwords_datafile"))
        )

    session_records = []

    tick = 200 if timed else (100 if ghost else None)

    try:
        while True:
            if zen:
                rbuffer = ""
            elif daily:
                rbuffer = generate_text(
                    words,
                    25,
                    0,
                    0,
                    False,
                    punctuation,
                    sentence_ending,
                    rng=Random(f"daily-{date.today().isoformat()}-{language}"),
                )
            elif quote_length:
                rbuffer = pick_quote(quote_data, quote_length)
            else:
                rbuffer = generate_text(
                    words,
                    amount,
                    random_capitalization,
                    random_punctuation,
                    sentence_mode,
                    punctuation,
                    sentence_ending,
                    weights=weakspots.weights_for(words, weak_letters)
                    if weak_letters
                    else weakwords.weights_for(words, weak_word_scores),
                )
            if zen:
                mode = "zen"
            elif daily:
                mode = "daily"
            elif quote_length:
                mode = "quote"
            elif timed:
                mode = RuntimeConfig.TIME
            else:
                mode = RuntimeConfig.WORDS
            initialize(
                config,
                rbuffer,
                args.unclutter_backspace,
                args.no_cursor,
                RuntimeConfig(
                    mode=mode,
                    words=None if (timed or zen or quote_length or daily) else amount,
                    language=language,
                    time=time_limit if timed else None,
                    random_capitalization=random_capitalization,
                    random_punctuation=random_punctuation,
                    sentence_mode=sentence_mode,
                    punctuation=punctuation,
                    sentence_ending=sentence_ending,
                    expert=expert,
                    master=master,
                    read_ahead=read_ahead,
                    nospace=nospace,
                    weak_words=weak_words,
                    zen=zen,
                    quote_length=quote_length,
                ),
                tick=tick,
                blocking=tick is None,
                session_records=session_records,
            )
    except SystemExit:
        session_summary = render_session(session_records)
        if session_summary:
            print(session_summary)
        raise
    finally:
        reset_cursor_shape()


if __name__ == "__main__":
    runner()
