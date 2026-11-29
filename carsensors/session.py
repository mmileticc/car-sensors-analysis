"""Loading one recorded session (the folder the phone writes) into pandas tables."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

NS_PER_S = 1e9


@dataclass
class Session:
    """All tables of one session. Every table has a `t_s` column: seconds since session start,
    which is the zero of the timer on the phone screen (and of the video, if there is one)."""

    folder: Path
    meta: dict
    accel: pd.DataFrame
    gyro: pd.DataFrame
    gps: pd.DataFrame
    derived: pd.DataFrame
    device: pd.DataFrame
    events: pd.DataFrame

    @property
    def name(self) -> str:
        return self.meta.get("session_name", self.folder.name)

    @property
    def start_ns(self) -> int:
        return int(self.meta["time"]["start_elapsed_ns"])

    @property
    def format_version(self) -> int:
        return int(self.meta.get("format_version", 1))

    @property
    def has_video(self) -> bool:
        return self.meta.get("video") is not None

    @property
    def duration_s(self) -> float:
        value = self.meta.get("time", {}).get("duration_s")
        if value:
            return float(value)
        return float(self.accel["t_s"].iloc[-1]) if len(self.accel) else 0.0

    @property
    def has_phone_bands(self) -> bool:
        """True for format v2, where the phone logs separate engine and road vibration."""
        return {"vib_engine_ms2", "vib_road_ms2"} <= set(self.derived.columns)

    def events_of(self, event_type: str) -> pd.DataFrame:
        return self.events[self.events["type"] == event_type].reset_index(drop=True)


def _read_csv(folder: Path, file_name: str, start_ns: int, required: bool = True) -> pd.DataFrame:
    path = folder / file_name
    if not path.exists():
        if required:
            raise FileNotFoundError(path)
        return pd.DataFrame({"t_ns": pd.Series(dtype="int64"), "t_s": pd.Series(dtype="float64")})
    frame = pd.read_csv(path)
    frame["t_ns"] = frame["t_ns"].astype("int64")
    frame["t_s"] = (frame["t_ns"] - start_ns) / NS_PER_S  # integer subtraction first: exact
    if "received_ns" in frame.columns:
        frame["recv_s"] = (frame["received_ns"].astype("int64") - start_ns) / NS_PER_S
    return frame


def load_session(folder: str | Path) -> Session:
    """Reads session.json and the CSV files of a session folder."""
    folder = Path(folder)
    meta_path = folder / "session.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"{meta_path} not found: is this a session folder?")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    start_ns = int(meta["time"]["start_elapsed_ns"])
    session = Session(
        folder=folder,
        meta=meta,
        accel=_read_csv(folder, "accel.csv", start_ns),
        gyro=_read_csv(folder, "gyro.csv", start_ns),
        gps=_read_csv(folder, "gps.csv", start_ns),
        derived=_read_csv(folder, "derived_10hz.csv", start_ns),
        device=_read_csv(folder, "device.csv", start_ns, required=False),
        events=_read_csv(folder, "events.csv", start_ns, required=False),
    )
    if session.gps.empty:
        raise ValueError(f"{folder.name}: gps.csv has no readings (no GPS fix during the session), "
                         "the drive analysis needs GPS speed")
    return session


def clock(t_s: float) -> str:
    """Seconds as m:ss, the way the on-screen timer shows them."""
    if not np.isfinite(t_s):
        return "-"
    total = int(round(max(t_s, 0.0)))
    return f"{total // 60}:{total % 60:02d}"
