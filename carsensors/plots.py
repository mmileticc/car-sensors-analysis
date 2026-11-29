"""All figures. Each function saves one PNG and returns its file name."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no window: figures go straight to files
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from .analysis_types import Analysis
from .i18n import T
from .session import clock
from .signals import exp_lowpass

DPI = 110
TURN_COLORS = {"left": "#4aa3ff", "right": "#ffb74d"}
MARKER_COLORS = {"pothole": "#d9534f", "speed_bump": "#a65fc4", "other": "#888888"}


def _time_axis(ax) -> None:
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: clock(x)))
    ax.set_xlabel(T("tajmer (m:ss)", "timer (m:ss)"))
    ax.grid(alpha=0.25)


def _save(fig, out: Path, name: str) -> str:
    if fig.get_layout_engine() is None:   # constrained layout (used with colorbars) lays itself out
        fig.tight_layout()
    fig.savefig(out / name, dpi=DPI)
    plt.close(fig)
    return name


def plot_overview(a: Analysis, out: Path) -> str:
    s, f = a.session, a.frame
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(14, 9))
    axes[0].plot(s.gps["t_s"], s.gps["speed_ms"] * 3.6, color="#2e7d32")
    axes[0].set_ylabel(T("GPS brzina (km/h)", "GPS speed (km/h)"))
    for turn in a.turns:
        for ax in axes:
            ax.axvspan(turn.start_s, turn.end_s, color=TURN_COLORS[turn.direction], alpha=0.25)

    step = max(int(round(f.fs / 10)), 1)
    axes[1].plot(f.t_s[::step], f.long_accel[::step], color="#1565c0", lw=0.8, label=T("akcelerometar (napred)", "accelerometer (forward)"))
    gps_accel = np.gradient(s.gps["speed_ms"].to_numpy(float), s.gps["t_s"].to_numpy())
    axes[1].plot(s.gps["t_s"], gps_accel, color="#e65100", lw=1.2, label=T("GPS (razlika brzina)", "GPS (speed difference)"))
    axes[1].set_ylabel(T("ubrzanje (m/s²)", "acceleration (m/s²)"))
    axes[1].legend(loc="upper right")

    speed = np.interp(f.t_s[::step], s.gps["t_s"], s.gps["speed_ms"])
    yaw = exp_lowpass(f.yaw_rate, f.fs, 0.3)[::step]          # smoothed like the lateral check
    lat = exp_lowpass(f.lat_accel, f.fs, 0.3)[::step]
    axes[2].plot(f.t_s[::step], lat, color="#1565c0", lw=0.9, label=T("akcelerometar (levo)", "accelerometer (left)"))
    axes[2].plot(f.t_s[::step], speed * yaw, color="#e65100", lw=0.9, label=T("brzina × žiroskop", "speed × gyroscope"))
    axes[2].set_ylabel(T("bočno ubrzanje (m/s²)", "lateral acceleration (m/s²)"))
    axes[2].legend(loc="upper right")
    axes[0].set_title(T("Pregled vožnje (plavo = levo skretanje, narandžasto = desno)", "Drive overview (blue = left turn, orange = right turn)"))
    _time_axis(axes[2])
    return _save(fig, out, T("pregled.png", "overview.png"))


def plot_vibration(a: Analysis, out: Path) -> str:
    s, b = a.session, a.bands
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(14, 9), gridspec_kw={"height_ratios": [1, 1, 1]})
    axes[0].plot(b.t_s, b.engine, color="#2e7d32", lw=0.8)
    axes[0].set_ylabel(T("motor (m/s²)\n> 10 Hz", "engine (m/s²)\n> 10 Hz"))
    axes[1].plot(b.t_s, b.road, color="#1565c0", lw=0.8)
    axes[1].set_ylabel(T("put (m/s²)\n1–10 Hz", "road (m/s²)\n1–10 Hz"))
    axes[2].plot(s.gps["t_s"], s.gps["speed_ms"] * 3.6, color="#555555")
    axes[2].set_ylabel(T("brzina (km/h)", "speed (km/h)"))

    for start, end in a.idle:
        for ax in axes:
            ax.axvspan(start, end, color="#66bb6a", alpha=0.2)
    if not a.markers.empty:
        for _, m in a.markers.iterrows():
            color = MARKER_COLORS.get(m["vrsta"], "#888888")
            for ax in axes:
                ax.axvline(m["t_s"], color=color, ls="--", lw=1)
            if np.isfinite(m["offline_pocetak_s"]):
                axes[1].axvspan(m["offline_pocetak_s"], m["offline_pocetak_s"] + m["offline_trajanje_s"], color=color, alpha=0.25)
    if not a.candidates.empty:
        top = a.candidates.head(15)
        axes[1].plot(top["t_s"], top["put_pik"], "v", color="#d9534f", ms=6, label=T("najjači udari (kandidati)", "strongest hits (candidates)"))
        axes[1].legend(loc="upper right")
    axes[0].set_title(T("Vibracije: motor i put (isprekidano = tvoji markeri, zeleno = LERO)", "Vibration: engine and road (dashed = your markers, green = idle)"))
    _time_axis(axes[2])
    return _save(fig, out, T("vibracije.png", "vibration.png"))


def plot_spectrogram(a: Analysis, out: Path) -> str:
    sp, track = a.spectrogram, a.track
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(14, 8), gridspec_kw={"height_ratios": [3, 1]},
                             layout="constrained")
    db = 10 * np.log10(sp.power + 1e-18)
    mesh = axes[0].pcolormesh(sp.t_s, sp.freq_hz, db, shading="auto", cmap="magma",
                              vmin=np.percentile(db, 5), vmax=np.percentile(db, 99.5))
    good = track["strength"] > 8
    axes[0].plot(track["t_s"][good], track["freq_hz"][good], ".", color="#80deea", ms=3, label=T("najjača linija", "strongest line"))
    axes[0].set_ylim(0, 90)
    axes[0].set_ylabel(T("frekvencija (Hz)", "frequency (Hz)"))
    axes[0].legend(loc="upper right")
    # The colorbar takes its width from BOTH panels, so the two time axes stay exactly the same length.
    fig.colorbar(mesh, ax=list(axes), label="dB", pad=0.01)
    axes[1].plot(track["t_s"], track["speed_kmh"], color="#555555")
    axes[1].set_ylabel(T("brzina (km/h)", "speed (km/h)"))
    axes[0].set_title(T("Spektrogram vibracija (svetle vodoravne linije = harmonici motora)", "Vibration spectrogram (bright horizontal lines = engine harmonics)"))
    axes[1].set_xlim(0, a.session.duration_s)   # the same range as the other figures
    _time_axis(axes[1])
    return _save(fig, out, T("spektrogram.png", "spectrogram.png"))


def plot_checks(a: Analysis, out: Path) -> str:
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    e = a.frame.estimate
    if e is not None:
        axes[0].scatter(e.gps_accel, e.sensor_accel, s=8, alpha=0.5)
        lim = float(np.nanmax(np.abs(e.gps_accel))) * 1.1
        axes[0].plot([-lim, lim], [-lim, lim], "k--", lw=0.8)
        axes[0].set_title(T(f"Ubrzanje: GPS naspram akcelerometra (r = {e.corr:.2f})", f"Acceleration: GPS vs accelerometer (r = {e.corr:.2f})"))
    axes[0].set_xlabel("GPS (m/s²)")
    axes[0].set_ylabel(T("akcelerometar (m/s²)", "accelerometer (m/s²)"))

    lat = a.lateral
    if "x" in lat:
        axes[1].scatter(lat["x"], lat["y"], s=6, alpha=0.4)
        xs = np.array([lat["x"].min(), lat["x"].max()])
        axes[1].plot(xs, lat["slope"] * xs + lat["intercept"], "r-", lw=1)
        axes[1].plot(xs, xs, "k--", lw=0.8)
        axes[1].set_title(T(f"Bočno ubrzanje (r = {lat['corr']:.2f}, nagib = {lat['slope']:.2f})", f"Lateral acceleration (r = {lat['corr']:.2f}, slope = {lat['slope']:.2f})"))
    axes[1].set_xlabel(T("brzina × žiroskop (m/s²)", "speed × gyroscope (m/s²)"))
    axes[1].set_ylabel(T("akcelerometar levo (m/s²)", "accelerometer left (m/s²)"))

    head = a.heading
    if "x" in head:
        axes[2].scatter(np.degrees(head["x"]), np.degrees(head["y"]), s=8, alpha=0.5)
        lim = float(np.degrees(np.abs(head["x"]).max())) * 1.1
        axes[2].plot([-lim, lim], [-lim, lim], "k--", lw=0.8)
        axes[2].set_title(T(f"Promena smera: GPS naspram žiroskopa (r = {head['corr']:.3f})", f"Heading change: GPS vs gyroscope (r = {head['corr']:.3f})"))
    axes[2].set_xlabel(T("GPS smer (° po koraku)", "GPS heading (° per step)"))
    axes[2].set_ylabel(T("žiroskop (° po koraku)", "gyroscope (° per step)"))
    for ax in axes:
        ax.grid(alpha=0.25)
    return _save(fig, out, T("provere.png", "checks.png"))


def plot_health(a: Analysis, out: Path) -> str:
    s = a.session
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    dt_ms = np.diff(s.accel["t_s"].to_numpy()) * 1e3
    axes[0].hist(dt_ms, bins=100, range=(0, min(float(dt_ms.max()), 10.0)), color="#1565c0")
    axes[0].set_yscale("log")
    axes[0].set_title(T("Razmak između uzoraka akcelerometra", "Spacing between accelerometer samples"))
    axes[0].set_xlabel("ms")

    axes[1].plot(s.gps["t_s"], s.gps["acc_m"], color="#2e7d32", label=T("tačnost položaja (m)", "position accuracy (m)"))
    axes[1].plot(s.gps["t_s"], s.gps["speed_acc_ms"] * 3.6, color="#e65100", label=T("tačnost brzine (km/h)", "speed accuracy (km/h)"))
    axes[1].set_title(T("GPS tačnost", "GPS accuracy"))
    axes[1].legend()
    axes[1].set_xlabel("s")

    if not s.device.empty:
        axes[2].plot(s.device["t_s"], s.device["battery_temp_c"], color="#d9534f", label=T("temperatura baterije (°C)", "battery temperature (°C)"))
        ax2 = axes[2].twinx()
        ax2.step(s.device["t_s"], s.device["thermal_status"], color="#555555", where="post")
        ax2.set_ylabel("thermal_status")
        axes[2].set_title(T("Zagrevanje", "Heating"))
        axes[2].legend(loc="upper left")
        axes[2].set_xlabel("s")
    for ax in axes:
        ax.grid(alpha=0.25)
    return _save(fig, out, T("zdravlje.png", "health.png"))


def make_all(a: Analysis, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    return [
        plot_overview(a, out), plot_vibration(a, out), plot_spectrogram(a, out),
        plot_checks(a, out), plot_health(a, out),
    ]
