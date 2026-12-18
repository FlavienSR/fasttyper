from .listener import Action
from enum import Enum


class CharType(Enum):
    reference = 0
    valid = 1
    invalid = 2


class Buffer:
    def __init__(self, buffer, text_box, stats):
        self.reference_words = buffer.split()
        self.user_words = []

        self.total_words = len(self.reference_words)
        self.current_word = 0
        self.current_char = 0
        self.failed = None
        self.zen = getattr(stats.runtime_config, "zen", False)
        self.nospace = getattr(stats.runtime_config, "nospace", False)

        if self.zen:
            self.reference_words = []
            self.total_words = 0

        self.text_box = text_box
        self.stats = stats

        self.text_box.set_buffer(self)
        self.stats.set_buffer(self)

    def _write(self, char):
        if self.zen:
            while self.current_word >= len(self.user_words):
                self.user_words.append("")
            self.user_words[self.current_word] += char
            self.current_char += 1
            self.total_words = len(self.user_words)
            self.stats.signal_valid()
            return

        while self.current_word >= len(self.user_words):
            self.user_words.append("")

        valid = False
        try:
            valid = (
                self.reference_words[self.current_word][
                    len(self.user_words[self.current_word])
                ]
                == char
            )
        except IndexError:
            pass

        if valid:
            self.stats.signal_valid()
        else:
            self.stats.signal_invalid()
            if getattr(self.stats.runtime_config, "master", False):
                self.failed = "master"

        self.user_words[self.current_word] += char
        self.current_char += 1

        if self.current_word == self.total_words - 1 and self.current_char >= len(
            self.reference_words[self.current_word]
        ):
            self.stats.signal_stop(True)
        elif (
            self.nospace
            and self.current_word < self.total_words - 1
            and len(self.user_words[self.current_word])
            >= len(self.reference_words[self.current_word])
        ):
            self._next_word(count_space=False)

    def _next_word(self, count_space=True):
        if self.zen:
            self.user_words.append("")
            self.current_word += 1
            self.total_words = len(self.user_words)
            self.current_char = 0
            self.stats.signal_valid()
            return

        submitted = self.current_word
        self.current_word += 1

        if count_space:
            if self.current_char > 0:
                self.stats.signal_valid()  # space is a char after all
            else:
                self.stats.signal_invalid()  # space after empty word

        self.current_char = 0

        runtime_config = self.stats.runtime_config
        if submitted < self.total_words and (
            getattr(runtime_config, "expert", False)
            or getattr(runtime_config, "master", False)
        ):
            if self.user_words[submitted] != self.reference_words[submitted]:
                self.failed = "master" if getattr(runtime_config, "master", False) else "expert"

        if self.current_word >= self.total_words:
            self.stats.signal_stop(True)

    def _del_char(self):
        try:
            self.user_words[self.current_word] = self.user_words[self.current_word][:-1]
            self.current_char -= 1
            assert self.current_char >= 0
        except (IndexError, AssertionError):
            self.user_words = self.user_words[: self.current_word]
            self.current_word = max(0, self.current_word - 1)

            if self.current_word < len(self.user_words):
                self.current_char = len(self.user_words[self.current_word])
            else:
                self.current_char = 0

    def _del_word(self):
        try:
            if self.user_words[self.current_word] == "":
                self.current_word = max(0, self.current_word - 1)

            self.user_words[self.current_word] = ""
            self.current_char = 0
        except IndexError:
            self.current_word = max(0, self.current_word - 1)
            try:
                self.user_words[self.current_word] = ""
            except IndexError:
                pass
            self.current_char = 0

    def handle_action(self, action, char):
        if action == Action.add_char:
            self._write(char)
        elif action == Action.add_space:
            self._next_word()
        elif action == Action.del_char:
            self._del_char()
        elif action == Action.del_word:
            self._del_word()

        if self.stats.running():
            if self.zen:
                self.text_box.fill_lines()
            self.text_box.update_current_word(self.current_word)

    def get_word(self, index):
        if self.zen:
            user_word = (
                self.user_words[index] if index < len(self.user_words) else ""
            )
            return [(c, CharType.valid) for c in user_word]

        reference_word = self.reference_words[index]
        user_word = ""

        try:
            user_word = self.user_words[index]
        except IndexError:
            pass

        word = [
            (r, CharType.valid if r == u else CharType.invalid)
            for r, u in zip(reference_word, user_word)
        ]
        word += [(c, CharType.invalid) for c in user_word[len(word) :]]
        word += [(c, CharType.reference) for c in reference_word[len(word) :]]

        return word

    @property
    def raw_chars(self):
        if self.zen:
            return sum(len(w) for w in self.user_words) + max(
                0, len(self.user_words) - 1
            )

        total = 0

        for i in range(min(self.current_word, self.total_words)):
            word = self.user_words[i] if i < len(self.user_words) else ""
            if word == "":
                continue
            total += len(word)
            if i < self.current_word - 1:
                total += 1

        if self.current_word < self.total_words:
            word = (
                self.user_words[self.current_word]
                if self.current_word < len(self.user_words)
                else ""
            )
            total += len(word)

        return total

    @property
    def wpm_chars(self):
        if self.zen:
            return sum(len(w) for w in self.user_words) + max(
                0, len(self.user_words) - 1
            )

        correct = 0
        spaces = 0

        for i in range(min(self.current_word, self.total_words)):
            word = self.user_words[i] if i < len(self.user_words) else ""
            if word == self.reference_words[i]:
                correct += len(word)
                if i < self.current_word - 1:
                    spaces += 1

        if self.current_word < self.total_words:
            word = (
                self.user_words[self.current_word]
                if self.current_word < len(self.user_words)
                else ""
            )
            reference = self.reference_words[self.current_word]
            n = min(len(word), len(reference))
            if word[:n] == reference[:n]:
                correct += n

        return correct + spaces

    @property
    def correct_words(self):
        if self.zen:
            return sum(1 for w in self.user_words if w)

        count = 0

        for i, w in enumerate(self.user_words):
            if i == self.total_words:
                break

            if w == self.reference_words[i]:
                count += 1

        return count

    @property
    def incorrect_words(self):
        if self.zen:
            return 0

        count = 0

        for i, w in enumerate(self.user_words):
            if i == self.total_words:
                break

            if w != self.reference_words[i]:
                count += 1

        return count
