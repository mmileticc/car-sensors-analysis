"""One container for everything the pipeline computes, handed to plots and the report."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .engine_spectrum import Spectrogram
from .road_vibration import Bands
from .session import Session
from .turns import Turn
from .vehicle_frame import VehicleFrame


@dataclass
class Analysis:
    session: Session
    frame: VehicleFrame
    bands: Bands
    spectrogram: Spectrogram
    track: pd.DataFrame
    turns: list[Turn]
    turn_table: pd.DataFrame
    lateral: dict
    heading: dict
    markers: pd.DataFrame
    candidates: pd.DataFrame
    idle: list[tuple[float, float]]
    idle_peaks: pd.DataFrame
    state_stats: pd.DataFrame
    band_comparison: dict
    timing: dict = field(default_factory=dict)      # accel, gyro
    gps: dict = field(default_factory=dict)
    device: dict = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
