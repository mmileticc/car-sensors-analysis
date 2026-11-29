"""Language of the report and the figures: Serbian (the default) or English.

The analysis itself is language-free; only the text written by `report.py` and `plots.py` goes through
`T(serbian, english)`, and the column names of tables are renamed by `localize`.
"""
from __future__ import annotations

import pandas as pd

LANGUAGES = ("sr", "en")
_language = "sr"

COLUMNS_EN = {
    "stanje": "state", "trajanje_s": "duration_s",
    "motor_medijana": "engine_median", "motor_p95": "engine_p95",
    "put_medijana": "road_median", "put_p95": "road_p95", "put_max": "road_max",
    "tajmer": "timer", "put_pik": "road_peak", "porast": "rise", "brzina_kmh": "speed_kmh",
    "marker_pritisnut": "marker_pressed", "vrsta": "kind",
    "offline_pocetak_s": "offline_start_s", "offline_trajanje_s": "offline_duration_s",
    "telefon_pocetak_s": "phone_start_s", "telefon_trajanje_s": "phone_duration_s",
}

VALUES_EN = {
    "stoji (< 1 km/h)": "standing (< 1 km/h)",
    "7 do 30 km/h": "7 to 30 km/h", "30 do 50 km/h": "30 to 50 km/h", "50 do 70 km/h": "50 to 70 km/h",
    "preko 70 km/h": "over 70 km/h",
}


def set_language(language: str) -> None:
    global _language
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {LANGUAGES}, got {language!r}")
    _language = language


def language() -> str:
    return _language


def T(serbian: str, english: str) -> str:
    """The text in the current language."""
    return english if _language == "en" else serbian


def localize(df: pd.DataFrame) -> pd.DataFrame:
    """Table with column names and state labels in the current language (a copy; the input is untouched)."""
    if _language != "en":
        return df
    out = df.rename(columns=COLUMNS_EN)
    if "state" in out.columns:
        out["state"] = out["state"].map(lambda v: VALUES_EN.get(v, v))
    return out
