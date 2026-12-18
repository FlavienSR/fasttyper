# Monkeyterm

![](doc/demo.gif)

A minimalistic terminal typing test with **timed tests**, **Monkeytype-compatible scoring** and **per-category highscores**.

## Description

Monkeyterm runs typing exercises in your terminal: it shows text, tracks every keystroke, and prints a summary with your speed, accuracy and words. Words come from [Monkeytype's](https://github.com/Miodec/monkeytype) word lists (cached in `~/.cache/monkeyterm/`), or from your own files and pipes.

Monkeyterm stays deliberately minimal and adds what matters in practice:

- timed tests (`-t 30`) with a live countdown, not only word counts
- scoring ported from Monkeytype's own implementation, so numbers are directly comparable with [monkeytype.com](https://monkeytype.com)
- highscores saved per category (`-t 15 french` vs `-t 30 french` vs words tests…) with a `monkeyterm -H` scoreboard and a trend sparkline per category
- interactive setup (`monkeyterm -S`): every setting on a single editable screen with a live theme preview, writes your config file
- optional word hiding (`visible_words`): show only the current word plus 0-3 upcoming words, monkeytype-style

## Installation

Needs Python 3.8+ and a terminal. The simplest way is [pipx](https://pipx.pypa.io) (or [uv](https://docs.astral.sh/uv/)) — it installs the app in its own isolated environment, no venv juggling:

```sh
pipx install git+https://github.com/FlavienSR/monkeyterm.git
```

To pin a release instead of tracking `main`:

```sh
pipx install git+https://github.com/FlavienSR/monkeyterm.git@v1.0.0
```

Upgrade with `pipx upgrade monkeyterm`, remove with `pipx uninstall monkeyterm`. With uv: `uv tool install git+https://github.com/FlavienSR/monkeyterm.git`. Plain pip inside a virtualenv works the same way: `pip install git+https://github.com/FlavienSR/monkeyterm.git`.

## Features

- **Word tests** — `monkeyterm -w 50 english_1k`, or just `monkeyterm french` (language alone works)
- **Timed tests** — `monkeyterm -t 30 french`: live countdown, automatic stop, summary and stats export behave exactly like word tests
- **Monkeytype scoring** — whole-word credit (one fault voids the word), correct prefix of an unfinished word counts in timed mode, raw rebuilt from word structure so `raw == wpm` at 100% accuracy
- **Per-second burst peaks** — `peak` is the best 1-second window of the session (net and raw), like the highest point of Monkeytype's graph
- **Consistency, graph, worst words** — Monkeytype's consistency stat, an ASCII sparkline of your wpm per second, and the slowest words of the test on the end screen
- **Fireworks on new PBs** — the end screen celebrates personal bests with a firework animation around the summary box (the box itself never moves); xp from the test *and* freshly unlocked achievements shows in the summary
- **Real-time wpm, even under a second** — wpm is computed from the actual elapsed time, no one-second floor: a `words 1` test shows your real speed (and real xp) even when it lasts 0.3 s
- **Live PB pacing** — your category record is shown in the stats line while you type
- **Session summary** — chain tests with `Tab`, and on exit get the session totals (tests, time, average, best)
- **Activity heatmap** — `monkeyterm -s` opens a three-page browser: **overview** (GitHub-style year heatmap, lifetime totals, current streak), **progression** (this week vs last week, wpm milestones, progression curve, level & daily challenge) and **keyboard** (your weakest keys drawn on your actual layout); `best wpm` there is your best **official** highscore (standard `time`/`words` categories), not a one-off from an exotic category. Piped output prints every page flat
- **Honest word score** — the summary counts what you actually typed: `words: 23/25`
- **Per-category highscores** — one record per mode/duration/language/modifier combination, displayed on the end screen and listable (and filterable) with `monkeyterm -H`
- **CSV stats export** — every finished test appends to `~/.cache/monkeyterm/datafile.csv`
- **Text modes** — type a file (`python3 -m monkeyterm file.txt`) or pipe anything in (`shuf -n20 /usr/share/dict/words | python3 -m monkeyterm`)
- **Text shaping** — random capitalization, random punctuation, sentence mode
- **Difficulty** — expert (`-e`) fails the test when a wrong word is submitted, master (`-m`) fails on a single wrong keypress, like monkeytype.com; a failed test shows its stats immediately with a `test failed` note and does not touch your highscores
- **Read ahead funbox** — `-ra easy|medium|hard` hides the untyped letters of the current word (easy), plus the next (medium) or next two (hard), so your eyes stay ahead of your fingers; typed letters stay visible
- **Quote mode** — `monkeyterm -q [short|medium|long|thicc]` types a random quote from Monkeytype's quote library (fetched once per language, then cached); its own `quote <length> <language>` highscore category
- **Zen mode** — `monkeyterm -z`: no text to type, write freely and watch your live wpm; `Esc` ends the test and shows your stats (Tab still chains another one); nothing touches your highscores
- **Weak spots** — `monkeyterm --weak-spots`: every finished test records how slow and how error-prone each letter is, and the next tests bias their words towards your worst letters; the stats line shows them (`weak: e,a,r`)
- **Weak words** — `monkeyterm --weak-words`: same idea at word level — your slowest and most fumbled words (kept in `weakwords.json`) come back far more often in the next tests; own highscore category (`weakwords` modifier)
- **Blind funbox** — `monkeyterm --blind`: typos are painted like valid input, so you can't see your mistakes (monkeytype's blind mode)
- **Nospace funbox** — `monkeyterm --nospace`: words are joined without spaces and the next word starts automatically as soon as one is complete
- **XP & levels** — every finished test earns xp (`wpm × accuracy² × minutes`); 15 level titles from turtle to warp speed, shown on the summary and in `monkeyterm -A`
- **66 achievements with xp rewards** — speed, accuracy, volume, streaks, personal bests, difficulty, funboxes, quotes, zen, daily challenges and more; unlocking one grants its xp on the spot (banner on the summary); `monkeyterm -A` opens a paginated browser, one page per family, with locked/unlocked state and rewards (piped output prints everything flat)
- **Daily challenge** — `monkeyterm -d`: 25 words seeded from the date and language, identical for the whole day, its own highscore category and a done/not-done status in the stats
- **Ghost PB** — `monkeyterm --ghost`: race a ghost cursor at your personal best pace; by default it replays the **actual keystroke rhythm** of the run that set the record (stored per category, `ghost_replay: false` for constant pace); a thin dim bar between words, an underline on letters, color tunable with `ghost_color`
- **Daily xp goal** — `daily_goal` (default 500, `0` disables): a progress bar in the progression page of `monkeyterm -s` with today's earned xp
- **Progression curve** — a `curve` page in `monkeyterm -s`: average wpm per day over the last 30 days, drawn as an ASCII line chart
- **Cursor shape** — `cursor_style`: `block`, `underline` or `bar` (needs the terminal caret visible, i.e. not `no_cursor`); restored on exit
- **Trend sparklines** — the leaderboard shows, next to each official record, a sparkline of your last ten wpm in that category, so you see whether you are progressing
- **Themes** — 23 built-in color themes (`dracula`, `nord`, `gruvbox`, `solarized`, `hacker`, `mono`, `serika`, `monokai`, `tokyonight`, `catppuccin`, `rosepine`, `kanagawa`, `everforest`, `onedark`, `synthwave84`, `nightfox`, `ayu`, `abyss`, `vercel`, `zenburn`, `paper`, `solarized_light`…), previewable with `monkeyterm -T list`, set with `-T` or `"theme"` in the config; each theme also sets the terminal background while a test runs (disable with `"background": false`, or force any color with `"background": "#rrggbb"`) and paints the game area itself, so light themes stay readable even on terminals that ignore background changes

## Prerequisites

- Python >= 3.8 (tested from 3.8 up to 3.15 — macOS and Linux)
- A terminal with curses support

## Installation

```bash
pip install git+https://github.com/FlavienSR/monkeyterm.git
```

Editable, for hacking on it:

```bash
git clone https://github.com/FlavienSR/monkeyterm
pip install -e ./monkeyterm
```

## Usage

```bash
monkeyterm                    # 25 words, english
monkeyterm -w 10              # 10 words, english
monkeyterm -w 50 english_1k   # 50 words, monkeytype's english_1k list
monkeyterm -t 30              # 30 seconds, english
monkeyterm -t 15 french       # 15 seconds, french
monkeyterm french             # language alone, default 25 words
monkeyterm -H                 # highscores table, no test
monkeyterm -H french          # only categories matching "french"
monkeyterm -s                 # lifetime stats + activity heatmap, no test
monkeyterm -S                 # interactive setup: arrows, live theme preview
monkeyterm -T list            # preview every color theme
monkeyterm -T dracula         # run with the dracula theme
monkeyterm -q medium          # random medium quote
monkeyterm -q short french    # random short quote in french
monkeyterm -z                 # zen mode: type freely, Esc to end
monkeyterm --weak-spots       # bias words towards your weak letters
monkeyterm --blind --nospace  # funboxes: hidden typos, no spaces
```

Options:

```
-t, --time SECONDS             time limit, overrides the word amount
-w, --words COUNT              word count, overrides the config amount (no effect with -t)
-rc, --random-capitalization   percent of randomly capitalized words
-rp, --random-punctuation      percent of words with appended punctuation
-sm, --sentence-mode           uppercase after sentence endings
-e, --expert                   fail the test when a wrong word is submitted
-m, --master                   fail the test on a single wrong keypress
-ra, --read-ahead LEVEL        hide the untyped current word(s): easy, medium, hard
--blind                        blind funbox: typos are not highlighted
--nospace                      nospace funbox: joined words, automatic advance
-q, --quote [LENGTH]           quote mode: short, medium, long or thicc
-z, --zen                      zen mode: free typing, Esc ends the test
-ws, --weak-spots              bias words towards your slowest, most error-prone letters
-ww, --weak-words              bias words towards the words you type slowest and fumble most
--punctuation CHARS            punctuation pool for -rp
--sentence-ending CHARS        characters that end a sentence for -sm
-c, --config FILE              config file (default ~/.config/monkeyterm/config.json)
-b, --unclutter-backspace      swap backspace / ctrl+backspace handling
-n, --no-cursor                hide the cursor
-H, --highscores [FILTER]      interactive leaderboard of the official sections (↑↓ browse, Enter all/top-N, Esc quit); -H misc browses the misc sub-sections; piped or filtered output is a plain table
-s, --stats                    interactive stats browser: overview, progression, keyboard (↑↓/←→ or 1-3, Esc quit); piped output is plain and full
-S, --settings                 single-screen setup (↑↓ select, ←→ change, Esc save)
-T, --theme NAME               color theme ('list' previews them all)
```

Keys:

| Key | Action |
| --- | ------ |
| `Tab` | abandon the test, start a new one |
| `Ctrl+C` | exit monkeyterm |
| `Backspace` | delete a character |
| `Ctrl+Backspace` | delete the whole word (use `-b` if your terminal swaps them) |
| `Esc` | in zen mode, end the test and show the summary |

Module mode (no word generator, text you provide):

```bash
python3 -m monkeyterm text.txt
fortune | python3 -m monkeyterm
```

## Scoring

The scoring is a port of Monkeytype's implementation (`calculateWpmAndRaw` and `countChars`), applied to both words and timed modes:

- **wpm** — a completed word is credited `len(word)` characters only if it is exactly correct, plus the space **between** correct words (never the one after the last word). A word with any fault counts zero. The word being typed when the timer ends credits its correct prefix as long as it contains no fault. `wpm = (word chars + spaces) / 5 / minutes`.
- **raw** — rebuilt from the typed word structure (typed lengths, spaces between completed words, extras), exactly like Monkeytype's `countChars`. Consequence: at 100% accuracy, `raw == wpm`.
- **accuracy** — keystroke-based: corrected mistakes still count against it, like on monkeytype.com.
- **peak** — best 1-second burst of the session, in net and raw flavors (`chars in the second × 12`).
- **consistency** — 100 minus the coefficient of variation of your per-second raw wpm: 100% means metronome-steady, low values mean stop-and-go typing.
- **worst words** — the slowest completed words of the test, with a `✗` marker on the ones you never got right (`worst: leave✗ 0.5s, some 0.4s`).

## Highscores

Every finished test is compared to the record of its **category** — the key combines mode, duration or word amount, language and active modifiers:

```
time 15 french
time 30 french
words 25 english
time 30 english sm
words 10 french rc=50%
time 30 french nospace
quote medium french
```

Records live in `~/.cache/monkeyterm/highscores.json` (path configurable via `highscores_datafile`), the record is shown **live in the stats line while you type** (`pb: 94.0`), the beaten record is announced on the end screen (`pb: new highscore! 94.0 wpm (old 93.8)`), and `monkeyterm -H` prints a compact leaderboard with the two standard sections — `time` (15/30/60/120 s) and `words` (10/25/50/100). Each official row carries a **trend sparkline** of your last ten wpm in that category (built from the CSV history), so a glance tells you whether you are progressing. Everything else (other durations/amounts, text mode, modifier variants like capitalization) lives in a `misc` section, shown with `monkeyterm -H misc`:

```
  time                                              1 record
  ──────────────────────────────────────────────────────────
   #  category          wpm     acc    raw  date
  ──────────────────────────────────────────────────────────
   1  time 15 french  110.6  100.0%  111.4  27/11/2026 15h52

  words                                             1 record
  ──────────────────────────────────────────────────────────
   #  category           wpm    acc    raw  date
  ──────────────────────────────────────────────────────────
   1  words 25 french  102.6  94.9%  125.0  27/11/2026 16h03
```

Sections are sorted by wpm (best first) and capped to the top 5 per section — a `+ N more` line tells you when entries are hidden. The standard sections only hold your preferred language (config `language`); everything else (modifier variants, difficulty runs, other languages, non-standard durations or amounts, text mode) lives in `misc`. On a terminal, `monkeyterm -H` opens the interactive leaderboard with the official sections only — pick one with the arrows, `Enter` toggles between the top-N and everything that fits the screen, `Esc` quits. `monkeyterm -H misc` opens the same selector over the misc sub-sections — `modifiers` (word-shaping variants and nospace), `difficulty` (expert/master runs), `quotes`, `other languages`, `custom` and `text`. Zen tests never write highscores. Piped output is a plain table, `monkeyterm -H <filter>` always shows every matching key, and `highscores_limit` (default `5`, `0` = unlimited) changes the cap.

When you exit after a run of tests, a session line wraps it up:

```
session: 5 tests in 2m 40s | avg wpm 91.2 | best 110.6 (time 15 french)
```

## Configuration

Monkeyterm reads `~/.config/monkeyterm/config.json` (JSON dict, all keys optional — pass another file with `-c`). Run `monkeyterm -S` for a single-screen editor: every setting with its current value, `↑↓` to select, `←→` to cycle the value, `Enter` to type a custom one (theme, language, duration, percents), `Esc` to save — the theme preview follows the selected theme live. Only changed keys are written. Priority is always: **explicit CLI argument > config file > defaults** — so `monkeyterm -w 10` runs a 10-word test even when `time` is set in the config, and `monkeyterm -t 60` overrides a config duration. Available keys and defaults:

| Key | Default | Description |
| --- | ------- | ----------- |
| `amount` | `25` | default word count |
| `time` | `null` | default time limit in seconds — a word count on the command line takes precedence, `-t` overrides it |
| `language` | `"english"` | default word list |
| `highscores_datafile` | `"~/.cache/monkeyterm/highscores.json"` | highscores storage |
| `background` | theme's | terminal background during tests (`false` disables, `"#rrggbb"` forces) |
| `curses_background` | theme's | 256-color index painted behind the game area (works on every terminal) |
| `visible_words` | `"all"` | upcoming words shown: `"all"`, `0` (current only), `1`, `2` or `3` — ignored in zen mode, which always shows your whole flow |
| `highscores_limit` | `5` | max rows per section in `monkeyterm -H` (`0` = show all) |
| `summary_datafile` | `"~/.cache/monkeyterm/datafile.csv"` | CSV stats export |
| `stats_template` | `"wpm: {stats.wpm:0.2f}, time: {stats.total_seconds:0.2f}s"` | in-test stats line (timed tests switch to a countdown with your PB unless you set this key) |
| `user_input_valid_color` | `2` | terminal color of valid input |
| `user_input_invalid_color` | `1` | terminal color of invalid input |
| `reference_text_color` | `8` | terminal color of the text to type |
| `stats_color` | `4` | terminal color of the in-test stats line |
| `stats_position` | `"top"` | `top` or bottom border for the stats line |
| `top_margin_percentage` | `40` | vertical position of the text box |
| `left_margin_percentage` | `35` | horizontal margins of the text box |
| `min_width` | `80` | minimum text box width |
| `lines_on_screen` | `3` | text lines displayed |
| `border` | `1` | draw the in-test border |
| `logo` / `logo_color` | `" ~ Monkeyterm ~ "` / `7` | summary header |
| `summary_template` | end-screen lines: wpm/raw/acc/consistency + `pb: {pb_text}`, `graph: {graph_text}`, `worst: {worst_text}` | end-screen lines (add `pb: {pb_text}` to show the highscore line) |
| `summary_lines` | `7` | end-screen box height |
| `summary_centered` | `true` | center the summary lines |
| `summary_color` / `summary_border` | `8` / `0` | summary style |
| `resume_text` / `resume_text_color` | `" press <Tab> to continue, <Ctrl>C to exit "` / `8` | hint on the summary border |
| `random_capitalization` | `0` | percent of capitalized words |
| `random_punctuation` | `0` | percent of words with punctuation |
| `punctuation` | `",.?!;:"` | punctuation pool |
| `sentence_mode` | `false` | uppercase after sentence endings |
| `sentence_ending` | `".?!"` | sentence-ending characters |
| `expert` | `false` | expert difficulty: fail the test when a wrong word is submitted with space |
| `master` | `false` | master difficulty: fail the test on a single wrong keypress (implies expert) |
| `read_ahead` | `null` | read ahead funbox: `"easy"`, `"medium"` or `"hard"` — hide the untyped letters of the current word(s) |
| `blind_mode` | `false` | blind funbox: typos painted like valid input |
| `nospace` | `false` | nospace funbox: joined words, the next word starts automatically |
| `quote_length` | `null` | quote mode by default: `"short"`, `"medium"`, `"long"` or `"thicc"` |
| `zen` | `false` | zen mode by default: free typing, `Esc` ends the test |
| `weak_spots` | `false` | bias words towards your slowest, most error-prone letters |
| `weak_words` | `false` | bias words towards the words you type slowest and fumble most (`--weak-words`) |
| `weakwords_datafile` | `"~/.cache/monkeyterm/weakwords.json"` | per-word weakness stats |
| `daily_goal` | `500` | daily xp goal shown as a progress bar in `monkeyterm -s` (`0` disables) |
| `ghost` | `false` | race a ghost cursor moving at your personal best pace (`--ghost`) — a thin bar between words, an underline on letters (letters keep their color) |
| `ghost_color` | `240` | color of the ghost bar (between words only) — 240 is a discreet dark grey; adjust to taste |
| `ghost_replay` | `true` | ghost races your recorded keystroke rhythm instead of a constant pace |
| `replays_datafile` | `"~/.cache/monkeyterm/replays.json"` | keystroke timelines of your record runs, per category |
| `cursor_style` | `"default"` | terminal caret shape: `block`, `underline` or `bar` (set it in `monkeyterm -S`; ignored with `no_cursor`) |
| `weakspots_datafile` | `"~/.cache/monkeyterm/weakspots.json"` | per-letter weakness stats |
| `no_cursor` | `false` | hide the cursor |
| `unclutter_backspace` | `false` | swap backspace handling |
| `theme` | `"default"` | color theme (`monkeyterm -T list` previews all 23) — individual colors below override the theme |
| `keyboard_layout` | `"qwerty"` | layout drawn by the weakest-keys page: `qwerty`, `azerty`, `qwertz`, `colemak` or `dvorak` — set yours in `monkeyterm -S` |

Color themes only set display colors; any explicit color key beats the theme. Priority: defaults < theme < user config < CLI.

Example — timed tests in French by default:

```json
{
  "time": 30,
  "language": "french",
  "no_cursor": true
}
```

## Data

- `~/.cache/monkeyterm/datafile.csv` — one row per finished test: `total_seconds`, `correct_chars`, `incorrect_chars`, `wpm`, `raw_wpm`, `accuracy`, `consistency`, `peak_*`, `mode` (`time` / `words` / `text` / `zen` / `quote`), `language`, `words`, `time`, the active modifiers (`random_capitalization`, `random_punctuation`, `sentence_mode`, `expert`, `master`, `nospace`…), timestamps. Older files are migrated in place (missing columns padded) on the next finished test
- `~/.cache/monkeyterm/highscores.json` — one entry per category: `wpm`, `acc`, `raw_wpm`, `date`
- `~/.cache/monkeyterm/<language>` — cached Monkeytype word lists
- `~/.cache/monkeyterm/quotes_<language>` — cached Monkeytype quotes (one JSON per language)
- `~/.cache/monkeyterm/weakspots.json` — per-letter weakness stats (samples, errors, seconds) feeding `--weak-spots`

## Development

```bash
git clone https://github.com/FlavienSR/monkeyterm
pip install -e ./monkeyterm
python3 -m monkeyterm --help
```

The package is a handful of small modules: `runner.py` (CLI + text generation), `buffer.py` (typing state, scoring), `stats.py` (metrics, bursts, consistency, CSV), `application.py` (lifecycle, highscore update), `interface.py` / `components.py` (curses rendering), `themes.py` (color themes, terminal background), `settings.py` (setup wizard), `weakspots.py` (per-letter weakness tracking), `highscores.py` (categories, storage, rendering), `report.py` (global stats, heatmap, session summary).

## Contributing

Issues and PRs are welcome on [FlavienSR/monkeyterm](https://github.com/FlavienSR/monkeyterm).

## Credits & License

Monkeyterm is based on [fasttyper](https://github.com/ickyicky/fasttyper) by [Piotr Domanski](https://github.com/ickyicky) — the base architecture and the demo above are his. Word lists come from [Monkeytype](https://github.com/Miodec/monkeytype). Score algorithms ported from Monkeytype's source.

Licensed under the [GNU GPL v3](LICENSE), like the original project.
