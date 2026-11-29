"""Estimating the vehicle axes (up, forward, left) from the raw phone data.

The phone sits in a holder at an unknown tilt. "Up" is the slow average of the accelerometer
(gravity). "Forward" is the horizontal direction in which the phone accelerates when GPS says
the car accelerates. Both mirror what the app does live, so the two results can be compared.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import config as cfg
from .session import Session
from .signals import exp_lowpass, resample, uniform_grid, unit


@dataclass
class ForwardEstimate:
    forward: np.ndarray            # unit vector in phone axes
    corr: float                    # correlation of GPS acceleration and projected sensor acceleration
    n_pairs: int                   # GPS fix pairs used for the direction
    gps_accel: np.ndarray          # per GPS interval (all valid ones), for plots
    sensor_accel: np.ndarray       # the same intervals, from the accelerometer
    phone_angle_deg: float | None  # angle to the phone's own live estimate, if logged


@dataclass
class VehicleFrame:
    t_s: np.ndarray                # uniform time axis
    fs: float
    acc: np.ndarray                # raw accelerometer on the uniform axis, (n, 3)
    gyro: np.ndarray               # raw gyroscope on the uniform axis, (n, 3)
    up: np.ndarray                 # unit "up" per sample, (n, 3)
    horizontal: np.ndarray         # smoothed horizontal linear acceleration (no gravity), (n, 3)
    forward: np.ndarray            # unit vector, constant for the session
    left: np.ndarray
    long_accel: np.ndarray         # m/s^2, positive = forward
    lat_accel: np.ndarray          # m/s^2, positive = left
    yaw_rate: np.ndarray           # rad/s, positive = left turn
    estimate: ForwardEstimate | None


def build_vehicle_frame(session: Session) -> VehicleFrame:
    t_src = session.accel["t_s"].to_numpy()
    t, fs = uniform_grid(t_src)
    acc = resample(t_src, session.accel[["x", "y", "z"]].to_numpy(float), t)
    gyro = resample(session.gyro["t_s"].to_numpy(), session.gyro[["x", "y", "z"]].to_numpy(float), t)

    init = acc[: max(int(cfg.GRAVITY_INIT_S * fs), 1)].mean(axis=0)
    gravity = exp_lowpass(acc, fs, cfg.GRAVITY_TAU_S, init=init)
    up = gravity / np.maximum(np.linalg.norm(gravity, axis=1, keepdims=True), 1e-9)

    linear = acc - gravity
    horizontal = linear - up * np.sum(linear * up, axis=1, keepdims=True)
    horizontal = exp_lowpass(horizontal, fs, cfg.HORIZONTAL_TAU_S)

    up_mean = unit(up.mean(axis=0))
    estimate = estimate_forward(t, horizontal, session)
    if estimate is None:
        forward = unit(np.cross(up_mean, [0.0, 0.0, 1.0]) if abs(up_mean[2]) < 0.9 else np.array([1.0, 0, 0]))
    else:
        forward = unit(estimate.forward - up_mean * float(estimate.forward @ up_mean))
    left = unit(np.cross(up_mean, forward))

    return VehicleFrame(
        t_s=t, fs=fs, acc=acc, gyro=gyro, up=up, horizontal=horizontal,
        forward=forward, left=left,
        long_accel=horizontal @ forward,
        lat_accel=horizontal @ left,
        yaw_rate=np.sum(gyro * up, axis=1),
        estimate=estimate,
    )


def estimate_forward(t: np.ndarray, horizontal: np.ndarray, session: Session) -> ForwardEstimate | None:
    """Direction of the car's forward axis in phone coordinates, or None without enough acceleration."""
    gps = session.gps
    if len(gps) < 3:
        return None
    ts = gps["t_s"].to_numpy()
    speed = gps["speed_ms"].to_numpy(float)
    acc_m = gps["acc_m"].to_numpy(float)

    dt = np.diff(ts)
    with np.errstate(divide="ignore", invalid="ignore"):
        gps_accel = np.diff(speed) / dt

    # Mean horizontal sensor acceleration over each GPS interval (prefix sums keep it fast).
    prefix = np.vstack([np.zeros((1, 3)), np.cumsum(horizontal, axis=0)])
    i0 = np.searchsorted(t, ts[:-1])
    i1 = np.searchsorted(t, ts[1:])
    count = i1 - i0
    mean_h = (prefix[i1] - prefix[i0]) / np.maximum(count, 1)[:, None]

    valid = (
        (count > 0) & (dt > 0.5) & (dt < 2.0)
        & (speed[:-1] > cfg.FWD_MIN_SPEED_MS) & (speed[1:] > cfg.FWD_MIN_SPEED_MS)
        & (acc_m[:-1] < cfg.FWD_MAX_GPS_ACC_M) & (acc_m[1:] < cfg.FWD_MAX_GPS_ACC_M)
    )
    strong = valid & (np.abs(gps_accel) > cfg.FWD_MIN_ACCEL)
    if strong.sum() < cfg.FWD_MIN_PAIRS:
        return None

    direction = (mean_h[strong] * gps_accel[strong, None]).sum(axis=0)
    if np.linalg.norm(direction) < 1e-9:
        return None
    forward = unit(direction)

    projected = mean_h @ forward
    corr = float(np.corrcoef(gps_accel[valid], projected[valid])[0, 1]) if valid.sum() > 2 else float("nan")
    return ForwardEstimate(
        forward=forward, corr=corr, n_pairs=int(strong.sum()),
        gps_accel=gps_accel[valid], sensor_accel=projected[valid],
        phone_angle_deg=_angle_to_phone(session, forward),
    )


def _angle_to_phone(session: Session, forward: np.ndarray) -> float | None:
    d = session.derived
    cols = ["fwd_x", "fwd_y", "fwd_z"]
    if not set(cols) <= set(d.columns):
        return None
    rows = d[cols].dropna()
    if rows.empty:
        return None
    phone = unit(rows.median().to_numpy(float))
    return float(np.degrees(np.arccos(np.clip(float(forward @ phone), -1.0, 1.0))))
