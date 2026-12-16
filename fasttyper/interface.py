import curses
import sys
from . import themes
from .application import StoppingSignal


class Interface:
    def __init__(
        self, application, components, summary_components, no_cursor=False, tick=None
    ):
        self.application = application
        self.components = components
        self.summary_components = summary_components
        self.no_cursor = no_cursor
        self.tick = tick
        self.colors = True
        self.max_color = 8

        for component in self.components:
            component.set_interface(self)

        for component in self.summary_components:
            component.set_interface(self)

    def _free_palette_index(self):
        theme = themes.get_theme_overrides(
            self.application.config.theme_name
        ) or {}
        used = {
            value
            for key, value in theme.items()
            if key.endswith("_color") and isinstance(value, int)
        }
        for index in range(curses.COLORS - 1, 15, -1):
            if index not in used:
                return index
        return None

    def _exact_background_index(self):
        hex_color = self.application.config.get("background")
        if not hex_color or not curses.can_change_color():
            return None

        index = self._free_palette_index()
        if index is None:
            return None

        try:
            original = curses.color_content(index)
            red, green, blue = (
                int(hex_color[i : i + 2], 16) * 1000 // 255 for i in (1, 3, 5)
            )
            curses.init_color(index, red, green, blue)
            self._palette_restore = (index, original)
            return index
        except curses.error:
            return None

    def restore_colors(self):
        restore = getattr(self, "_palette_restore", None)
        if restore:
            index, (red, green, blue) = restore
            try:
                curses.init_color(index, red, green, blue)
            except curses.error:
                pass
            self._palette_restore = None

    def init_colors(self, screen):
        try:
            assert curses.has_colors()
        except AssertionError:
            self.colors = False
            return

        curses.start_color()
        curses.use_default_colors()

        background = self.application.config.get("curses_background")
        if background is not None and background >= curses.COLORS:
            light = themes.is_light_color(
                self.application.config.get("background")
            )
            if curses.COLORS >= 16:
                background = 15 if light else 0
            else:
                background = 7 if light else 0

        exact = self._exact_background_index()
        if exact is not None:
            background = exact

        for i in range(0, curses.COLORS):
            self.max_color = i + 1
            try:
                if background is None:
                    curses.init_pair(i + 1, i, -1)
                else:
                    curses.init_pair(i + 1, i, background)
            except Exception:
                break

        if background is not None:
            self.background_pair = curses.color_pair(
                self.normalize_color(background) + 1
            )
            screen.bkgd(" ", self.background_pair)

    def init(self, screen):
        screen.clear()
        self.init_colors(screen)

    def update(self, screen):
        for component in self.components:
            component.paint(screen, self.application)

    def draw_summary(self, screen):
        for component in self.summary_components:
            component.paint(screen, self.application)

    def normalize_color(self, color):
        if not self.colors:
            return 0

        return color % self.max_color

    def input_window(self, components):
        for component in components:
            if component._window is not None:
                return component._window
        return None

    def __call__(self, screen):
        """
        Main running loop
        """
        self.init(screen)
        self.application.start()

        if self.no_cursor:
            curses.curs_set(0)
        else:
            curses.curs_set(1)

        try:
            while self.application.running():
                self.update(screen)
                input_source = self.input_window(self.components) or screen
                if self.tick is not None:
                    input_source.timeout(self.tick)
                self.application.action(input_source)

            if self.application.summarize():
                screen.clear()
                curses.curs_set(0)
                self.draw_summary(screen)

                while self.application.action(
                    self.input_window(self.summary_components) or screen
                ):
                    pass
        finally:
            self.restore_colors()
