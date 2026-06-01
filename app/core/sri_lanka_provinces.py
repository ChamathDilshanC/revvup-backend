"""Sri Lanka provinces — normalize names and infer from address text."""

from __future__ import annotations

import re

SRI_LANKA_PROVINCES: tuple[str, ...] = (
    "Western",
    "Central",
    "Southern",
    "Northern",
    "Eastern",
    "North Western",
    "North Central",
    "Uva",
    "Sabaragamuwa",
)

_ALIASES: dict[str, str] = {
    "western province": "Western",
    "western": "Western",
    "central province": "Central",
    "central": "Central",
    "southern province": "Southern",
    "southern": "Southern",
    "northern province": "Northern",
    "northern": "Northern",
    "eastern province": "Eastern",
    "eastern": "Eastern",
    "north western province": "North Western",
    "north western": "North Western",
    "northwestern": "North Western",
    "wayamba": "North Western",
    "north central province": "North Central",
    "north central": "North Central",
    "uva province": "Uva",
    "uva": "Uva",
    "sabaragamuwa province": "Sabaragamuwa",
    "sabaragamuwa": "Sabaragamuwa",
}

_CITY_HINTS: tuple[tuple[str, str], ...] = (
    ("colombo", "Western"),
    ("gampaha", "Western"),
    ("kalutara", "Western"),
    ("negombo", "Western"),
    ("kandy", "Central"),
    ("matale", "Central"),
    ("nuwara eliya", "Central"),
    ("nuwaraeliya", "Central"),
    ("galle", "Southern"),
    ("matara", "Southern"),
    ("hambantota", "Southern"),
    ("jaffna", "Northern"),
    ("kilinochchi", "Northern"),
    ("mannar", "Northern"),
    ("vavuniya", "Northern"),
    ("mullaitivu", "Northern"),
    ("batticaloa", "Eastern"),
    ("trincomalee", "Eastern"),
    ("ampara", "Eastern"),
    ("kurunegala", "North Western"),
    ("puttalam", "North Western"),
    ("anuradhapura", "North Central"),
    ("polonnaruwa", "North Central"),
    ("badulla", "Uva"),
    ("monaragala", "Uva"),
    ("ratnapura", "Sabaragamuwa"),
    ("kegalle", "Sabaragamuwa"),
)


def normalize_province(value: str | None) -> str | None:
    if not value or not str(value).strip():
        return None
    key = re.sub(r"\s+", " ", str(value).strip().lower())
    if key in _ALIASES:
        return _ALIASES[key]
    for canonical in SRI_LANKA_PROVINCES:
        if key == canonical.lower():
            return canonical
    return None


def infer_province_from_address(address: str | None) -> str | None:
    if not address or not str(address).strip():
        return None
    text = re.sub(r"\s+", " ", str(address).strip().lower())

    for canonical in SRI_LANKA_PROVINCES:
        if canonical.lower() in text:
            return canonical

    for alias, canonical in _ALIASES.items():
        if len(alias) < 5 and alias in text.split():
            return canonical
        if len(alias) >= 5 and alias in text:
            return canonical

    for city, province in _CITY_HINTS:
        if city in text:
            return province

    return None
