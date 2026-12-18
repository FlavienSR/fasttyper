import sys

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
        "curses_background": 235,
        "background": "#282a36",
        "user_input_valid_color": 84,
        "user_input_invalid_color": 203,
        "reference_text_color": 189,
        "stats_color": 141,
        "logo_color": 212,
        "resume_text_color": 141,
        "summary_color": 141,
    },
    "nord": {
        "curses_background": 234,
        "background": "#2e3440",
        "user_input_valid_color": 108,
        "user_input_invalid_color": 174,
        "reference_text_color": 189,
        "stats_color": 110,
        "logo_color": 110,
        "resume_text_color": 110,
        "summary_color": 110,
    },
    "gruvbox": {
        "curses_background": 235,
        "background": "#282828",
        "user_input_valid_color": 142,
        "user_input_invalid_color": 167,
        "reference_text_color": 223,
        "stats_color": 179,
        "logo_color": 172,
        "resume_text_color": 179,
        "summary_color": 179,
    },
    "solarized": {
        "curses_background": 234,
        "background": "#002b36",
        "user_input_valid_color": 70,
        "user_input_invalid_color": 160,
        "reference_text_color": 245,
        "stats_color": 33,
        "logo_color": 37,
        "resume_text_color": 33,
        "summary_color": 33,
    },
    "hacker": {
        "curses_background": 16,
        "background": "#000000",
        "user_input_valid_color": 46,
        "user_input_invalid_color": 196,
        "reference_text_color": 22,
        "stats_color": 34,
        "logo_color": 40,
        "resume_text_color": 34,
        "summary_color": 46,
    },
    "mono": {
        "curses_background": 16,
        "background": "#000000",
        "user_input_valid_color": 255,
        "user_input_invalid_color": 239,
        "reference_text_color": 250,
        "stats_color": 244,
        "logo_color": 250,
        "resume_text_color": 244,
        "summary_color": 252,
    },
    "serika": {
        "curses_background": 236,
        "background": "#323437",
        "user_input_valid_color": 178,
        "user_input_invalid_color": 167,
        "reference_text_color": 253,
        "stats_color": 241,
        "logo_color": 178,
        "resume_text_color": 241,
        "summary_color": 178,
    },
    "monokai": {
        "curses_background": 235,
        "background": "#272822",
        "user_input_valid_color": 148,
        "user_input_invalid_color": 197,
        "reference_text_color": 231,
        "stats_color": 241,
        "logo_color": 197,
        "resume_text_color": 241,
        "summary_color": 197,
    },
    "tokyonight": {
        "curses_background": 234,
        "background": "#1a1b26",
        "user_input_valid_color": 110,
        "user_input_invalid_color": 204,
        "reference_text_color": 189,
        "stats_color": 60,
        "logo_color": 110,
        "resume_text_color": 60,
        "summary_color": 110,
    },
    "catppuccin": {
        "curses_background": 234,
        "background": "#1e1e2e",
        "user_input_valid_color": 140,
        "user_input_invalid_color": 211,
        "reference_text_color": 189,
        "stats_color": 245,
        "logo_color": 140,
        "resume_text_color": 245,
        "summary_color": 140,
    },
    "rosepine": {
        "curses_background": 234,
        "background": "#191724",
        "user_input_valid_color": 139,
        "user_input_invalid_color": 204,
        "reference_text_color": 188,
        "stats_color": 243,
        "logo_color": 139,
        "resume_text_color": 243,
        "summary_color": 139,
    },
    "kanagawa": {
        "curses_background": 234,
        "background": "#1f1f28",
        "user_input_valid_color": 110,
        "user_input_invalid_color": 168,
        "reference_text_color": 187,
        "stats_color": 243,
        "logo_color": 110,
        "resume_text_color": 243,
        "summary_color": 110,
    },
    "everforest": {
        "curses_background": 237,
        "background": "#2d353b",
        "user_input_valid_color": 108,
        "user_input_invalid_color": 168,
        "reference_text_color": 187,
        "stats_color": 244,
        "logo_color": 108,
        "resume_text_color": 244,
        "summary_color": 108,
    },
    "onedark": {
        "curses_background": 236,
        "background": "#282c34",
        "user_input_valid_color": 74,
        "user_input_invalid_color": 168,
        "reference_text_color": 145,
        "stats_color": 241,
        "logo_color": 74,
        "resume_text_color": 241,
        "summary_color": 74,
    },
    "synthwave84": {
        "curses_background": 234,
        "background": "#262335",
        "user_input_valid_color": 213,
        "user_input_invalid_color": 203,
        "reference_text_color": 231,
        "stats_color": 103,
        "logo_color": 86,
        "resume_text_color": 103,
        "summary_color": 213,
    },
    "nightfox": {
        "curses_background": 234,
        "background": "#192330",
        "user_input_valid_color": 110,
        "user_input_invalid_color": 168,
        "reference_text_color": 253,
        "stats_color": 74,
        "logo_color": 110,
        "resume_text_color": 74,
        "summary_color": 110,
    },
    "ayu": {
        "curses_background": 233,
        "background": "#0b0e14",
        "user_input_valid_color": 215,
        "user_input_invalid_color": 204,
        "reference_text_color": 152,
        "stats_color": 241,
        "logo_color": 215,
        "resume_text_color": 241,
        "summary_color": 215,
    },
    "abyss": {
        "curses_background": 16,
        "background": "#000c18",
        "user_input_valid_color": 81,
        "user_input_invalid_color": 203,
        "reference_text_color": 188,
        "stats_color": 110,
        "logo_color": 110,
        "resume_text_color": 110,
        "summary_color": 110,
    },
    "vercel": {
        "curses_background": 16,
        "background": "#000000",
        "user_input_valid_color": 255,
        "user_input_invalid_color": 196,
        "reference_text_color": 250,
        "stats_color": 33,
        "logo_color": 255,
        "resume_text_color": 250,
        "summary_color": 255,
    },
    "zenburn": {
        "curses_background": 237,
        "background": "#3f3f3f",
        "user_input_valid_color": 108,
        "user_input_invalid_color": 174,
        "reference_text_color": 187,
        "stats_color": 223,
        "logo_color": 223,
        "resume_text_color": 244,
        "summary_color": 223,
    },
    "paper": {
        "curses_background": 230,
        "background": "#f4ecd8",
        "user_input_valid_color": 2,
        "user_input_invalid_color": 1,
        "reference_text_color": 0,
        "stats_color": 0,
        "logo_color": 0,
        "resume_text_color": 0,
        "summary_color": 0,
    },
    "solarized_light": {
        "curses_background": 230,
        "background": "#fdf6e3",
        "user_input_valid_color": 2,
        "user_input_invalid_color": 1,
        "reference_text_color": 0,
        "stats_color": 4,
        "logo_color": 4,
        "resume_text_color": 0,
        "summary_color": 0,
    },
}


def is_light_color(hex_color):
    if not hex_color or not hex_color.startswith("#") or len(hex_color) != 7:
        return False

    red, green, blue = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue > 140


def _cube_level(channel):
    levels = (0, 95, 135, 175, 215, 255)
    return min(range(6), key=lambda i: abs(levels[i] - channel))


def hex_to_index(hex_color):
    """Nearest xterm-256 palette index for a hex color."""
    if not hex_color or not hex_color.startswith("#") or len(hex_color) != 7:
        return 16

    red, green, blue = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    spread = max(red, green, blue) - min(red, green, blue)

    if spread < 16:
        value = max(red, green, blue)
        if value <= 4:
            return 16
        if value >= 248:
            return 231
        return 232 + round((value - 8) / 10)

    return 16 + 36 * _cube_level(red) + 6 * _cube_level(green) + _cube_level(blue)


def index_to_hex(index):
    """Hex color of a standard xterm-256 palette index."""
    if not 16 <= index <= 255:
        return None

    if index >= 232:
        value = 8 + (index - 232) * 10
        return f"#{value:02x}{value:02x}{value:02x}"

    index -= 16
    levels = (0, 95, 135, 175, 215, 255)
    red, green, blue = (
        levels[index // 36],
        levels[(index // 6) % 6],
        levels[index % 6],
    )
    return f"#{red:02x}{green:02x}{blue:02x}"


def theme_names():
    return sorted(THEMES)


def get_theme_overrides(name):
    return THEMES.get(name)


def set_terminal_background(color):
    if color:
        sys.stdout.write(f"\033]11;{color}\a")
        sys.stdout.flush()


def reset_terminal_background():
    sys.stdout.write("\033]111\a")
    sys.stdout.flush()
