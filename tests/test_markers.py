import numpy as np
import pytest

from carsensors import markers, road_vibration
from carsensors.vehicle_frame import build_vehicle_frame
from tests.conftest import BUMP_AT, MARKER_AT


@pytest.fixture(scope="module")
def bands(session):
    return road_vibration.compute_bands(build_vehicle_frame(session))


def test_road_band_sees_the_bump_but_not_the_engine_tone(bands):
    bump = (bands.t_s > BUMP_AT) & (bands.t_s < BUMP_AT + 0.4)
    quiet = (bands.t_s > 30) & (bands.t_s < 60)
    assert np.nanmax(bands.road[bump]) > 1.5
    assert np.nanmedian(bands.road[quiet]) < 0.2


def test_engine_band_sees_the_engine_tone(bands):
    quiet = (bands.t_s > 5) & (bands.t_s < 15)
    assert np.nanmedian(bands.engine[quiet]) == pytest.approx(0.5 / np.sqrt(2), rel=0.15)


def test_span_found_behind_the_marker(bands):
    start, end = markers.detect_span(bands.t_s, bands.road, MARKER_AT)
    assert start < BUMP_AT + 0.3 and end > BUMP_AT
    assert end - start < 2.0


def test_no_span_where_nothing_happened(bands):
    assert markers.detect_span(bands.t_s, bands.road, 50.0) is None


def test_analyze_markers_has_one_row(session, bands):
    table = markers.analyze_markers(session, bands)
    assert len(table) == 1
    assert table["vrsta"].iloc[0] == "pothole"
    assert np.isfinite(table["offline_pocetak_s"].iloc[0])


def test_candidates_list_contains_the_bump_and_marks_it_pressed(session, bands):
    table = road_vibration.road_event_candidates(bands, session, np.array([MARKER_AT]))
    top = table.iloc[0]
    assert top["t_s"] == pytest.approx(BUMP_AT + 0.1, abs=0.4)
    assert bool(top["marker_pritisnut"])


def test_phone_bands_comparison_is_perfect_when_the_phone_logged_the_same_numbers(session, bands):
    from dataclasses import replace

    import pandas as pd

    derived = pd.DataFrame({
        "t_s": bands.t_s, "speed_ms": np.interp(bands.t_s, session.gps["t_s"], session.gps["speed_ms"]),
        "vib_engine_ms2": bands.engine, "vib_road_ms2": bands.road,
    })
    with_phone = replace(session, derived=derived)
    assert with_phone.has_phone_bands
    result = road_vibration.compare_with_phone(bands, with_phone)
    assert result["engine"]["corr"] == pytest.approx(1.0, abs=1e-6)
    assert result["road"]["median_ratio"] == pytest.approx(1.0, abs=1e-6)


def test_phone_span_is_matched_to_its_marker(session, bands):
    from dataclasses import replace

    import pandas as pd

    span = pd.DataFrame([{"t_s": 89.9, "type": "marker_span", "duration_s": 0.6, "kind": "pothole"}])
    events = pd.concat([session.events, span], ignore_index=True)
    table = markers.analyze_markers(replace(session, events=events), bands)
    assert table["telefon_pocetak_s"].iloc[0] == pytest.approx(89.9)
    assert table["telefon_trajanje_s"].iloc[0] == pytest.approx(0.6)
