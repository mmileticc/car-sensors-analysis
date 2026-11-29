"""A synthetic drive with known truth, written in the same CSV layout the phone produces."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from carsensors.session import load_session

FS = 400.0
DURATION = 120.0
START_NS = 5_000_000_000_000          # sessions do not start at time zero
G = 9.81
UP = np.array([0.1, 0.9, 0.4]) / np.linalg.norm([0.1, 0.9, 0.4])
FORWARD = np.array([1.0, 0.0, 0.0]) - UP * UP[0]
FORWARD /= np.linalg.norm(FORWARD)
LEFT = np.cross(UP, FORWARD)
ENGINE_HZ = 28.4
TURN = (60.0, 70.0, 0.15)             # start s, end s, yaw rate rad/s (left)
BUMP_AT = 90.0
MARKER_AT = 91.5


def speed(t):
    """Standing for 20 s, then 8 +- 6 m/s with a 20 s period."""
    return np.where(t < 20, 0.0, 8 + 6 * np.sin(2 * np.pi * (t - 20) / 20))


def long_accel(t):
    return np.where(t < 20, 0.0, 6 * 2 * np.pi / 20 * np.cos(2 * np.pi * (t - 20) / 20))


def yaw_rate(t):
    start, end, rate = TURN
    return np.where((t >= start) & (t < end), rate, 0.0)


def _write(folder: Path) -> None:
    rng = np.random.default_rng(1)
    t = np.arange(0, DURATION, 1 / FS)

    bump = np.where((t >= BUMP_AT) & (t < BUMP_AT + 0.3), 3 * np.sin(2 * np.pi * 3 * (t - BUMP_AT)), 0.0)
    vertical = 0.5 * np.sin(2 * np.pi * ENGINE_HZ * t) + bump
    acc = (G * UP + np.outer(long_accel(t), FORWARD) + np.outer(vertical, UP)
           + rng.normal(0, 0.02, (len(t), 3)))
    gyro = np.outer(yaw_rate(t), UP) + rng.normal(0, 0.002, (len(t), 3))

    def ns(seconds):
        return (np.asarray(seconds) * 1e9).astype(np.int64) + START_NS

    pd.DataFrame({"t_ns": ns(t), "x": acc[:, 0], "y": acc[:, 1], "z": acc[:, 2]}).to_csv(folder / "accel.csv", index=False)
    pd.DataFrame({"t_ns": ns(t), "x": gyro[:, 0], "y": gyro[:, 1], "z": gyro[:, 2]}).to_csv(folder / "gyro.csv", index=False)

    tg = np.arange(0, DURATION, 1.0)
    heading = np.cumsum(yaw_rate(np.arange(0, DURATION, 0.01)))[::100] * 0.01   # rad, positive = left
    pd.DataFrame({
        "t_ns": ns(tg), "received_ns": ns(tg + 0.2), "lat": 44.0, "lon": 20.0,
        "speed_ms": speed(tg), "speed_acc_ms": 0.5, "acc_m": 5.0,
        "bearing_deg": (90 - np.degrees(heading)) % 360, "altitude_m": 100.0,
        "accel_raw_ms2": np.nan, "accel_smoothed_ms2": np.nan,
    }).to_csv(folder / "gps.csv", index=False)

    td = np.arange(0, DURATION, 0.1)
    pd.DataFrame({"t_ns": ns(td), "speed_ms": speed(td)}).to_csv(folder / "derived_10hz.csv", index=False)
    pd.DataFrame({"t_ns": ns(tg), "battery_temp_c": 30.0, "battery_pct": 80, "thermal_status": 0}).to_csv(
        folder / "device.csv", index=False)
    pd.DataFrame([
        {"t_ns": ns(0.0), "type": "session_start"},
        {"t_ns": ns(MARKER_AT), "type": "marker", "kind": "pothole"},
        {"t_ns": ns(DURATION), "type": "session_stop"},
    ]).reindex(columns=["t_ns", "type", "direction", "angle_deg", "duration_s", "peak_lateral_ms2", "kind"]).to_csv(
        folder / "events.csv", index=False)
    (folder / "session.json").write_text(json.dumps({
        "format_version": 2, "session_name": "synthetic", "video": None,
        "time": {"start_elapsed_ns": START_NS, "duration_s": DURATION},
    }), encoding="utf-8")


@pytest.fixture(scope="session")
def session_folder(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("synthetic_session")
    _write(folder)
    return folder


@pytest.fixture(scope="session")
def session(session_folder):
    return load_session(session_folder)
