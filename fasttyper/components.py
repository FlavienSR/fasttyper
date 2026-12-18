import curses
import math
import random
import time

from .highscores import highscore_text
from .report import format_worst_words, sparkline


class WindowComponent:
    """
    Basic text component printing inside window
    """

    def __init__(self, config):
        self._window = None
        self._height = None
        self._width = None
        self._begin_x = None
        self._begin_y = None
        self.interface = None

        self.cursor_x, self.cursor_y = 0, 0

    def set_interface(self, interface):
        self.interface = interface

    def update_size(self, height, width, begin_x, begin_y):
        self._height = height
        self._width = width
        self._begin_x = begin_x
        self._begin_y = begin_y

    def init_window(self):
        self._window = curses.newwin(
            self._height,
            self._width,
            self._begin_y,
            self._begin_x,
        )
        if getattr(self.interface, "background_pair", None):
            self._window.bkgd(" ", self.interface.background_pair)

    def set_box(self, i):
        color = self.config.get("summary_color")
        attr = curses.color_pair(self.interface.normalize_color(color) + 1)
        self._window.attron(attr)
        self._window.box(i, i)
        self._window.attroff(attr)

    def paint_text(self, row, col, text, color):
        color = self.interface.normalize_color(color)
        self._window.addstr(row, col, text, curses.color_pair(color + 1))

    def move(self, x, y):
        self._window.move(x, y)

    def paint(self, screen, application):
        pass

    def refresh(self):
        self._window.refresh()

    def update_cursor(self):
        self.cursor_x = self.current_line
        past_words = self.lines[self.current_line][: self.word_index]
        self.cursor_y = (
            sum([len(w) for w in past_words])
            + len(past_words)
            + self.buffer.current_char
        )


class BorderedBox(WindowComponent):
    """
    Adds border to WindowComponent
    """

    def __init__(self, config, height, border):
        super().__init__(config)
        self.maxy, self.maxx = None, None
        self.config = config

        self.pos_y = config.get("top_margin_percentage") / 100
        self.pos_x = config.get("left_margin_percentage") / 100
        self.min_width = config.get("min_width")
        self.height = height
        self.border = border
        self.width = None
        self.application = None

    def paint_text(self, row, col, text, color):
        color = self.interface.normalize_color(color)
        self._window.addstr(row + 1, col + 1, text, curses.color_pair(color + 1))

    def paint_text_attr(self, row, col, text, color, attr):
        color = self.interface.normalize_color(color)
        self._window.addstr(
            row + 1, col + 1, text, curses.color_pair(color + 1) | attr
        )

    def move(self, x, y):
        super().move(x + 1, y + 1)

    def init(self, screen, application):
        self.application = application
        self.width = int(self.maxx * (1 - 2 * self.pos_x))

        pos_x = int(self.pos_x * self.maxx) - 1
        pos_y = int(self.pos_y * self.maxy) - 1

        if self.width < self.min_width:
            width = min(self.maxx - 2, self.min_width)
            self.width = width
            pos_x = int(max(0, (self.maxx - width) / 2 - 1))

        self.update_size(
            self.height + 2,
            self.width + 2,
            pos_x,
            pos_y,
        )
        self.init_window()
        self.set_box(self.border)

        screen.refresh()


class BorderWithImprintedStats(BorderedBox):
    """
    Imprints stats on one of borders
    """

    def __init__(self, config):
        super().__init__(config, config.get("lines_on_screen"), config.get("border"))

        self.stats_template = config.get("stats_template").replace("\n", " ")
        self.stats_color = config.get("stats_color")
        self.stats_row = -1 if config.get("stats_position") == "top" else self.height

    def paint_stats(self):
        text = self.stats_template.format(stats=self.application.buffer.stats)
        weak = self.config.get("weak_letters")
        if weak:
            text += f", weak: {weak}"
        if len(text) < self.width - 2:
            self.paint_text(
                self.stats_row,
                2,
                text + " " * (self.width - 2 - len(text)),
                self.stats_color,
            )


class BufferDependentComponent(BorderWithImprintedStats):
    """
    Adds content source from buffer
    """

    def __init__(self, config):
        super().__init__(config)

        self.buffered_lines = 0
        self.buffer = None
        self.last_hidden_word = 0
        self.lines = [[] for _ in range(self.height)]
        self.should_repaint = [False for _ in range(self.height)]
        self.historical_lines = []

        from .buffer import CharType

        self.chtype_mapper = {
            CharType.valid: config.get("user_input_valid_color"),
            CharType.invalid: config.get("user_input_invalid_color"),
            CharType.reference: config.get("reference_text_color"),
        }
        self.reference_type = CharType.reference

        if config.get("blind_mode"):
            self.chtype_mapper[CharType.invalid] = config.get(
                "user_input_valid_color"
            )
        self.nospace = bool(config.get("nospace"))

        self.current_word_idx = 0
        self.current_line, self.word_index = 0, 0
        self.ghost = bool(config.get("ghost"))
        self.ghost_color = config.get("ghost_color")
        self.ghost_replay = bool(config.get("ghost_replay"))

        visible_words = config.get("visible_words")
        self.visible_limit = (
            None if visible_words in (None, "all") else int(visible_words)
        )

        self.read_ahead_window = {
            "easy": 0,
            "medium": 1,
            "hard": 2,
        }.get(config.get("read_ahead"))

        self.prefered_line = min(self.height - 1, int(((self.height - 1) / 2)))

    def set_buffer(self, buffer):
        self.buffer = buffer

    def sep(self):
        return 0 if self.nospace else 1

    def clip(self, word):
        if self.width and len(word) > self.width:
            return word[: self.width - 1]
        return word

    def line_len(self, index):
        spaces = self.sep() * max(len(self.lines[index]) - 1, 0)
        return sum([len(w) for w in self.lines[index]]) + spaces

    def update_cursor(self):
        self.cursor_x = self.current_line
        past_words = self.lines[self.current_line][: self.word_index]
        cursor_y = (
            sum([len(w) for w in past_words])
            + len(past_words) * self.sep()
            + self.buffer.current_char
        )
        if self.width:
            cursor_y = min(cursor_y, self.width - 1)
        self.cursor_y = cursor_y

    def paint_line(self, line_nr):
        self.move(line_nr, 0)
        self._window.clrtoeol()

        base = self.last_hidden_word + sum(
            [len(line) for line in self.lines[:line_nr]]
        )
        pos = 0

        for i, word in enumerate(self.lines[line_nr]):
            word_index = base + i

            if (
                self.visible_limit is not None
                and not self.buffer.zen
                and word_index > self.current_word_idx + self.visible_limit
            ):
                break

            hide_untyped = (
                self.read_ahead_window is not None
                and self.buffer.stats.started
                and self.current_word_idx
                <= word_index
                <= self.current_word_idx + self.read_ahead_window
            )

            for c in word:
                if hide_untyped and c[1] == self.reference_type:
                    pos += 1
                    continue

                self.paint_text(line_nr, pos, c[0], self.chtype_mapper[c[1]])
                pos += 1

            if i != len(self.lines[line_nr]):
                if not self.nospace:
                    self.paint_text(line_nr, pos, " ", 0)
                    pos += 1

    def fill_lines(self):
        placed = self.last_hidden_word + sum(len(line) for line in self.lines)
        line_nr = 0
        for index in range(self.height - 1, -1, -1):
            if self.lines[index]:
                line_nr = index
                break

        for i in range(placed, self.buffer.total_words):
            word = self.clip(self.buffer.get_word(i))

            if self.line_len(line_nr) + len(word) + self.sep() > self.width:
                line_nr += 1

                if line_nr >= self.height:
                    break

            self.lines[line_nr].append(word)
            self.should_repaint[line_nr] = True

        self.buffered_lines = self.height

    def reorganize_words(self, line_nr=None, move_active=False):
        move_active = move_active or line_nr is None
        line_nr = line_nr or self.current_line

        self.should_repaint[line_nr] = True
        if line_nr + 1 < self.height:
            self.should_repaint[line_nr + 1] = True

        should_organize_next = False

        while self.line_len(line_nr) > self.width:
            last_word = self.lines[line_nr][-1]
            self.lines[line_nr] = self.lines[line_nr][:-1]

            if line_nr + 1 < self.height:
                self.lines[line_nr + 1] = [last_word] + self.lines[line_nr + 1]
                if self.line_len(line_nr + 1) > self.width:
                    should_organize_next = True

        if move_active and self.word_index >= len(self.lines[self.current_line]):
            self.word_index = 0
            self.current_line += 1

        if should_organize_next:
            self.reorganize_words(line_nr + 1, move_active)

    def lines_to_paint(self):
        result = {self.current_line}

        if self.read_ahead_window:
            for offset in range(1, self.read_ahead_window + 2):
                if self.current_line + offset < self.height:
                    result.add(self.current_line + offset)

        if any(self.should_repaint):
            result.update(i for i in range(self.height) if self.should_repaint[i])
            self.should_repaint = [False for _ in range(self.height)]

        return result

    def shift_lines_up(self):
        self.historical_lines.append(self.lines[0])
        self.last_hidden_word += len(self.lines[0])
        self.lines = self.lines[1:]
        self.lines.append([])

        self.should_repaint = [True for _ in range(self.height)]
        self.current_line -= 1
        self.buffered_lines -= 1

    def shift_lines_down(self):
        """
        Load historical lines and boom
        """
        self.lines = [self.historical_lines[-1]] + self.lines[:-1]
        self.historical_lines = self.historical_lines[:-1]
        self.last_hidden_word -= len(self.lines[0])

        self.should_repaint = [True for _ in range(self.height)]
        self.current_line += 1

    def update_current_word(self, word_index):
        """
        This is called by buffer. It signals that user changed its state.

        First, active word is updated. It changes on added char or deleted word.
        """

        line = self.lines[self.current_line]
        while len(line) <= self.word_index:
            line.append(self.clip(self.buffer.get_word(self.current_word_idx)))

        old_len = len(self.lines[self.current_line][self.word_index])
        self.lines[self.current_line][self.word_index] = self.clip(
            self.buffer.get_word(self.current_word_idx)
        )
        new_len = len(self.lines[self.current_line][self.word_index])

        if old_len != new_len and self.line_len(self.current_line) > self.width:
            self.reorganize_words()

        while word_index > self.current_word_idx:
            self.word_index += 1

            if self.word_index >= len(self.lines[self.current_line]):
                self.word_index = 0
                self.current_line += 1

            self.current_word_idx += 1

            self.lines[self.current_line][self.word_index] = self.clip(
                self.buffer.get_word(self.current_word_idx)
            )

        while word_index < self.current_word_idx:
            self.word_index -= 1

            if self.word_index == -1:
                self.current_line -= 1
                self.word_index = len(self.lines[self.current_line]) - 1

            self.current_word_idx -= 1

            self.lines[self.current_line][self.word_index] = self.clip(
                self.buffer.get_word(self.current_word_idx)
            )

        while (
            self.current_line > self.prefered_line or self.current_line == self.height
        ):
            self.shift_lines_up()
        while (
            self.current_line < self.prefered_line or self.current_line < 0
        ) and self.last_hidden_word > 0:
            self.shift_lines_down()

        self.update_cursor()


class TextBox(BufferDependentComponent):
    """
    Calls all inherited paint functions and inits windows
    """

    def __init__(self, config):
        super().__init__(config)

    def _ghost_position(self, offset):
        sep = self.sep()
        remaining = offset

        for line_nr, line in enumerate(self.lines):
            col = 0
            for word_index, word in enumerate(line):
                if remaining < len(word):
                    return line_nr, col + remaining, word[remaining][0], word[remaining][1]
                remaining -= len(word)
                col += len(word)
                if word_index != len(line) - 1:
                    if sep and remaining == 0:
                        return line_nr, col, " ", None
                    remaining -= sep
                    col += sep
        return None

    def _paint_ghost(self, application):
        if not self.ghost:
            return

        stats = self.buffer.stats
        if not stats.pb_wpm or not stats.started or stats.stop_dtime:
            return

        replay = self.ghost_replay and getattr(application, "ghost_replay", None)
        if replay:
            elapsed = stats.elapsed_seconds
            offset = 0
            for seconds, chars in replay:
                if seconds <= elapsed:
                    offset = chars
                else:
                    break
        else:
            offset = int(stats.pb_wpm * 5 / 60 * stats.elapsed_seconds)
        position = self._ghost_position(offset)
        if position is None:
            return

        line_nr, col, ch, char_type = position
        if ch == " ":
            self.paint_text_attr(line_nr, col, "▏", self.ghost_color, curses.A_DIM)
        else:
            color = self.chtype_mapper.get(
                char_type, self.chtype_mapper[self.reference_type]
            )
            self.paint_text_attr(line_nr, col, ch, color, curses.A_UNDERLINE)

    def paint(self, screen, application):
        if self._window is None:
            self.maxy, self.maxx = screen.getmaxyx()
            self.init(screen, application)

        self.fill_lines()

        self.paint_stats()

        for line in self.lines_to_paint():
            self.paint_line(line)

        self._paint_ghost(application)

        self.move(self.cursor_x, self.cursor_y)
        self.refresh()


class Summary(BorderedBox):
    """
    Displays summary
    """

    FIREWORK_DURATION = 3.2
    SPARK_CHARS = "*✦·•+"

    def __init__(self, config):
        super().__init__(
            config, config.get("summary_lines"), config.get("summary_border")
        )
        self.logo = config.get("logo")
        self.logo_color = config.get("logo_color")
        self.resume_text = config.get("resume_text")
        self.resume_text_color = config.get("resume_text_color")
        self.template = config.get("summary_template")
        self.color = config.get("summary_color")
        self.centered = config.get("summary_centered")
        self.valid_color = config.get("user_input_valid_color")
        self.stats_color = config.get("stats_color")
        self.particles = []
        self.anim_start = None
        self.animating = False
        self._screen_dirty = False
        self._last_frame = None
        self.text_offset = 0

    def paint_logo(self):
        if len(self.logo) <= self.width:
            self.paint_text(
                -1, (self.width - len(self.logo)) // 2, self.logo, self.logo_color
            )

    def paint_resume_text(self, application):
        text = self.resume_text
        failure = getattr(application, "failure", None)
        motivation = getattr(application, "motivation", None) or {}
        color = self.resume_text_color

        if failure:
            text = f" test failed ({failure}) - <Tab> retry, <Ctrl>C exit "
        elif motivation.get("celebrate"):
            text = " ✦ new personal best ✦ <Tab> continue, <Ctrl>C exit "
            if motivation.get("new_achievements"):
                count = len(motivation["new_achievements"])
                text = (
                    f" ✦ new personal best ✦ {count} achievement"
                    + ("s" if count > 1 else "")
                    + " unlocked ✦ <Tab> continue, <Ctrl>C exit "
                )
            color = self.valid_color
        elif motivation.get("new_achievements"):
            fresh = motivation["new_achievements"]
            spec = fresh[0]
            text = (
                f" ✦ achievement unlocked: {spec['name']} "
                f"(+{spec['xp']} xp) "
            )
            if len(fresh) > 1:
                text += f"(+{len(fresh) - 1} more) "
            color = self.valid_color
        elif motivation.get("near_miss"):
            text = f" {motivation['near_miss']} <Tab> continue, <Ctrl>C exit "
            color = self.stats_color

        if len(text) <= self.width:
            self.paint_text(
                self.height,
                (self.width - len(text)) // 2,
                text,
                color,
            )

    def paint_stats(self, application):
        record = application.buffer.stats.produce_record(for_csv=True)
        stats = application.buffer.stats
        record["pb_text"] = highscore_text(application.highscore)
        record["graph_text"] = sparkline(stats.per_second_net_wpm)
        record["worst_text"] = format_worst_words(stats.slowest_words[:3])
        motivation = getattr(application, "motivation", None) or {}
        gained = motivation.get("xp_gain", 0) + motivation.get("achievement_xp", 0)
        if gained:
            record["xp_text"] = (
                f"level {motivation['level']} {motivation['level_title']} "
                f"(+{gained} xp)"
            )
        else:
            record["xp_text"] = "level {} {}".format(
                motivation.get("level", 1), motivation.get("level_title", "turtle")
            )
        zen = getattr(stats.runtime_config, "zen", False)
        lines = [
            line.format_map(record)
            for line in self.template
            if not (zen and line.startswith("pb:"))
        ]
        max_l = max((len(l) for l in lines))

        if max_l > self.width:
            return

        self.text_offset = max(0, self.height - len(lines))
        for i, text in enumerate(lines):
            offset = 0
            if self.centered:
                if "|" in text:
                    offset = self.width // 2 - len(text.split("|")[0]) - 1
                else:
                    offset = (self.width - len(text)) // 2
            if offset < 0 or offset + len(text) > self.width:
                continue
            self.paint_text(self.text_offset + i, offset, text, self.color)

    def _spawn_rocket(self, elapsed):
        x0, y0 = self._begin_x, self._begin_y
        x1, y1 = x0 + self._width, y0 + self._height
        top_zone = max(y0 - 2.0, 1.0)
        bottom_zone = self.maxy - (y1 + 2.0)

        side = random.random() < 0.7
        left_width = x0 - 3.0
        right_width = self.maxx - (x1 + 4.0)

        if side and (left_width > 2 or right_width > 2):
            if left_width > 2 and (right_width <= 2 or random.random() < 0.5):
                x = random.uniform(1.0, left_width)
            else:
                x = random.uniform(x1 + 3.0, self.maxx - 2.0)
            target_y = random.uniform(1.0, max(2.0, self.maxy - 3.0))
        elif bottom_zone > 2:
            x = random.uniform(3.0, max(4.0, self.maxx - 4.0))
            target_y = random.uniform(y1 + 1.5, float(self.maxy - 2))
        else:
            x = random.uniform(3.0, max(4.0, self.maxx - 4.0))
            target_y = random.uniform(1.0, max(2.0, top_zone))

        self.particles.append(
            {
                "x": x,
                "y": float(self.maxy - 2),
                "vx": random.uniform(-1.5, 1.5),
                "vy": -random.uniform(13.0, 18.0),
                "target_y": target_y,
                "phase": "rocket",
                "color": random.choice((self.valid_color, 3, 5, 6)),
                "born": elapsed,
            }
        )

    def _advance_fireworks(self, application):
        motivation = getattr(application, "motivation", None) or {}
        if not motivation.get("celebrate"):
            self.animating = False
            return False

        now = time.monotonic()
        if self.anim_start is None:
            self.anim_start = now
            self._last_frame = now
            self.spawn_timer = 0.0

        elapsed = now - self.anim_start
        dt = min(now - self._last_frame, 0.1)
        self._last_frame = now

        if elapsed >= self.FIREWORK_DURATION:
            self.animating = False
            return False

        self.animating = True

        self.spawn_timer -= dt
        while self.spawn_timer <= 0 and elapsed < self.FIREWORK_DURATION - 1.4:
            self.spawn_timer += 0.16
            for _ in range(random.choice((1, 1, 2, 3))):
                self._spawn_rocket(elapsed)

        survivors = []
        for particle in self.particles:
            particle["x"] += particle["vx"] * dt
            particle["y"] += particle["vy"] * dt

            if particle["phase"] == "rocket":
                particle["vy"] += 6.0 * dt
                if particle["vy"] >= -1.0 or particle["y"] <= particle["target_y"]:
                    speed = random.uniform(6.0, 10.0)
                    for index in range(24):
                        angle = 2 * math.pi * index / 24 + random.uniform(0, 0.5)
                        self.particles.append(
                            {
                                "x": particle["x"],
                                "y": particle["y"],
                                "vx": math.cos(angle) * speed,
                                "vy": math.sin(angle) * speed * 0.55,
                                "phase": "spark",
                                "color": particle["color"],
                                "born": elapsed,
                            }
                        )
                    continue
                survivors.append(particle)
            else:
                particle["vy"] += 3.5 * dt
                if elapsed - particle["born"] < 1.5:
                    survivors.append(particle)
        self.particles = survivors
        return True

    def _paint_particles(self, screen):
        top = self._begin_y
        bottom = self._begin_y + self._height
        left = self._begin_x
        right = self._begin_x + self._width

        for particle in self.particles:
            row = int(round(particle["y"]))
            col = int(round(particle["x"]))
            if not (0 <= row < self.maxy and 0 <= col < self.maxx):
                continue
            if top <= row < bottom and left <= col < right:
                continue
            ch = self.SPARK_CHARS[
                min(len(self.SPARK_CHARS) - 1, int((self._now - particle["born"]) * 4))
            ]
            try:
                screen.addstr(
                    row,
                    col,
                    ch,
                    curses.color_pair(self.interface.normalize_color(particle["color"]) + 1),
                )
            except curses.error:
                pass

    def paint(self, screen, application):
        self.maxy, self.maxx = screen.getmaxyx()
        if self._window is None:
            self.init(screen, application)
        else:
            self._window.erase()
            self.set_box(self.border)

        self.paint_logo()
        self.paint_resume_text(application)
        self.paint_stats(application)

        animating = self._advance_fireworks(application)
        if animating or self._screen_dirty:
            self._now = time.monotonic() - self.anim_start if self.anim_start else 0.0
            screen.erase()
            if animating:
                self._paint_particles(screen)
            screen.noutrefresh()
            self._window.noutrefresh()
            curses.doupdate()
            self._screen_dirty = animating
        else:
            self.refresh()

