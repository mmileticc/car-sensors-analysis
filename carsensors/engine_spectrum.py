"""Engine frequency: spectrogram, dominant-frequency track and idle spectrum peaks.

Without the real RPM (an OBD2 adapter would give it) the order of the strongest line is unknown:
for a 4-stroke 4-cylinder engine the 2nd order (2 firings per revolution) is usually the strongest,
so rpm = 30 * f; if the strongest line were the 1st order, rpm = 60 * f. Both are reported.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import signal

from . import config as cfg
from .session import Session
from .signals import highpass
from .vehicle_frame import VehicleFrame

SPECTRUM_HP_HZ = 3.0        # removes gravity and slow body motion before the spectrum
SEGMENT_S = 4.0             # spectrogram window: 0.25 Hz resolution
OVERLAP = 0.75
TRACK_BAND_HZ = (8.0, 90.0)
PLOT_MAX_HZ = 120.0


@dataclass
class Spectrogram:
    freq_hz: np.ndarray
    t_s: np.ndarray
    power: np.ndarray       # (n_freq, n_time), summed over the three axes


def engine_spectrogram(frame: VehicleFrame) -> Spectrogram:
    x = highpass(frame.acc, frame.fs, SPECTRUM_HP_HZ)
    nperseg = int(SEGMENT_S * frame.fs)
    total = None
    for axis in range(3):
        f, tt, s = signal.spectrogram(
            x[:, axis], fs=frame.fs, nperseg=nperseg, noverlap=int(nperseg * OVERLAP), mode="psd",
        )
        total = s if total is None else total + s
    keep = f <= PLOT_MAX_HZ
    return Spectrogram(freq_hz=f[keep], t_s=frame.t_s[0] + tt, power=total[keep])


def track_dominant(spec: Spectrogram, session: Session) -> pd.DataFrame:
    """Strongest spectral line per time column, with how much it stands out from the band median."""
    lo, hi = TRACK_BAND_HZ
    band = (spec.freq_hz >= lo) & (spec.freq_hz <= hi)
    power = spec.power[band]
    freqs = spec.freq_hz[band]
    peak = power.argmax(axis=0)
    columns = np.arange(power.shape[1])
    strength = power[peak, columns] / (np.median(power, axis=0) + 1e-18)
    speed_kmh = np.interp(spec.t_s, session.gps["t_s"], session.gps["speed_ms"]) * 3.6
    freq = freqs[peak]
    return pd.DataFrame({
        "t_s": spec.t_s, "freq_hz": freq, "strength": strength, "speed_kmh": speed_kmh,
        "rpm_if_2nd_order": freq * 30.0, "rpm_if_1st_order": freq * 60.0,
    })


def stationary_segments(session: Session, min_len_s: float = 3.0) -> list[tuple[float, float]]:
    """Time ranges where GPS says the car stands still for at least `min_len_s`."""
    t = session.derived["t_s"].to_numpy()
    speed = session.derived["speed_ms"].to_numpy(float)
    still = np.nan_to_num(speed, nan=99.0) < cfg.STANDSTILL_MS
    segments, start = [], None
    for i, flag in enumerate(still):
        if flag and start is None:
            start = t[i]
        if (not flag or i == len(still) - 1) and start is not None:
            end = t[i]
            if end - start >= min_len_s:
                segments.append((float(start), float(end)))
            start = None
    return segments


def merge_segments(*groups: list[tuple[float, float]], min_len_s: float = 3.0) -> list[tuple[float, float]]:
    """Union of several lists of (start, end) ranges; overlapping ranges are joined, short ones dropped."""
    merged: list[tuple[float, float]] = []
    for start, end in sorted(span for group in groups for span in group):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return [(a, b) for a, b in merged if b - a >= min_len_s]


def idle_peaks(frame: VehicleFrame, segments: list[tuple[float, float]], top: int = 6) -> pd.DataFrame:
    """Welch spectrum over the given segments (summed over axes) and its most prominent lines.

    The window is 8 s (0.125 Hz resolution) when the segments are long enough, and shrinks to half of
    the longest segment (at least 2 s) otherwise; segments shorter than the window are skipped.
    """
    longest = max((end - start for start, end in segments), default=0.0)
    nperseg = int(min(8.0, max(2.0, longest / 2)) * frame.fs)
    x = highpass(frame.acc, frame.fs, SPECTRUM_HP_HZ)
    total, weight, freqs = None, 0.0, None
    for start, end in segments:
        i0 = np.searchsorted(frame.t_s, start)
        i1 = np.searchsorted(frame.t_s, end)
        if i1 - i0 < nperseg:
            continue
        psd = None
        for axis in range(3):
            freqs, p = signal.welch(x[i0:i1, axis], fs=frame.fs, nperseg=nperseg)
            psd = p if psd is None else psd + p
        total = psd * (i1 - i0) if total is None else total + psd * (i1 - i0)
        weight += i1 - i0
    if total is None:
        return pd.DataFrame(columns=["freq_hz", "prominence_db", "rpm_if_2nd_order", "rpm_if_1st_order"])
    psd = total / weight
    band = (freqs >= 5.0) & (freqs <= 100.0)
    db = 10 * np.log10(psd[band] + 1e-18)
    peaks, props = signal.find_peaks(db, prominence=6.0)
    order = np.argsort(props["prominences"])[::-1][:top]
    f = freqs[band][peaks[order]]
    return pd.DataFrame({
        "freq_hz": f, "prominence_db": props["prominences"][order],
        "rpm_if_2nd_order": f * 30.0, "rpm_if_1st_order": f * 60.0,
    })
