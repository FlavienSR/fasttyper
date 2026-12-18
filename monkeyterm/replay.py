import json
import os
import pathlib


def load(path, key):
    try:
        with open(os.path.expanduser(path)) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    if not isinstance(data, dict):
        return None

    timeline = data.get(key)
    if not isinstance(timeline, list) or len(timeline) < 2:
        return None
    return timeline


def save(path, key, timeline):
    if not timeline or len(timeline) < 2:
        return

    target = os.path.expanduser(path)
    pathlib.Path(target).parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(target) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    data[key] = timeline[-4000:]

    with open(target, "w") as f:
        json.dump(data, f)
