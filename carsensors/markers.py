"""Button markers (pothole / speed bump / other) and idle intervals from events.csv."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as cfg
from .road_vibration import Bands
from .session import Session, clock


def detect_span(t: np.ndarray, road: np.ndarray, marker_t: float) -> tuple[float, float] | None:
    """Stretch of raised road vibration behind a marker (port of the app's SpanDetector).

    The driver presses after passing the bump, so the search looks backwards from the press.
    The level before and after is the baseline; a region counts only if it rises clearly above it.
    """
    sel = (t >= marker_t - cfg.SPAN_BASELINE_BEFORE_S) & (t <= marker_t + cfg.SPAN_BASELINE_AFTER_END_S) & np.isfinite(road)
    st, sy = t[sel], road[sel]
    if len(st) == 0:
        return None

    search_from = marker_t - cfg.SPAN_SEARCH_BEFORE_S
    search_to = marker_t - cfg.SPAN_TAP_SHOCK_S
    calm = (st < search_from) | (st >= marker_t + cfg.SPAN_BASELINE_AFTER_START_S)
    if calm.sum() < cfg.SPAN_MIN_BASELINE_POINTS:
        return None
    baseline = float(np.sort(sy[calm])[calm.sum() // 2])

    in_window = np.where((st >= search_from) & (st <= search_to))[0]
    if len(in_window) == 0:
        return None
    peak = int(in_window[np.argmax(sy[in_window])])
    rise = sy[peak] - baseline
    if rise < cfg.SPAN_MIN_RISE:
        return None

    threshold = baseline + max(cfg.SPAN_MIN_RISE, cfg.SPAN_RELATIVE_THRESHOLD * rise)
    left = right = peak
    while True:  # walk outwards, bridging short dips below the threshold
        nxt = _next_above(st, sy, left, -1, threshold)
        if nxt < 0:
            break
        left = nxt
    while True:
        nxt = _next_above(st, sy, right, +1, threshold)
        if nxt < 0 or st[nxt] > marker_t:
            break
        right = nxt
    return float(st[left]), float(st[right] + cfg.WINDOW_S)


def _next_above(t: np.ndarray, y: np.ndarray, start: int, step: int, threshold: float) -> int:
    j = start + step
    while 0 <= j < len(t) and abs(t[j] - t[start]) <= cfg.SPAN_MAX_GAP_S:
        if y[j] > threshold:
            return j
        j += step
    return -1


def analyze_markers(session: Session, bands: Bands) -> pd.DataFrame:
    """One row per marker press: offline span next to the span the phone logged live."""
    markers = session.events_of("marker")
    phone_spans = session.events_of("marker_span")
    rows = []
    for _, m in markers.iterrows():
        offline = detect_span(bands.t_s, bands.road, float(m["t_s"]))
        row = {
            "tajmer": clock(m["t_s"]), "t_s": float(m["t_s"]), "vrsta": m["kind"],
            "offline_pocetak_s": offline[0] if offline else np.nan,
            "offline_trajanje_s": offline[1] - offline[0] if offline else np.nan,
            "telefon_pocetak_s": np.nan, "telefon_trajanje_s": np.nan,
        }
        near = phone_spans[(phone_spans["t_s"] <= m["t_s"]) & (phone_spans["t_s"] >= m["t_s"] - cfg.SPAN_SEARCH_BEFORE_S - 1)]
        if len(near):
            row["telefon_pocetak_s"] = float(near["t_s"].iloc[-1])
            row["telefon_trajanje_s"] = float(near["duration_s"].iloc[-1])
        rows.append(row)
    return pd.DataFrame(rows)


def idle_intervals(session: Session) -> list[tuple[float, float]]:
    """(start, end) of the LERO intervals, in seconds since session start."""
    starts = session.events_of("idle_start")["t_s"].tolist()
    stops = session.events_of("idle_stop")["t_s"].tolist()
    return [(a, b) for a, b in zip(starts, stops) if b > a]
