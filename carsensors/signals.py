"""Small signal-processing helpers shared by the analysis modules."""
from __future__ import annotations

import numpy as np
from scipy import signal

from .config import WINDOW_S


def uniform_grid(t_s: np.ndarray, rate_hz: float | None = None) -> tuple[np.ndarray, float]:
    """A regular time grid over [t_s[0], t_s[-1]]; the rate defaults to the measured median rate.

    The sensor timestamps jitter slightly, but filters and FFTs assume evenly spaced samples.
    """
    fs = rate_hz or 1.0 / float(np.median(np.diff(t_s)))
    n = int(np.floor((t_s[-1] - t_s[0]) * fs)) + 1
    return t_s[0] + np.arange(n) / fs, fs


def resample(t_src: np.ndarray, values: np.ndarray, t_dst: np.ndarray) -> np.ndarray:
    """Linear interpolation of a 1-D or (n, k) array onto new times."""
    values = np.asarray(values, dtype=float)
    if values.ndim == 1:
        return np.interp(t_dst, t_src, values)
    return np.column_stack([np.interp(t_dst, t_src, values[:, i]) for i in range(values.shape[1])])


def _filter(sos: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Causal filtering (like the phone), started in steady state for a constant input."""
    x = np.asarray(x, dtype=float)
    zi = signal.sosfilt_zi(sos)
    if x.ndim == 1:
        y, _ = signal.sosfilt(sos, x, zi=zi * x[0])
    else:
        y, _ = signal.sosfilt(sos, x, axis=0, zi=zi[:, :, None] * x[0][None, None, :])
    return y


def highpass(x: np.ndarray, fs: float, cutoff_hz: float, order: int = 2) -> np.ndarray:
    return _filter(signal.butter(order, cutoff_hz, btype="highpass", fs=fs, output="sos"), x)


def lowpass(x: np.ndarray, fs: float, cutoff_hz: float, order: int = 2) -> np.ndarray:
    return _filter(signal.butter(order, cutoff_hz, btype="lowpass", fs=fs, output="sos"), x)


def exp_lowpass(x: np.ndarray, fs: float, tau_s: float, init: np.ndarray | float | None = None) -> np.ndarray:
    """First-order low-pass with time constant `tau_s`; starts at `init` (default: the first sample)."""
    x = np.asarray(x, dtype=float)
    a = 1.0 - np.exp(-1.0 / (fs * tau_s))
    b, den = [a], [1.0, a - 1.0]
    start = x[0] if init is None else np.asarray(init, dtype=float)
    zi = signal.lfilter_zi(b, den)
    if x.ndim == 1:
        y, _ = signal.lfilter(b, den, x, zi=zi * start)
    else:
        y, _ = signal.lfilter(b, den, x, axis=0, zi=zi[:, None] * start[None, :])
    return y


def window_rms(t_s: np.ndarray, power: np.ndarray, window_s: float = WINDOW_S) -> tuple[np.ndarray, np.ndarray]:
    """sqrt(mean(power)) per fixed window. `power` is already squared (and summed over axes).

    Windows are aligned to multiples of `window_s` from time zero, so every series shares one grid.
    Returns window centres and values; empty windows are NaN.
    """
    idx = np.floor(t_s / window_s).astype(np.int64)
    first = idx.min()
    idx = idx - first
    sums = np.bincount(idx, weights=power)
    counts = np.bincount(idx)
    with np.errstate(invalid="ignore", divide="ignore"):
        rms = np.sqrt(np.where(counts > 0, sums / counts, np.nan))
    centres = (first + np.arange(len(rms)) + 0.5) * window_s
    return centres, rms


def wrap_pi(angle_rad: np.ndarray) -> np.ndarray:
    """Wraps angles to (-pi, pi]."""
    return (np.asarray(angle_rad) + np.pi) % (2 * np.pi) - np.pi


def unit(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-12)
