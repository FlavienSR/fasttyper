from datetime import datetime
import os
import csv
import pathlib


class Stats:
    def __init__(self, runtime_config):
        self.runtime_config = runtime_config

        self.correct_chars = 0
        self.incorrect_chars = 0

        self.start_dtime = None
        self.stop_dtime = None

        self.buffer = None
        self.finished = False

        self.progress = []
        self.pb_wpm = None

    def set_buffer(self, buffer):
        self.buffer = buffer

    def running(self):
        return self.stop_dtime is None

    def signal_running(self):
        if self.start_dtime is None:
            self.start_dtime = datetime.now()

    def signal_valid(self):
        self.signal_running()
        self.correct_chars += 1
        self.record_progress()

    def signal_invalid(self):
        self.signal_running()
        self.incorrect_chars += 1
        self.record_progress()

    def signal_stop(self, finished=False):
        self.stop_dtime = datetime.now()
        self.finished = finished
        self.record_progress()

    def record_progress(self):
        self.progress.append(
            (
                self.elapsed_seconds,
                self.buffer.wpm_chars,
                self.buffer.raw_chars,
                self.buffer.current_word,
            )
        )

    def _bucket_deltas(self, index):
        deltas = {}
        bucket = 0
        base = 0
        previous = 0

        for seconds, net, raw, _ in self.progress:
            value = net if index == 0 else raw
            current_bucket = int(seconds)
            if current_bucket != bucket:
                bucket = current_bucket
                base = previous
            previous = value
            deltas[current_bucket] = value - base

        return deltas

    @property
    def per_second_net_wpm(self):
        deltas = self._bucket_deltas(0)
        if not deltas:
            return []
        return [deltas.get(b, 0) * 12 for b in range(max(deltas) + 1)]

    @property
    def consistency(self):
        deltas = self._bucket_deltas(1)
        if not self.progress:
            return 0.0

        values = [deltas.get(b, 0) * 12 for b in range(int(self.elapsed_seconds) + 1)]
        mean = sum(values) / len(values)
        if mean == 0:
            return 0.0

        variance = sum((value - mean) ** 2 for value in values) / len(values)
        return max(0.0, 100 - (variance ** 0.5) / mean * 100)

    @property
    def slowest_words(self):
        if not self.buffer.reference_words:
            return []

        spans = {}
        for seconds, _, _, word_index in self.progress:
            if word_index >= self.buffer.current_word:
                continue
            first, last = spans.get(word_index, (seconds, seconds))
            spans[word_index] = (min(first, seconds), max(last, seconds))

        entries = []
        for index, (first, last) in spans.items():
            reference = self.buffer.reference_words[index]
            user_word = (
                self.buffer.user_words[index]
                if index < len(self.buffer.user_words)
                else ""
            )
            entries.append((reference, last - first, user_word == reference))

        return sorted(entries, key=lambda entry: entry[1], reverse=True)

    @property
    def correct_words(self):
        return self.buffer.correct_words

    @property
    def incorrect_words(self):
        return self.buffer.incorrect_words

    @property
    def elapsed_seconds(self):
        if not self.started:
            return 0.0
        stop_dtime = self.stop_dtime or datetime.now()
        return max((stop_dtime - self.start_dtime).total_seconds(), 0)

    @property
    def total_seconds(self):
        return max((self.elapsed_seconds, 0.001))

    @property
    def total_minutes(self):
        return self.total_seconds / 60

    @property
    def started(self):
        return self.start_dtime is not None

    @property
    def remaining_seconds(self):
        time_limit = self.runtime_config.time
        if time_limit is None:
            return None
        return max(time_limit - self.elapsed_seconds, 0)

    @property
    def pb_short(self):
        if self.pb_wpm is None:
            return "pb: --"
        return f"pb: {self.pb_wpm:.1f}"

    @property
    def total_words(self):
        return self.incorrect_words + self.correct_words

    @property
    def total_chars(self):
        return self.incorrect_chars + self.correct_chars

    @property
    def wpm(self):
        return self.cpm / 5

    @property
    def cpm(self):
        return self.buffer.wpm_chars / self.total_minutes

    @property
    def raw_wpm(self):
        return self.raw_cpm / 5

    @property
    def raw_cpm(self):
        return self.buffer.raw_chars / self.total_minutes

    @property
    def peak_raw_cpm(self):
        return max(self._bucket_deltas(1).values(), default=0) * 60

    @property
    def peak_cpm(self):
        return max(self._bucket_deltas(0).values(), default=0) * 60

    @property
    def peak_raw_wpm(self):
        return self.peak_raw_cpm / 5

    @property
    def peak_wpm(self):
        return self.peak_cpm / 5

    @property
    def accuracy(self):
        if self.total_chars:
            return self.correct_chars / self.total_chars * 100
        return 100

    def produce_record(self, for_csv=False):
        result = {
            "total_seconds": self.total_seconds,
            "total_minutes": self.total_minutes,
            "total_chars": self.total_chars,
            "correct_chars": self.correct_chars,
            "incorrect_chars": self.incorrect_chars,
            "total_words": self.total_words,
            "correct_words": self.correct_words,
            "incorrect_words": self.incorrect_words,
            "wpm": self.wpm,
            "cpm": self.cpm,
            "raw_wpm": self.raw_wpm,
            "raw_cpm": self.raw_cpm,
            "accuracy": self.accuracy,
            "consistency": self.consistency,
        }
        if for_csv:
            result.update(
                {
                    "peak_cpm": self.peak_cpm,
                    "peak_raw_cpm": self.peak_raw_cpm,
                    "peak_wpm": self.peak_wpm,
                    "peak_raw_wpm": self.peak_raw_wpm,
                    "start_dtime": self.start_dtime.isoformat()
                    if self.start_dtime
                    else None,
                    "stop_dtime": self.stop_dtime.isoformat()
                    if self.stop_dtime
                    else None,
                    "mode": self.runtime_config.mode,
                    "language": self.runtime_config.language,
                    "words": self.runtime_config.words,
                    "time": self.runtime_config.time,
                    "random_capitalization": self.runtime_config.random_capitalization,
                    "random_punctuation": self.runtime_config.random_punctuation,
                    "sentence_mode": self.runtime_config.sentence_mode,
                    "punctuation": self.runtime_config.punctuation,
                    "sentence_ending": self.runtime_config.sentence_ending,
                    "expert": self.runtime_config.expert,
                    "master": self.runtime_config.master,
                    "nospace": self.runtime_config.nospace,
                    "weak_words": self.runtime_config.weak_words,
                    "zen": self.runtime_config.zen,
                    "quote_length": self.runtime_config.quote_length,
                }
            )
        return result

    def export_to_datafile(self, datafile):
        if datafile is None:
            return

        datafile = os.path.expanduser(datafile)
        pathlib.Path(os.path.split(datafile)[0]).mkdir(exist_ok=True, parents=True)

        record = self.produce_record(for_csv=True)
        fieldnames = list(record.keys())
        needs_header = not os.path.isfile(datafile)
        rows = []

        if not needs_header:
            with open(datafile) as f:
                reader = csv.DictReader(f)
                existing_fields = reader.fieldnames or []
                rows = list(reader)

            if existing_fields != fieldnames:
                with open(datafile, "w") as f:
                    writter = csv.DictWriter(f, fieldnames=fieldnames)
                    writter.writeheader()
                    for row in rows:
                        writter.writerow(
                            {name: row.get(name, "") for name in fieldnames}
                        )
                needs_header = False

        with open(datafile, "a") as f:
            writter = csv.DictWriter(f, fieldnames=fieldnames)
            if needs_header:
                writter.writeheader()
            writter.writerow(record)
