"""Upload paths for private files: random names so URLs cannot be guessed."""

import uuid
from pathlib import Path


def _random(folder, filename):
    return f"{folder}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


def design_path(instance, filename):
    return _random("designs", filename)


def receipt_path(instance, filename):
    return _random("receipts", filename)


def progress_path(instance, filename):
    return _random("progress", filename)
