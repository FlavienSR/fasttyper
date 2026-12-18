import curses
import sys
from . import themes
from .application import StoppingSignal
from .tui import set_cursor_shape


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

    def init_colors(self, screen):
        try:
            assert curses.has_colors()
        except AssertionError:
            self.colors = False
            return

        curses.start_color()
        curses.use_default_colors()

        background = self.application.config.get("curses_background")
        hex_color = self.application.config.get("background")
        if background is None and hex_color:
            background = themes.hex_to_index(hex_color)
        if background is not None and background >= curses.COLORS:
            light = themes.is_light_color(hex_color)
            if curses.COLORS >= 16:
                background = 15 if light else 0
            else:
                background = 7 if light else 0

        max_pair_number = curses.A_COLOR >> 8

        for i in range(0, curses.COLORS):
            if i + 1 > max_pair_number:
                break

            try:
                if background is None:
                    curses.init_pair(i + 1, i, -1)
                else:
                    curses.init_pair(i + 1, i, background)
            except Exception:
                break

            self.max_color = i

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

        return min(color, self.max_color) % (self.max_color + 1)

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
            set_cursor_shape(self.application.config.get("cursor_style"))

        while self.application.running():
            self.update(screen)
            input_source = self.input_window(self.components) or screen
            if self.tick is not None:
                input_source.timeout(self.tick)
            self.application.action(input_source)

        if self.application.summarize():
            screen.clear()
            curses.curs_set(0)
            source = self.input_window(self.summary_components) or screen
            self.application.listener.set_blocking(False)
            try:
                while True:
                    self.draw_summary(screen)
                    animating = any(
                        getattr(component, "animating", False)
                        for component in self.summary_components
                    )
                    source.timeout(40 if animating else -1)
                    if not self.application.action(source):
                        break
            finally:
                self.application.listener.set_blocking(True)
