"""Writes report.md: numbers, tables and the list of figures, in Serbian or English (see `i18n`)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .analysis_types import Analysis
from .i18n import T, localize
from .session import clock


def md_table(df: pd.DataFrame, decimals: int = 2) -> str:
    """A pipe table without the `tabulate` dependency."""
    if df.empty:
        return T("_nema podataka_\n", "_no data_\n")

    def cell(v) -> str:
        if isinstance(v, (float, np.floating)):
            return "-" if not np.isfinite(v) else f"{v:.{decimals}f}"
        return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)

    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def _verdict(value: float | None, good: float, ok: float) -> str:
    if value is None or not np.isfinite(value):
        return T("nema podatka", "no data")
    return (T("dobro", "good") if value >= good
            else T("prihvatljivo", "acceptable") if value >= ok else T("slabo", "poor"))


def _phone_angle_note(a: Analysis) -> str:
    angle = a.frame.estimate.phone_angle_deg if a.frame.estimate else None
    if angle is None:
        return ""
    note = T(f" Ugao prema osi koju je telefon izračunao uživo: {angle:.1f}°.",
             f" Angle to the axis the phone computed live: {angle:.1f}°.")
    if a.session.format_version < 2:
        note += T(" (Stara sesija: telefon je tada koristio neupotrebljiv TYPE_GRAVITY, pa se razlika očekuje.)",
                  " (Old session: the phone used the unusable TYPE_GRAVITY then, so a difference is expected.)")
    return note


def summary_lines(a: Analysis) -> list[str]:
    lines = []
    t = a.timing["accel"]
    lines.append(T(f"Akcelerometar radi na {t['rate_hz']:.1f} Hz, odstupanje razmaka uzoraka {t['dt_std_ms']:.3f} ms, "
                   f"{t['gaps']} rupa u uzorcima.",
                   f"The accelerometer runs at {t['rate_hz']:.1f} Hz, sample spacing deviation {t['dt_std_ms']:.3f} ms, "
                   f"{t['gaps']} gaps in the samples."))
    lines.append(T(f"GPS: {a.gps['rate_hz']:.2f} Hz, medijana tačnosti položaja {a.gps['acc_m_median']:.1f} m, "
                   f"pređeno {a.gps['distance_km']:.2f} km, najveća brzina {a.gps['max_speed_kmh']:.0f} km/h.",
                   f"GPS: {a.gps['rate_hz']:.2f} Hz, median position accuracy {a.gps['acc_m_median']:.1f} m, "
                   f"distance {a.gps['distance_km']:.2f} km, top speed {a.gps['max_speed_kmh']:.0f} km/h."))
    e = a.frame.estimate
    if e is not None:
        lines.append(T(f"Ubrzanje: korelacija GPS i akcelerometra {e.corr:.2f} ({_verdict(e.corr, 0.8, 0.6)}), "
                       f"{e.n_pairs} intervala sa jasnim ubrzanjem.",
                       f"Acceleration: GPS vs accelerometer correlation {e.corr:.2f} ({_verdict(e.corr, 0.8, 0.6)}), "
                       f"{e.n_pairs} intervals with clear acceleration.")
                     + _phone_angle_note(a))
    else:
        lines.append(T("Ubrzanje: nema dovoljno jasnog ubrzanja ili kočenja da bi se odredila osa napred.",
                       "Acceleration: not enough clear acceleration or braking to find the forward axis."))
    if "corr" in a.heading:
        lines.append(T(f"Smer kretanja: korelacija žiroskopa i GPS-a {a.heading['corr']:.3f}, nagib {a.heading['slope']:.2f} "
                       f"({_verdict(a.heading['corr'], 0.95, 0.85)}).",
                       f"Heading: gyroscope vs GPS correlation {a.heading['corr']:.3f}, slope {a.heading['slope']:.2f} "
                       f"({_verdict(a.heading['corr'], 0.95, 0.85)})."))
    if "corr" in a.lateral:
        lines.append(T(f"Bočno ubrzanje: korelacija {a.lateral['corr']:.2f}, nagib {a.lateral['slope']:.2f} "
                       "(treba da bude blizu 1).",
                       f"Lateral acceleration: correlation {a.lateral['corr']:.2f}, slope {a.lateral['slope']:.2f} "
                       "(should be close to 1)."))
    lines.append(T(f"Skretanja: {len(a.turns)} nađeno u ovoj analizi.", f"Turns: {len(a.turns)} found in this analysis."))
    return lines


def write_report(a: Analysis, out: Path, figures: list[str]) -> Path:
    s = a.session
    out.mkdir(parents=True, exist_ok=True)
    md: list[str] = []
    add = md.append

    add(T(f"# Analiza sesije {s.name}\n", f"# Session analysis {s.name}\n"))
    model = s.meta.get("device", {}).get("model", "?")
    add(T(f"Trajanje {clock(s.duration_s)} ({s.duration_s:.0f} s), format sesije v{s.format_version}, "
          f"{'sa videom' if s.has_video else 'bez videa'}, uređaj {model}.\n",
          f"Duration {clock(s.duration_s)} ({s.duration_s:.0f} s), session format v{s.format_version}, "
          f"{'with video' if s.has_video else 'without video'}, device {model}.\n"))

    add(T("## Sažetak\n", "## Summary\n"))
    for line in summary_lines(a):
        add(f"- {line}")
    if a.flags:
        add(T("\n**Pažnja:**\n", "\n**Warnings:**\n"))
        for flag in a.flags:
            add(f"- {flag}")
    else:
        add(T("\nNijedno upozorenje o kvalitetu snimka.", "\nNo warnings about the quality of the recording."))
    add("")

    add(T("## Zdravlje podataka\n", "## Data health\n"))
    rows = [{T("senzor", "sensor"): n, T("uzoraka", "samples"): v["n"], "Hz": v["rate_hz"],
             T("odstupanje_ms", "deviation_ms"): v["dt_std_ms"],
             T("najduži_razmak_ms", "longest_gap_ms"): v["dt_max_ms"], T("rupe", "gaps"): v["gaps"]}
            for n, v in a.timing.items()]
    add(md_table(pd.DataFrame(rows), 3))
    g = a.gps
    add(T(f"GPS: {g['n']} očitavanja, {g['rate_hz']:.2f} Hz; tačnost položaja medijana {g['acc_m_median']:.1f} m "
          f"(najgora {g['acc_m_max']:.1f} m); tačnost brzine oko ±{g['speed_acc_kmh_median']:.1f} km/h; "
          f"kašnjenje prijema medijana {g['lag_ms_median']:.0f} ms (najviše {g['lag_ms_max']:.0f} ms).\n",
          f"GPS: {g['n']} fixes, {g['rate_hz']:.2f} Hz; position accuracy median {g['acc_m_median']:.1f} m "
          f"(worst {g['acc_m_max']:.1f} m); speed accuracy about ±{g['speed_acc_kmh_median']:.1f} km/h; "
          f"reception delay median {g['lag_ms_median']:.0f} ms (max {g['lag_ms_max']:.0f} ms).\n"))
    if a.device:
        d = a.device
        add(T(f"Uređaj: baterija {d['battery_start_pct']}% → {d['battery_end_pct']}%, temperatura baterije "
              f"{d['battery_temp_min_c']:.1f} do {d['battery_temp_max_c']:.1f} °C, najviši thermal_status {d['thermal_max']}.\n",
              f"Device: battery {d['battery_start_pct']}% → {d['battery_end_pct']}%, battery temperature "
              f"{d['battery_temp_min_c']:.1f} to {d['battery_temp_max_c']:.1f} °C, highest thermal_status {d['thermal_max']}.\n"))

    add(T("## Osa vozila i ubrzanje\n", "## Vehicle axis and acceleration\n"))
    e = a.frame.estimate
    if e is not None:
        f = e.forward
        add(T(f"Osa napred u koordinatama telefona: ({f[0]:.2f}, {f[1]:.2f}, {f[2]:.2f}). "
              f"Korelacija GPS ubrzanja i akcelerometra: **{e.corr:.2f}**.\n",
              f"Forward axis in phone coordinates: ({f[0]:.2f}, {f[1]:.2f}, {f[2]:.2f}). "
              f"Correlation of GPS acceleration and accelerometer: **{e.corr:.2f}**.\n"))
    else:
        add(T("Osa napred nije mogla da se odredi (premalo jasnog ubrzanja uz dobar GPS).\n",
              "The forward axis could not be determined (too little clear acceleration with a good GPS).\n"))

    add(T("## Skretanja\n", "## Turns\n"))
    if not a.turn_table.empty:
        table = a.turn_table.copy()
        table.insert(0, "tajmer", table["start_s"].map(clock))
        add(md_table(localize(table.drop(columns=["start_s", "end_s"])), 1))
    else:
        add(T("Nijedno skretanje nije nađeno.\n", "No turn was found.\n"))
    add(T("Napomena: S-krivine (levo pa desno) se poništavaju jer se meri ukupan ugao, kao i u aplikaciji.\n",
          "Note: S-curves (left then right) cancel out because the total angle is measured, as in the app.\n"))

    add(T("## Motor (frekvencije)\n", "## Engine (frequencies)\n"))
    if not a.idle_peaks.empty:
        add(T("Najjače linije u spektru dok auto stoji (LERO intervali i mirovanje po GPS-u zajedno). Bez OBD2 se ne zna da li je to 1. ili 2. red, "
              "pa su date obe procene obrtaja:\n",
              "Strongest lines in the spectrum while the car stands (idle intervals and GPS standstill together). "
              "Without OBD2 it is not known whether this is the 1st or 2nd order, so both rpm estimates are given:\n"))
        add(md_table(a.idle_peaks, 1))
    else:
        add(T("Nema dovoljno dugog mirovanja (nekoliko sekundi) za spektar u praznom hodu.\n",
              "Not enough standstill (a few seconds) for an idle spectrum.\n"))
    tr = a.track[a.track["strength"] > 8]
    if len(tr):
        bins = [(0, 1, T("stoji", "standing")), (7, 30, T("7 do 30 km/h", "7 to 30 km/h")),
                (30, 50, T("30 do 50 km/h", "30 to 50 km/h")), (50, 200, T("preko 50 km/h", "over 50 km/h"))]
        rows = []
        for lo, hi, label in bins:
            sel = tr[(tr["speed_kmh"] >= lo) & (tr["speed_kmh"] < hi)]
            if len(sel) >= 3:
                rows.append({T("stanje", "state"): label,
                             T("najjača_linija_Hz_medijana", "strongest_line_Hz_median"): sel["freq_hz"].median(),
                             T("uzoraka", "samples"): len(sel)})
        add(T("\nNajjača linija po stanju vožnje:\n", "\nStrongest line by driving state:\n"))
        add(md_table(pd.DataFrame(rows), 1))

    add(T("## Vibracije\n", "## Vibration\n"))
    add(md_table(localize(a.state_stats), 2))
    if a.band_comparison:
        rows = [{T("opseg", "band"): k, T("korelacija_sa_telefonom", "correlation_with_phone"): v["corr"],
                 T("odnos_medijana", "median_ratio"): v["median_ratio"]}
                for k, v in a.band_comparison.items()]
        add(T("Poređenje sa onim što je telefon izračunao uživo (odnos blizu 1 = isto):\n",
              "Comparison with what the phone computed live (a ratio near 1 = the same):\n"))
        add(md_table(pd.DataFrame(rows), 3))
    elif not s.has_phone_bands:
        add(T("Ova sesija je starog formata: telefon nije zasebno logovao motor i put, pa nema poređenja.\n",
              "This session has the old format: the phone did not log engine and road separately, so there is no comparison.\n"))

    add(T("## Markeri\n", "## Markers\n"))
    if a.markers.empty:
        add(T("Nijedan marker nije pritisnut u ovoj sesiji.\n", "No marker was pressed in this session.\n"))
    else:
        add(md_table(localize(a.markers.drop(columns=["t_s"])), 2))
    add(T("### Najjači udari u putnom opsegu (kandidati za proveru u videu)\n",
          "### Strongest hits in the road band (candidates to check in the video)\n"))
    add(md_table(localize(a.candidates.drop(columns=["t_s"]).head(15)), 2))

    add(T("## Grafici\n", "## Figures\n"))
    for fig in figures:
        add(f"![{fig}]({fig})\n")

    path = out / "report.md"
    path.write_text("\n".join(md), encoding="utf-8")
    return path
