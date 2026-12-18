import json
import os
import pathlib

PENALTY = 0.5
MIN_SAMPLES = 2


def record_test(buffer, stats):
    spans = {}
    for seconds, _, _, word_index in stats.progress:
        if word_index >= buffer.current_word:
            continue
        first, last = spans.get(word_index, (seconds, seconds))
        spans[word_index] = (min(first, seconds), max(last, seconds))

    letters = {}

    for index, (first, last) in spans.items():
        reference = buffer.reference_words[index]
        user_word = (
            buffer.user_words[index] if index < len(buffer.user_words) else ""
        )
        errors = sum(1 for a, b in zip(reference, user_word) if a != b) + max(
            0, len(user_word) - len(reference)
        )
        unique = sorted(set(reference))
        if not unique:
            continue

        duration = (last - first) / len(unique)
        error_share = errors / len(unique)

        for letter in unique:
            entry = letters.setdefault(
                letter, {"samples": 0, "errors": 0.0, "seconds": 0.0}
            )
            entry["samples"] += 1
            entry["errors"] += error_share
            entry["seconds"] += duration

    return letters


def load(path):
    try:
        with open(os.path.expanduser(path)) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def merge(data, update):
    for letter, entry in update.items():
        current = data.setdefault(
            letter, {"samples": 0, "errors": 0.0, "seconds": 0.0}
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


def weak_letters(data, count=8):
    scored = []

    for letter, entry in data.items():
        samples = entry.get("samples", 0)
        if samples < MIN_SAMPLES:
            continue
        score = entry.get("seconds", 0.0) / samples + PENALTY * entry.get(
            "errors", 0.0
        ) / samples
        scored.append((score, letter))

    scored.sort(reverse=True)
    return [letter for _, letter in scored[:count]]


def weights_for(words, letters, boost=10.0):
    if not letters:
        return None

    return [
        1.0 + boost * sum(1 for letter in set(word) if letter in letters)
        for word in words
    ]
