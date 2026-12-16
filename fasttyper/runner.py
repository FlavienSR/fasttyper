from .cli import initialize, get_parser, RuntimeConfig, get_config, ValueFromConfig
from . import themes
from .highscores import load_highscores, render_highscores
from .report import render_session, render_stats
from .settings import run_setup
from random import choice, random
import os
import sys
import requests
import pathlib


MONKEYTYPE_WORDS_PATT = "https://raw.githubusercontent.com/Miodec/monkeytype/master/frontend/static/languages/{language}.json"


def get_words(language):
    home = os.environ.get("HOME", "")
    sfile = os.path.join(home, ".cache", "fasttyper", language)
    words = None

    try:
        with open(sfile) as f:
            words = f.read().splitlines()
    except FileNotFoundError:
        pass

    if words is None:
        source_path = MONKEYTYPE_WORDS_PATT.format(language=language)

        words = requests.get(source_path).json()["words"]

        p = pathlib.Path(os.path.join(home, ".cache", "fasttyper"))
        p.mkdir(parents=True, exist_ok=True)

        with open(sfile, "w") as f:
            f.write("\n".join(words))

    return words


def generate_text(
    words,
    amount,
    capitalization_factor,
    punctuation_factor,
    sentence_mode,
    punctuation,
    sentence_ending,
):
    chosen_words = []

    new_sentence = True
    for _ in range(amount):
        word = choice(words)

        if sentence_mode and new_sentence:
            word = word.capitalize()
            new_sentence = False
        elif capitalization_factor and capitalization_factor / 100 > random():
            word = word.capitalize()

        if punctuation_factor and punctuation_factor / 100 > random():
            chosen_punctuation = choice(punctuation)
            word = "".join((word, chosen_punctuation))

        new_sentence = word[-1] in sentence_ending
        chosen_words.append(word)

    return " ".join(chosen_words)


def runner():
    parser = get_parser()

    parser.add_argument(
        "amount",
        type=str,
        default=ValueFromConfig("amount"),
        help="Amount of words or language name",
        nargs="?",
    )
    parser.add_argument(
        "language",
        type=str,
        default=ValueFromConfig("language"),
        help="Language",
        nargs="?",
    )
    parser.add_argument(
        "-t",
        "--time",
        type=float,
        default=ValueFromConfig("time"),
        help="Time limit of the test in seconds; a word count on the command line takes precedence over the config time",
        action="store",
    )
    parser.add_argument(
        "-w",
        "--words",
        type=int,
        default=ValueFromConfig("amount"),
        help="Amount of words, overrides the positional word count and the config amount (no effect with -t)",
        action="store",
    )
    parser.add_argument(
        "-H",
        "--highscores",
        nargs="?",
        const=True,
        default=None,
        metavar="FILTER",
        help="Show highscores (time/words; add 'misc' for the misc section), optionally filtered by a substring",
    )
    parser.add_argument(
        "-s",
        "--stats",
        action="store_true",
        help="Show overall typing stats and activity heatmap, then exit",
    )
    parser.add_argument(
        "-T",
        "--theme",
        default=ValueFromConfig("theme"),
        help="Color theme name ('list' previews them all)",
        action="store",
    )
    parser.add_argument(
        "-S",
        "--settings",
        action="store_true",
        help="Interactive setup wizard: theme, language, test mode, then save the config",
    )
    parser.add_argument(
        "-rc",
        "--random-capitalization",
        type=int,
        default=ValueFromConfig("random_capitalization"),
        help="Percent of randomally capitalized words",
        action="store",
    )
    parser.add_argument(
        "-rp",
        "--random-punctuation",
        type=int,
        default=ValueFromConfig("random_punctuation"),
        help="Percent of words that will have randomally appender punctuation at the end",
        action="store",
    )
    parser.add_argument(
        "-sm",
        "--sentence-mode",
        default=ValueFromConfig("sentence_mode"),
        help="Forces uppercase after sentence ending characters like dot or question mark and at the beggining of text",
        action="store_true",
    )
    parser.add_argument(
        "--punctuation",
        type=str,
        default=ValueFromConfig("punctuation"),
        help="List of all punctuation characters",
        action="store",
    )
    parser.add_argument(
        "--sentence-ending",
        type=str,
        default=ValueFromConfig("sentence_ending"),
        help="List of all punctuation characters that end sentence",
        action="store",
    )

    args = parser.parse_args()
    config = get_config(args.config)

    if args.highscores:
        highscores = load_highscores(config.get("highscores_datafile"))
        limit = config.get("highscores_limit")
        sections = ("time", "words", "misc")
        if args.highscores is True:
            sections = ("time", "words")
        elif args.highscores.lower() == "misc":
            sections = ("misc",)
        else:
            needle = args.highscores.lower()
            highscores = {
                key: entry
                for key, entry in highscores.items()
                if needle in key.lower()
            }
            limit = None
        print(render_highscores(highscores, limit=limit, sections=sections))
        return 0

    if args.stats:
        print(render_stats(config.get("summary_datafile")))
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
    amount = args.amount(config) if callable(args.amount) else args.amount
    language = args.language(config) if callable(args.language) else args.language
    language_given = not callable(args.language)
    amount_given = not callable(args.amount)

    if amount is not None and not isinstance(amount, int):
        if str(amount).lstrip("-").isdigit():
            amount = int(amount)
        elif not language_given:
            language = amount
            amount = None
            amount_given = False
        else:
            parser.error(f"argument amount: invalid int value: '{amount}'")

    if amount is None:
        amount = config.get("amount")

    words_arg = args.words(config) if callable(args.words) else args.words
    words_given = not callable(args.words)
    if words_given:
        if words_arg < 1:
            parser.error("argument -w/--words: must be at least 1")
        amount = words_arg

    time_limit = args.time(config) if callable(args.time) else args.time
    time_given = not callable(args.time)

    words = get_words(language)

    timed = time_limit is not None and time_limit > 0
    if (amount_given or words_given) and not time_given:
        timed = False

    if timed:
        config.configmap.setdefault(
            "stats_template",
            "wpm: {stats.wpm:0.2f}, time left: {stats.remaining_seconds:0.0f}s, {stats.pb_short}",
        )
        amount = max(25, int(time_limit * 6))

    session_records = []

    try:
        while True:
            rbuffer = generate_text(
                words,
                amount,
                random_capitalization,
                random_punctuation,
                sentence_mode,
                punctuation,
                sentence_ending,
            )
            initialize(
                config,
                rbuffer,
                args.unclutter_backspace,
                args.no_cursor,
                RuntimeConfig(
                    mode=RuntimeConfig.TIME if timed else RuntimeConfig.WORDS,
                    words=None if timed else amount,
                    language=language,
                    time=time_limit if timed else None,
                    random_capitalization=random_capitalization,
                    random_punctuation=random_punctuation,
                    sentence_mode=sentence_mode,
                    punctuation=punctuation,
                    sentence_ending=sentence_ending,
                ),
                tick=200 if timed else None,
                blocking=not timed,
                session_records=session_records,
            )
    except SystemExit:
        session_summary = render_session(session_records)
        if session_summary:
            print(session_summary)
        raise


if __name__ == "__main__":
    runner()
