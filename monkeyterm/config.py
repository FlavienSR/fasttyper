from . import themes


class Config:
    defaults = {
        "user_input_valid_color": 2,
        "user_input_invalid_color": 1,
        "reference_text_color": 8,
        "ghost_color": 240,
        "stats_template": "wpm: {stats.wpm:0.2f}, time: {stats.total_seconds:0.2f}s",
        "stats_color": 4,
        "stats_position": "top",
        "summary_datafile": "~/.cache/monkeyterm/datafile.csv",
        "highscores_datafile": "~/.cache/monkeyterm/highscores.json",
        "top_margin_percentage": 40,
        "left_margin_percentage": 35,
        "min_width": 80,
        "lines_on_screen": 3,
        "border": 1,
        "logo": " ~ Monkeyterm ~ ",
        "logo_color": 7,
        "resume_text": " press <Tab> to continue, <Ctrl>C to exit ",
        "resume_text_color": 8,
        "summary_template": (
            "wpm: {wpm:5.1f}   |   peak: {peak_wpm:5.1f}",
            "raw: {raw_wpm:5.1f}   |   peak: {peak_raw_wpm:5.1f}",
            "acc: {accuracy:5.1f}%  |   words: {correct_words}/{total_words}",
            "consistency: {consistency:5.1f}%  |   time: {total_seconds:5.1f}s",
            "pb: {pb_text}",
            "xp: {xp_text}",
            "graph: {graph_text}",
            "worst: {worst_text}",
        ),
        "summary_centered": True,
        "summary_color": 8,
        "summary_lines": 8,
        "summary_border": 0,
        "random_capitalization": 0,
        "random_punctuation": 0,
        "sentence_mode": False,
        "punctuation": ",.?!;:",
        "sentence_ending": ".?!",
        "amount": 25,
        "time": None,
        "language": "english",
        "no_cursor": False,
        "unclutter_backspace": False,
        "theme": "default",
        "background": None,
        "curses_background": None,
        "visible_words": "all",
        "read_ahead": None,
        "expert": False,
        "master": False,
        "blind_mode": False,
        "nospace": False,
        "zen": False,
        "quote_length": None,
        "weak_spots": False,
        "weakspots_datafile": "~/.cache/monkeyterm/weakspots.json",
        "weak_letters": None,
        "weak_words": False,
        "weakwords_datafile": "~/.cache/monkeyterm/weakwords.json",
        "daily_goal": 500,
        "ghost": False,
        "ghost_replay": True,
        "replays_datafile": "~/.cache/monkeyterm/replays.json",
        "cursor_style": "default",
        "progress_datafile": "~/.cache/monkeyterm/progress.json",
        "keyboard_layout": "qwerty",
        "highscores_limit": 5,
    }

    def __init__(self, configmap):
        self.theme_overrides = None
        self.theme_name = "default"
        theme = configmap.pop("theme", None)
        if theme:
            self.set_theme(theme)
        self.configmap = configmap

    def set_theme(self, name):
        self.theme_name = name
        self.theme_overrides = themes.get_theme_overrides(name)
        return self.theme_overrides is not None

    def get(self, key):
        if key in self.configmap:
            return self.configmap[key]
        if self.theme_overrides and key in self.theme_overrides:
            return self.theme_overrides[key]
        return self.defaults[key]
