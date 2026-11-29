import pytest

from carsensors import engine_spectrum as es
from carsensors.vehicle_frame import build_vehicle_frame
from tests.conftest import ENGINE_HZ


@pytest.fixture(scope="module")
def frame(session):
    return build_vehicle_frame(session)


def test_dominant_line_is_the_engine_tone(frame, session):
    track = es.track_dominant(es.engine_spectrogram(frame), session)
    assert abs(track["freq_hz"].median() - ENGINE_HZ) < 0.5
    assert track["strength"].median() > 8


def test_standing_segment_is_found_from_gps(session):
    segments = es.stationary_segments(session)
    assert len(segments) >= 1
    assert segments[0][0] == pytest.approx(0, abs=0.5)
    assert segments[0][1] == pytest.approx(20, abs=1.0)


def test_idle_spectrum_peak_gives_both_rpm_candidates(frame, session):
    peaks = es.idle_peaks(frame, es.stationary_segments(session))
    top = peaks.iloc[0]
    assert abs(top["freq_hz"] - ENGINE_HZ) < 0.3
    assert top["rpm_if_2nd_order"] == pytest.approx(top["freq_hz"] * 30)
    assert top["rpm_if_1st_order"] == pytest.approx(top["freq_hz"] * 60)


def test_idle_peaks_work_on_a_short_segment(frame):
    peaks = es.idle_peaks(frame, [(5.0, 11.0)])
    assert abs(peaks.iloc[0]["freq_hz"] - ENGINE_HZ) < 0.6


def test_merge_segments_joins_overlaps_and_drops_short_ones():
    merged = es.merge_segments([(0.0, 5.0), (20.0, 21.0)], [(4.0, 9.0), (30.0, 40.0)])
    assert merged == [(0.0, 9.0), (30.0, 40.0)]
