"""Engine and road vibration bands, computed again offline from the raw accelerometer."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from . import config as cfg
from .session import Session, clock
from .signals import exp_lowpass, highpass, lowpass, window_rms
from .vehicle_frame import VehicleFrame


@dataclass
class Bands:
    t_s: np.ndarray       # window centres
    engine: np.ndarray    # m/s^2, RMS of all axes above 10 Hz
    road: np.ndarray      # m/s^2, RMS of the vertical axis, 1 to 10 Hz
    total: np.ndarray     # m/s^2, RMS of all axes above about 0.5 Hz


def compute_bands(frame: VehicleFrame) -> Bands:
    fs, t = frame.fs, frame.t_s
    engine = highpass(frame.acc, fs, cfg.ENGINE_HP_HZ)
    vertical = np.sum(frame.acc * frame.up, axis=1)
    road = lowpass(highpass(vertical, fs, cfg.ROAD_HP_HZ), fs, cfg.ROAD_LP_HZ)
    total = frame.acc - exp_lowpass(frame.acc, fs, cfg.TOTAL_HP_TAU_S)

    centres, engine_rms = window_rms(t, np.sum(engine ** 2, axis=1))
    _, road_rms = window_rms(t, road ** 2)
    _, total_rms = window_rms(t, np.sum(total ** 2, axis=1))
    warm = centres < t[0] + cfg.WARMUP_S
    for series in (engine_rms, road_rms, total_rms):
        series[warm] = np.nan
    return Bands(centres, engine_rms, road_rms, total_rms)


def compare_with_phone(bands: Bands, session: Session) -> dict:
    """Correlation and typical ratio between the offline bands and the ones the phone logged live."""
    if not session.has_phone_bands:
        return {}
    d = session.derived
    result = {}
    for name, offline, column in (("engine", bands.engine, "vib_engine_ms2"), ("road", bands.road, "vib_road_ms2")):
        phone = np.interp(bands.t_s, d["t_s"], d[column])
        ok = np.isfinite(offline) & np.isfinite(phone)
        if ok.sum() < 20:
            continue
        result[name] = {
            "corr": float(np.corrcoef(offline[ok], phone[ok])[0, 1]),
            "median_ratio": float(np.median(offline[ok] / np.maximum(phone[ok], 1e-6))),
        }
    return result


def speed_at(t_s: np.ndarray, session: Session) -> np.ndarray:
    return np.interp(t_s, session.gps["t_s"], session.gps["speed_ms"])


def state_stats(bands: Bands, session: Session) -> pd.DataFrame:
    """Engine and road vibration per driving state (standing, then speed ranges)."""
    kmh = speed_at(bands.t_s, session) * 3.6
    states = [
        ("stoji (< 1 km/h)", kmh < cfg.STANDSTILL_MS * 3.6),
        ("7 do 30 km/h", (kmh >= 7) & (kmh < 30)),
        ("30 do 50 km/h", (kmh >= 30) & (kmh < 50)),
        ("50 do 70 km/h", (kmh >= 50) & (kmh < 70)),
        ("preko 70 km/h", kmh >= 70),
    ]
    rows = []
    for label, mask in states:
        ok = mask & np.isfinite(bands.engine) & np.isfinite(bands.road)
        if ok.sum() < 20:
            continue
        rows.append({
            "stanje": label, "trajanje_s": ok.sum() * cfg.WINDOW_S,
            "motor_medijana": np.median(bands.engine[ok]), "motor_p95": np.percentile(bands.engine[ok], 95),
            "put_medijana": np.median(bands.road[ok]), "put_p95": np.percentile(bands.road[ok], 95),
            "put_max": bands.road[ok].max(),
        })
    return pd.DataFrame(rows)


def road_event_candidates(bands: Bands, session: Session, marker_times: np.ndarray) -> pd.DataFrame:
    """Peaks of the road band that stand clearly above their surroundings while driving.

    These are the moments worth checking in the video (and compare with the buttons you pressed).
    """
    road = pd.Series(bands.road)
    baseline = road.rolling(int(20 / cfg.WINDOW_S), center=True, min_periods=50).median()
    rise = (road - baseline).fillna(0.0).to_numpy()
    peaks, _ = find_peaks(rise, height=cfg.SPAN_MIN_RISE, distance=int(2.0 / cfg.WINDOW_S))
    kmh = speed_at(bands.t_s[peaks], session) * 3.6
    rows = []
    for idx, speed in zip(peaks, kmh):
        if speed < 7:
            continue
        t = float(bands.t_s[idx])
        pressed = bool(np.any((marker_times >= t) & (marker_times <= t + cfg.SPAN_SEARCH_BEFORE_S))) if len(marker_times) else False
        rows.append({
            "t_s": t, "tajmer": clock(t), "put_pik": float(bands.road[idx]),
            "porast": float(rise[idx]), "brzina_kmh": float(speed), "marker_pritisnut": pressed,
        })
    return pd.DataFrame(rows).sort_values("porast", ascending=False).reset_index(drop=True) if rows else pd.DataFrame(
        columns=["t_s", "tajmer", "put_pik", "porast", "brzina_kmh", "marker_pritisnut"])
