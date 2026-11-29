"""Is the recording itself trustworthy? Sampling rate, gaps, GPS quality, heat."""
from __future__ import annotations

import numpy as np

from .i18n import T
from .session import Session


def sensor_timing(t_s: np.ndarray) -> dict:
    """Rate and regularity of one sensor stream."""
    dt = np.diff(t_s)
    median = float(np.median(dt))
    return {
        "n": int(len(t_s)),
        "rate_hz": 1.0 / median,
        "mean_rate_hz": (len(t_s) - 1) / float(t_s[-1] - t_s[0]),
        "dt_std_ms": float(dt.std() * 1e3),
        "dt_max_ms": float(dt.max() * 1e3),
        "gaps": int((dt > 3 * median).sum()),          # holes of 3+ missing samples
        "not_increasing": int((dt <= 0).sum()),
    }


def gps_quality(session: Session) -> dict:
    gps = session.gps
    ts = gps["t_s"].to_numpy()
    speed = gps["speed_ms"].to_numpy(float)
    dt = np.diff(ts)
    distance_m = float(np.sum((speed[1:] + speed[:-1]) / 2 * dt)) if len(ts) > 1 else 0.0
    lag_ms = (gps["recv_s"] - gps["t_s"]).to_numpy() * 1e3 if "recv_s" in gps else np.array([np.nan])
    return {
        "n": int(len(gps)),
        "rate_hz": float(1.0 / np.median(dt)) if len(dt) else float("nan"),
        "gaps_over_2s": int((dt > 2.0).sum()),
        "acc_m_median": float(np.nanmedian(gps["acc_m"])),
        "acc_m_max": float(np.nanmax(gps["acc_m"])),
        "speed_acc_kmh_median": float(np.nanmedian(gps["speed_acc_ms"]) * 3.6),
        "max_speed_kmh": float(np.nanmax(speed) * 3.6),
        "distance_km": distance_m / 1000.0,
        "lag_ms_median": float(np.nanmedian(lag_ms)),
        "lag_ms_p95": float(np.nanpercentile(lag_ms, 95)),
        "lag_ms_max": float(np.nanmax(lag_ms)),
    }


def device_state(session: Session) -> dict:
    d = session.device
    if d.empty:
        return {}
    return {
        "battery_temp_max_c": float(d["battery_temp_c"].max()),
        "battery_temp_min_c": float(d["battery_temp_c"].min()),
        "battery_start_pct": int(d["battery_pct"].iloc[0]),
        "battery_end_pct": int(d["battery_pct"].iloc[-1]),
        "thermal_max": int(d["thermal_status"].max()),
        "thermal_seconds_ge_3": float((d["thermal_status"] >= 3).sum()),  # device rows are 1 Hz
    }


def health_flags(session: Session, accel: dict, gyro: dict, gps: dict, device: dict) -> list[str]:
    """Plain-language warnings; an empty list means nothing suspicious."""
    flags: list[str] = []
    summary = session.meta.get("summary", {})
    if summary.get("write_error"):
        flags.append(T(f"Greška pri upisu na telefonu: {summary['write_error']}", f"Write error on the phone: {summary['write_error']}"))
    for name, s in ((T("akcelerometar", "accelerometer"), accel), (T("žiroskop", "gyroscope"), gyro)):
        if s["gaps"]:
            flags.append(T(f"{name}: {s['gaps']} rupa u uzorcima (3+ uzorka zaredom nedostaje)",
                           f"{name}: {s['gaps']} gaps in the samples (3+ samples in a row missing)"))
        if s["not_increasing"]:
            flags.append(T(f"{name}: {s['not_increasing']} uzoraka sa vremenom koje ne raste",
                           f"{name}: {s['not_increasing']} samples whose time does not increase"))
    if accel["rate_hz"] and abs(accel["rate_hz"] - gyro["rate_hz"]) > 0.05 * accel["rate_hz"]:
        flags.append(T("akcelerometar i žiroskop imaju različitu frekvenciju",
                       "accelerometer and gyroscope run at different rates"))
    if gps["gaps_over_2s"]:
        flags.append(T(f"GPS: {gps['gaps_over_2s']} pauza duže od 2 s", f"GPS: {gps['gaps_over_2s']} pause(s) longer than 2 s"))
    if gps["acc_m_median"] > 15:
        flags.append(T(f"GPS tačnost položaja je loša (medijana {gps['acc_m_median']:.0f} m)",
                       f"GPS position accuracy is poor (median {gps['acc_m_median']:.0f} m)"))
    if device and device.get("thermal_max", 0) >= 3:
        flags.append(T(
            f"telefon se zagrejao (thermal_status do {device['thermal_max']}, "
            f"{device['thermal_seconds_ge_3']:.0f} s na nivou 3 ili više)",
            f"the phone overheated (thermal_status up to {device['thermal_max']}, "
            f"{device['thermal_seconds_ge_3']:.0f} s at level 3 or more)",
        ))
    return flags
