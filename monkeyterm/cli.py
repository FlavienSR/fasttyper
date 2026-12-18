from .application import Application
from .interface import Interface
from .components import (
    TextBox,
    Summary,
)
from .listener import Listener
from .buffer import Buffer
from .config import Config
from .stats import Stats
from . import themes
from curses import wrapper
import os
import argparse
import json
import shutil


def migrate_legacy_files():
    home = os.path.expanduser("~")
    for legacy, new in (
        (".config/fasttyper", ".config/monkeyterm"),
        (".cache/fasttyper", ".cache/monkeyterm"),
    ):
        old_path = os.path.join(home, legacy)
        new_path = os.path.join(home, new)
        if not os.path.isdir(old_path):
            continue
        os.makedirs(new_path, exist_ok=True)
        for name in os.listdir(old_path):
            src = os.path.join(old_path, name)
            dst = os.path.join(new_path, name)
            if os.path.exists(dst):
                continue
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)


class RuntimeConfig:
    WORDS = "words"
    TEXT = "text"
    TIME = "time"

    def __init__(
        self,
        words=None,
        language=None,
        mode=None,
        time=None,
        random_capitalization=None,
        random_punctuation=None,
        sentence_mode=None,
        punctuation=None,
        sentence_ending=None,
        expert=None,
        master=None,
        read_ahead=None,
        nospace=None,
        weak_words=None,
        zen=False,
        quote_length=None,
    ):
        self.words = words
        self.language = language
        self.mode = mode
        self.time = time
        self.random_capitalization = random_capitalization
        self.random_punctuation = random_punctuation
        self.sentence_mode = sentence_mode
        self.punctuation = punctuation
        self.sentence_ending = sentence_ending
        self.expert = expert
        self.master = master
        self.read_ahead = read_ahead
        self.nospace = nospace
        self.weak_words = weak_words
        self.zen = zen
        self.quote_length = quote_length


def get_config(config_path):
    try:
        with open(os.path.expanduser(config_path)) as f:
            configmap = json.load(f)
    except FileNotFoundError:
        configmap = {}

    config = Config(configmap)
    return config


def initialize(
    config,
    rbuffer,
    backspace_debug,
    no_cursor,
    runtime_config,
    tick=None,
    blocking=True,
    session_records=None,
):
    os.environ.setdefault("ESCDELAY", "25")
    migrate_legacy_files()

    if isinstance(config, str):
        config = get_config(config)

    backspace_debug = (
        backspace_debug(config) if callable(backspace_debug) else backspace_debug
    )
    no_cursor = no_cursor(config) if callable(no_cursor) else no_cursor

    text_box = TextBox(config)
    summary = Summary(config)
    stats = Stats(runtime_config)

    buffer = Buffer(rbuffer, text_box, stats)

    listener = Listener(
        backspace_debug,
        blocking=blocking,
        zen=getattr(runtime_config, "zen", False),
    )
    application = Application(
        listener, buffer, config, session_records=session_records
    )

    interface = Interface(
        application,
        [
            text_box,
        ],
        [
            summary,
        ],
        no_cursor,
        tick,
    )
    background_index = config.get("curses_background")
    if background_index is None:
        background_hex = config.get("background")
        if background_hex:
            background_index = themes.hex_to_index(background_hex)
    if background_index is not None:
        themes.set_terminal_background(themes.index_to_hex(background_index))
    try:
        wrapper(interface)
        application.exit()
    finally:
        themes.reset_terminal_background()


def get_parser(epilog=None, formatter_class=None):
    parser = argparse.ArgumentParser(
        epilog=epilog,
        formatter_class=formatter_class or argparse.HelpFormatter,
    )
    parser.add_argument(
        "-c",
        "--config",
        metavar="FILE",
        help="configuration file",
        default="~/.config/monkeyterm/config.json",
    )
    parser.add_argument(
        "-b",
        "--unclutter-backspace",
        action="store_true",
        help="treat ctrl+backspace as a plain backspace",
        default=ValueFromConfig("unclutter_backspace"),
    )
    parser.add_argument(
        "-n",
        "--no-cursor",
        action="store_true",
        help="hide the cursor",
        default=ValueFromConfig("no_cursor"),
    )
    return parser


class ValueFromConfig:
    def __init__(self, key):
        self.key = key

    def __call__(self, config):
        return config.get(self.key)
