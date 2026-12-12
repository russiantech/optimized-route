"""Place-name normalisation shared by ingestion and request geocoding."""

import re

_ABBREVIATIONS = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}


def normalise_place(name: str) -> str:
    """Return a spelling-insensitive key: ``"St. Louis"`` -> ``"saintlouis"``."""
    words = re.sub(r"[.'’,\"]", "", name.lower()).replace("-", " ").split()
    return "".join(_ABBREVIATIONS.get(word, word) for word in words)
