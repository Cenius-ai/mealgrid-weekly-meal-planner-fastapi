"""Number and unit formatting helpers used by templates and services."""

from __future__ import annotations

from typing import Optional

_FRACTION_GLYPHS: dict[float, str] = {
    0.25: "\u00bc",  # ¼
    0.5: "\u00bd",  # ½
    0.75: "\u00be",  # ¾
    0.33: "\u2153",  # ⅓
    0.67: "\u2154",  # ⅔
    0.2: "\u2155",  # ⅕
    0.4: "\u2156",  # ⅖
    0.6: "\u2157",  # ⅗
    0.8: "\u2158",  # ⅘
    0.17: "\u2159",  # ⅙
}

_PLURAL_UNITS: dict[str, str] = {
    "clove": "cloves",
    "bunch": "bunches",
    "stick": "sticks",
    "loaf": "loaves",
    "head": "heads",
    "handful": "handfuls",
    "fillet": "fillets",
    "cube": "cubes",
    "can": "cans",
    "packet": "packets",
    "slice": "slices",
}


def format_quantity(value: float) -> str:
    """Render a scaled quantity the way a shopping list would print it."""
    if value is None:
        return ""
    rounded = round(float(value) + 1e-9, 2)
    if rounded <= 0:
        return "0"
    whole = int(rounded)
    fraction = round(rounded - whole, 2)
    glyph = _FRACTION_GLYPHS.get(fraction)
    if glyph:
        return f"{whole}{glyph}" if whole else glyph
    if abs(rounded - round(rounded)) < 0.01:
        return f"{int(round(rounded)):,}"
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def format_unit(quantity: float, unit: Optional[str]) -> str:
    """Pluralize count-style units when there is more than one."""
    if not unit:
        return ""
    clean = unit.strip()
    if abs(float(quantity) - 1.0) < 1e-9:
        return clean
    return _PLURAL_UNITS.get(clean.lower(), clean)


def format_ratio(servings: int, base_servings: int) -> str:
    """Human label for how far a planned meal is scaled from its base recipe."""
    base = base_servings or 1
    if int(servings) == int(base):
        return "as written"
    ratio = servings / base
    text = format_quantity(ratio)
    return f"\u00d7{text}"
