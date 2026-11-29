"""Turn detection from the gyroscope, and checks of the gyroscope against GPS and the accelerometer."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config as cfg
from .session import Session
from .signals import exp_lowpass, wrap_pi
from .vehicle_frame import VehicleFrame

ANALYSIS_RATE_HZ = 20.0


@dataclass
class Turn:
    start_s: float
    end_s: float
    angle_deg: float      # positive = left
    duration_s: float
    peak_yaw_rad_s: float

    @property
    def direction(self) -> str:
        return "left" if self.angle_deg > 0 else "right"

    @property
    def kind(self) -> str:
        big = abs(self.angle_deg) >= cfg.INTERSECTION_MIN_DEG and self.duration_s < cfg.INTERSECTION_MAX_S
        return "intersection" if big else "curve"


def detect_turns(frame: VehicleFrame, session: Session) -> list[Turn]:
    """Same rule as the app: hysteresis on the smoothed yaw rate, enough speed, at least 15 degrees."""
    step = max(int(round(frame.fs / ANALYSIS_RATE_HZ)), 1)
    dt = step / frame.fs
    yaw = exp_lowpass(frame.yaw_rate, frame.fs, cfg.YAW_TAU_S)[::step]
    t = frame.t_s[::step]
    speed = np.interp(t, session.gps["t_s"], session.gps["speed_ms"])

    turns: list[Turn] = []
    active = False
    start = last_loud = 0
    quiet = 0.0
    for i in range(len(t)):
        loud = abs(yaw[i]) >= cfg.TURN_OFF_RAD_S and speed[i] >= cfg.TURN_MIN_SPEED_MS
        if not active:
            if abs(yaw[i]) > cfg.TURN_ON_RAD_S and speed[i] >= cfg.TURN_MIN_SPEED_MS:
                active, start, last_loud, quiet = True, i, i, 0.0
            continue
        if loud:
            last_loud, quiet = i, 0.0
        else:
            quiet += dt
        if quiet >= cfg.TURN_END_QUIET_S:
            _close_turn(turns, t, yaw, start, last_loud, dt)
            active = False
    if active:
        _close_turn(turns, t, yaw, start, last_loud, dt)
    return turns


def _close_turn(turns: list[Turn], t: np.ndarray, yaw: np.ndarray, start: int, end: int, dt: float) -> None:
    duration = (end - start + 1) * dt
    angle = float(np.degrees(yaw[start:end + 1].sum() * dt))
    if duration >= cfg.TURN_MIN_ONSET_S and abs(angle) >= cfg.TURN_MIN_DEG:
        turns.append(Turn(float(t[start]), float(t[end]), angle, duration, float(np.abs(yaw[start:end + 1]).max())))


def compare_with_phone(turns: list[Turn], session: Session) -> pd.DataFrame:
    """One row per turn found offline, with the phone's turn that ended closest to it (if any)."""
    phone = session.events_of("turn")
    rows = []
    for turn in turns:
        row = {
            "start_s": turn.start_s, "end_s": turn.end_s, "direction": turn.direction,
            "angle_deg": turn.angle_deg, "duration_s": turn.duration_s, "kind": turn.kind,
            "phone_direction": None, "phone_angle_deg": np.nan, "phone_kind": None,
        }
        if not phone.empty:
            # The phone logs a turn about a second after it ended.
            gap = (phone["t_s"] - turn.end_s).abs()
            j = int(gap.idxmin())
            if gap[j] < 5.0:
                row["phone_direction"] = phone.loc[j, "direction"]
                row["phone_angle_deg"] = float(phone.loc[j, "angle_deg"])
                row["phone_kind"] = phone.loc[j, "kind"]
        rows.append(row)
    return pd.DataFrame(rows)


def lateral_check(frame: VehicleFrame, session: Session) -> dict:
    """Lateral acceleration from the accelerometer against speed * yaw rate from GPS and gyroscope.

    In a steady turn they are the same quantity, so slope near 1 and high correlation mean the
    axes are right and the sensors agree.
    """
    step = max(int(round(frame.fs / 10)), 1)
    t = frame.t_s[::step]
    speed = np.interp(t, session.gps["t_s"], session.gps["speed_ms"])
    yaw = exp_lowpass(frame.yaw_rate, frame.fs, 0.3)[::step]
    lat = exp_lowpass(frame.lat_accel, frame.fs, 0.3)[::step]
    expected = speed * yaw
    mask = (np.abs(yaw) > 0.03) & (speed > cfg.TURN_MIN_SPEED_MS)
    if mask.sum() < 20:
        return {"n": int(mask.sum())}
    slope, intercept = np.polyfit(expected[mask], lat[mask], 1)
    return {
        "n": int(mask.sum()),
        "corr": float(np.corrcoef(expected[mask], lat[mask])[0, 1]),
        "slope": float(slope),
        "intercept": float(intercept),
        "x": expected[mask], "y": lat[mask],
    }


def heading_check(frame: VehicleFrame, session: Session) -> dict:
    """Heading change between GPS fixes from the gyroscope against the GPS bearing."""
    gps = session.gps
    ts = gps["t_s"].to_numpy()
    speed = gps["speed_ms"].to_numpy(float)
    bearing = np.radians(gps["bearing_deg"].to_numpy(float))

    psi = np.cumsum(frame.yaw_rate) / frame.fs        # integrated heading, positive = left
    psi_at = np.interp(ts, frame.t_s, psi)
    d_gyro = np.diff(psi_at)
    d_gps = -wrap_pi(np.diff(bearing))                # bearing grows clockwise, yaw counter-clockwise
    mask = (speed[1:] > cfg.TURN_MIN_SPEED_MS) & (speed[:-1] > cfg.TURN_MIN_SPEED_MS) & np.isfinite(d_gps)
    if mask.sum() < 20:
        return {"n": int(mask.sum())}
    slope, _ = np.polyfit(d_gps[mask], d_gyro[mask], 1)
    return {
        "n": int(mask.sum()),
        "corr": float(np.corrcoef(d_gps[mask], d_gyro[mask])[0, 1]),
        "slope": float(slope),
        "x": d_gps[mask], "y": d_gyro[mask],
    }
