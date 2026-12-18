import json
import os
import pathlib

PENALTY = 0.5
MIN_SAMPLES = 2
MIN_WORD_LEN = 2


def record_test(buffer, stats):
    spans = {}
    for seconds, _, _, word_index in stats.progress:
        if word_index >= buffer.current_word:
            continue
        first, last = spans.get(word_index, (seconds, seconds))
        spans[word_index] = (min(first, seconds), max(last, seconds))

    words = {}
    for index, (first, last) in spans.items():
        reference = buffer.reference_words[index]
        if not reference or len(reference) < MIN_WORD_LEN:
            continue
        user_word = (
            buffer.user_words[index] if index < len(buffer.user_words) else ""
        )
        correct = user_word == reference
        entry = words.setdefault(
            reference, {"samples": 0, "errors": 0.0, "seconds": 0.0}
        )
        entry["samples"] += 1
        entry["errors"] += 0.0 if correct else 1.0
        entry["seconds"] += max(last - first, 0.0)

    return words


def load(path):
    try:
        with open(os.path.expanduser(path)) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def merge(data, update):
    for word, entry in update.items():
        current = data.setdefault(
            word, {"samples": 0, "errors": 0.0, "seconds": 0.0}
        )
        current["samples"] += entry["samples"]
        current["errors"] += entry["errors"]
        current["seconds"] += entry["seconds"]

    return data


def save(path, data):
    target = os.path.expanduser(path)
    pathlib.Path(target).parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def worst_words(data, count=40):
    scored = []

    for word, entry in data.items():
        samples = entry.get("samples", 0)
        if samples < MIN_SAMPLES or len(word) < MIN_WORD_LEN:
            continue
        score = entry.get("seconds", 0.0) / samples + PENALTY * entry.get(
            "errors", 0.0
        ) / samples
        scored.append((score, word))

    scored.sort(reverse=True)
    return {word: score for score, word in scored[:count]}


def weights_for(words, scored, boost=6.0):
    if not scored:
        return None

    top = max(scored.values())
    if top <= 0:
        return None

    return [
        1.0 + boost * (scored.get(word, 0.0) / top) if word in scored else 1.0
        for word in words
    ]
