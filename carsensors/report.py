"""Writes report.md: numbers, tables and the list of figures, in Serbian."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .analysis_types import Analysis
from .session import clock


def md_table(df: pd.DataFrame, decimals: int = 2) -> str:
    """A pipe table without the `tabulate` dependency."""
    if df.empty:
        return "_nema podataka_\n"

    def cell(v) -> str:
        if isinstance(v, (float, np.floating)):
            return "-" if not np.isfinite(v) else f"{v:.{decimals}f}"
        return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)

    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def _verdict(value: float | None, good: float, ok: float) -> str:
    if value is None or not np.isfinite(value):
        return "nema podatka"
    return "dobro" if value >= good else "prihvatljivo" if value >= ok else "slabo"


def _phone_angle_note(a: Analysis) -> str:
    angle = a.frame.estimate.phone_angle_deg if a.frame.estimate else None
    if angle is None:
        return ""
    note = f" Ugao prema osi koju je telefon izračunao uživo: {angle:.1f}°."
    if a.session.format_version < 2:
        note += " (Stara sesija: telefon je tada koristio neupotrebljiv TYPE_GRAVITY, pa se razlika očekuje.)"
    return note


def summary_lines(a: Analysis) -> list[str]:
    lines = []
    t = a.timing["accel"]
    lines.append(f"Akcelerometar radi na {t['rate_hz']:.1f} Hz, odstupanje razmaka uzoraka {t['dt_std_ms']:.3f} ms, "
                 f"{t['gaps']} rupa u uzorcima.")
    lines.append(f"GPS: {a.gps['rate_hz']:.2f} Hz, medijana tačnosti položaja {a.gps['acc_m_median']:.1f} m, "
                 f"pređeno {a.gps['distance_km']:.2f} km, najveća brzina {a.gps['max_speed_kmh']:.0f} km/h.")
    e = a.frame.estimate
    if e is not None:
        lines.append(f"Ubrzanje: korelacija GPS i akcelerometra {e.corr:.2f} ({_verdict(e.corr, 0.8, 0.6)}), "
                     f"{e.n_pairs} intervala sa jasnim ubrzanjem."
                     + _phone_angle_note(a))
    else:
        lines.append("Ubrzanje: nema dovoljno jasnog ubrzanja ili kočenja da bi se odredila osa napred.")
    if "corr" in a.heading:
        lines.append(f"Smer kretanja: korelacija žiroskopa i GPS-a {a.heading['corr']:.3f}, nagib {a.heading['slope']:.2f} "
                     f"({_verdict(a.heading['corr'], 0.95, 0.85)}).")
    if "corr" in a.lateral:
        lines.append(f"Bočno ubrzanje: korelacija {a.lateral['corr']:.2f}, nagib {a.lateral['slope']:.2f} "
                     "(treba da bude blizu 1).")
    lines.append(f"Skretanja: {len(a.turns)} nađeno u ovoj analizi.")
    return lines


def write_report(a: Analysis, out: Path, figures: list[str]) -> Path:
    s = a.session
    out.mkdir(parents=True, exist_ok=True)
    md: list[str] = []
    add = md.append

    add(f"# Analiza sesije {s.name}\n")
    add(f"Trajanje {clock(s.duration_s)} ({s.duration_s:.0f} s), format sesije v{s.format_version}, "
        f"{'sa videom' if s.has_video else 'bez videa'}, uređaj {s.meta.get('device', {}).get('model', '?')}.\n")

    add("## Sažetak\n")
    for line in summary_lines(a):
        add(f"- {line}")
    if a.flags:
        add("\n**Pažnja:**\n")
        for flag in a.flags:
            add(f"- {flag}")
    else:
        add("\nNijedno upozorenje o kvalitetu snimka.")
    add("")

    add("## Zdravlje podataka\n")
    rows = [{"senzor": n, "uzoraka": v["n"], "Hz": v["rate_hz"], "odstupanje_ms": v["dt_std_ms"],
             "najduži_razmak_ms": v["dt_max_ms"], "rupe": v["gaps"]} for n, v in a.timing.items()]
    add(md_table(pd.DataFrame(rows), 3))
    g = a.gps
    add(f"GPS: {g['n']} očitavanja, {g['rate_hz']:.2f} Hz; tačnost položaja medijana {g['acc_m_median']:.1f} m "
        f"(najgora {g['acc_m_max']:.1f} m); tačnost brzine oko ±{g['speed_acc_kmh_median']:.1f} km/h; "
        f"kašnjenje prijema medijana {g['lag_ms_median']:.0f} ms (najviše {g['lag_ms_max']:.0f} ms).\n")
    if a.device:
        d = a.device
        add(f"Uređaj: baterija {d['battery_start_pct']}% → {d['battery_end_pct']}%, temperatura baterije "
            f"{d['battery_temp_min_c']:.1f} do {d['battery_temp_max_c']:.1f} °C, najviši thermal_status {d['thermal_max']}.\n")

    add("## Osa vozila i ubrzanje\n")
    e = a.frame.estimate
    if e is not None:
        f = e.forward
        add(f"Osa napred u koordinatama telefona: ({f[0]:.2f}, {f[1]:.2f}, {f[2]:.2f}). "
            f"Korelacija GPS ubrzanja i akcelerometra: **{e.corr:.2f}**.\n")
    else:
        add("Osa napred nije mogla da se odredi (premalo jasnog ubrzanja uz dobar GPS).\n")

    add("## Skretanja\n")
    if not a.turn_table.empty:
        table = a.turn_table.copy()
        table.insert(0, "tajmer", table["start_s"].map(clock))
        add(md_table(table.drop(columns=["start_s", "end_s"]), 1))
    else:
        add("Nijedno skretanje nije nađeno.\n")
    add("Napomena: S-krivine (levo pa desno) se poništavaju jer se meri ukupan ugao, kao i u aplikaciji.\n")

    add("## Motor (frekvencije)\n")
    if not a.idle_peaks.empty:
        add("Najjače linije u spektru dok auto stoji (LERO intervali i mirovanje po GPS-u zajedno). Bez OBD2 se ne zna da li je to 1. ili 2. red, "
            "pa su date obe procene obrtaja:\n")
        add(md_table(a.idle_peaks, 1))
    else:
        add("Nema dovoljno dugog mirovanja (nekoliko sekundi) za spektar u praznom hodu.\n")
    tr = a.track[a.track["strength"] > 8]
    if len(tr):
        bins = [(0, 1, "stoji"), (7, 30, "7 do 30 km/h"), (30, 50, "30 do 50 km/h"), (50, 200, "preko 50 km/h")]
        rows = []
        for lo, hi, label in bins:
            sel = tr[(tr["speed_kmh"] >= lo) & (tr["speed_kmh"] < hi)]
            if len(sel) >= 3:
                rows.append({"stanje": label, "najjača_linija_Hz_medijana": sel["freq_hz"].median(), "uzoraka": len(sel)})
        add("\nNajjača linija po stanju vožnje:\n")
        add(md_table(pd.DataFrame(rows), 1))

    add("## Vibracije\n")
    add(md_table(a.state_stats, 2))
    if a.band_comparison:
        rows = [{"opseg": k, "korelacija_sa_telefonom": v["corr"], "odnos_medijana": v["median_ratio"]}
                for k, v in a.band_comparison.items()]
        add("Poređenje sa onim što je telefon izračunao uživo (odnos blizu 1 = isto):\n")
        add(md_table(pd.DataFrame(rows), 3))
    elif not s.has_phone_bands:
        add("Ova sesija je starog formata: telefon nije zasebno logovao motor i put, pa nema poređenja.\n")

    add("## Markeri\n")
    if a.markers.empty:
        add("Nijedan marker nije pritisnut u ovoj sesiji.\n")
    else:
        add(md_table(a.markers.drop(columns=["t_s"]), 2))
    add("### Najjači udari u putnom opsegu (kandidati za proveru u videu)\n")
    add(md_table(a.candidates.drop(columns=["t_s"]).head(15), 2))

    add("## Grafici\n")
    for fig in figures:
        add(f"![{fig}]({fig})\n")

    path = out / "report.md"
    path.write_text("\n".join(md), encoding="utf-8")
    return path
