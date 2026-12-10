THEMES = {
    "default": {
        "user_input_valid_color": 2,
        "user_input_invalid_color": 1,
        "reference_text_color": 8,
        "stats_color": 4,
        "logo_color": 7,
        "resume_text_color": 8,
        "summary_color": 8,
    },
    "dracula": {
        "user_input_valid_color": 84,
        "user_input_invalid_color": 203,
        "reference_text_color": 189,
        "stats_color": 141,
        "logo_color": 212,
        "resume_text_color": 141,
        "summary_color": 141,
    },
    "nord": {
        "user_input_valid_color": 108,
        "user_input_invalid_color": 174,
        "reference_text_color": 189,
        "stats_color": 110,
        "logo_color": 110,
        "resume_text_color": 110,
        "summary_color": 110,
    },
    "gruvbox": {
        "user_input_valid_color": 142,
        "user_input_invalid_color": 167,
        "reference_text_color": 223,
        "stats_color": 179,
        "logo_color": 172,
        "resume_text_color": 179,
        "summary_color": 179,
    },
    "solarized": {
        "user_input_valid_color": 70,
        "user_input_invalid_color": 160,
        "reference_text_color": 245,
        "stats_color": 33,
        "logo_color": 37,
        "resume_text_color": 33,
        "summary_color": 33,
    },
    "hacker": {
        "user_input_valid_color": 46,
        "user_input_invalid_color": 196,
        "reference_text_color": 22,
        "stats_color": 34,
        "logo_color": 40,
        "resume_text_color": 34,
        "summary_color": 46,
    },
    "mono": {
        "user_input_valid_color": 255,
        "user_input_invalid_color": 239,
        "reference_text_color": 250,
        "stats_color": 244,
        "logo_color": 250,
        "resume_text_color": 244,
        "summary_color": 252,
    },
}


def theme_names():
    return sorted(THEMES)


def get_theme_overrides(name):
    return THEMES.get(name)
