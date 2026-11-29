"""Runs every analysis step on one session and returns an [Analysis]."""
from __future__ import annotations

from pathlib import Path


from . import health, markers, road_vibration, turns
from .analysis_types import Analysis
from .engine_spectrum import (
    engine_spectrogram, idle_peaks, merge_segments, stationary_segments, track_dominant,
)
from .session import load_session
from .vehicle_frame import build_vehicle_frame


def analyze(session_folder: str | Path) -> Analysis:
    session = load_session(session_folder)
    frame = build_vehicle_frame(session)
    bands = road_vibration.compute_bands(frame)

    found = turns.detect_turns(frame, session)
    spec = engine_spectrogram(frame)

    idle = markers.idle_intervals(session)
    # LERO intervals and GPS standstill together: the driver does not always press the button.
    segments = merge_segments(idle, stationary_segments(session))

    marker_times = session.events_of("marker")["t_s"].to_numpy(float)

    accel_timing = health.sensor_timing(session.accel["t_s"].to_numpy())
    gyro_timing = health.sensor_timing(session.gyro["t_s"].to_numpy())
    gps_info = health.gps_quality(session)
    device_info = health.device_state(session)

    return Analysis(
        session=session, frame=frame, bands=bands, spectrogram=spec,
        track=track_dominant(spec, session),
        turns=found, turn_table=turns.compare_with_phone(found, session),
        lateral=turns.lateral_check(frame, session),
        heading=turns.heading_check(frame, session),
        markers=markers.analyze_markers(session, bands),
        candidates=road_vibration.road_event_candidates(bands, session, marker_times),
        idle=idle,
        idle_peaks=idle_peaks(frame, segments),
        state_stats=road_vibration.state_stats(bands, session),
        band_comparison=road_vibration.compare_with_phone(bands, session),
        timing={"accel": accel_timing, "gyro": gyro_timing},
        gps=gps_info, device=device_info,
        flags=health.health_flags(session, accel_timing, gyro_timing, gps_info, device_info),
    )
