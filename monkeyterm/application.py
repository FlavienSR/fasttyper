import sys
import readchar

from .highscores import category_key, load_highscores, update_highscore
from . import motivation
from . import replay
from . import weakspots
from . import weakwords


class Application:
    def __init__(self, listener, buffer, config, session_records=None):
        self.listener = listener
        self.buffer = buffer
        self.config = config
        self.silent_exit = False
        self.failure = None
        self.time_limit = buffer.stats.runtime_config.time
        self.highscore = None
        self.motivation = None
        self.ghost_replay = None
        self.session_records = session_records if session_records is not None else []
        self.buffer.stats.pb_wpm = self.lookup_highscore()
        if self.buffer.stats.pb_wpm and config.get("ghost_replay"):
            self.ghost_replay = replay.load(
                config.get("replays_datafile"),
                category_key(config, self.buffer.stats.runtime_config),
            )

    def lookup_highscore(self):
        entry = load_highscores(self.config.get("highscores_datafile")).get(
            category_key(self.config, self.buffer.stats.runtime_config)
        )
        return entry.get("wpm") if entry else None

    @property
    def timed(self):
        return self.time_limit is not None

    @property
    def finished(self):
        return self.buffer.stats.finished

    def start(self):
        pass

    def running(self):
        stats = self.buffer.stats
        if self.buffer.failed:
            if stats.running():
                stats.signal_stop(finished=True)
            return False
        if not stats.running():
            return False
        if self.timed and stats.started and stats.total_seconds >= self.time_limit:
            stats.signal_stop(finished=True)
            return False
        return True

    def action(self, screen):
        try:
            action, key = self.listener.listen(screen)
            if self.running():
                self.buffer.handle_action(action, key)
            return True
        except StoppingSignal as e:
            if e.silent:
                self.silent_exit = True
            if self.running():
                self.buffer.stats.signal_stop(finished=bool(e.finish))
            return False

    def _record_weakspots(self):
        path = self.config.get("weakspots_datafile")
        if not path:
            return

        letters = weakspots.record_test(self.buffer, self.buffer.stats)
        if not letters:
            return

        weakspots.save(path, weakspots.merge(weakspots.load(path), letters))

    def _record_weakwords(self):
        path = self.config.get("weakwords_datafile")
        if not path:
            return

        words = weakwords.record_test(self.buffer, self.buffer.stats)
        if not words:
            return

        weakwords.save(path, weakwords.merge(weakwords.load(path), words))

    def summarize(self):
        if self.finished:
            self.failure = self.buffer.failed
            zen = getattr(self.buffer.stats.runtime_config, "zen", False)
            self.buffer.stats.export_to_datafile(self.config.get("summary_datafile"))
            if self.failure:
                self.highscore = {"failed": self.failure}
            elif zen:
                self.highscore = None
            else:
                self.highscore = update_highscore(self.config, self.buffer.stats)
                if self.highscore and self.highscore.get("beaten"):
                    replay.save(
                        self.config.get("replays_datafile"),
                        category_key(self.config, self.buffer.stats.runtime_config),
                        [
                            [seconds, chars]
                            for seconds, chars, _, _ in self.buffer.stats.progress
                        ],
                    )
            if not self.failure and not zen:
                self._record_weakspots()
                self._record_weakwords()
            self.motivation = motivation.summarize_motivation(
                self.config, self.buffer.stats, self.highscore, self.failure, zen
            )
            self.session_records.append(self.buffer.stats.produce_record(for_csv=True))
            return True
        return False

    def exit(self):
        if not self.silent_exit:
            sys.exit(1)


class StoppingSignal(Exception):
    def __init__(self, *args, silent=False, finish=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.silent = silent
        self.finish = finish
