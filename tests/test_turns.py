import pytest

from carsensors import turns
from carsensors.vehicle_frame import build_vehicle_frame


@pytest.fixture(scope="module")
def frame(session):
    return build_vehicle_frame(session)


def test_one_left_turn_of_about_86_degrees_is_found(frame, session):
    found = turns.detect_turns(frame, session)
    assert len(found) == 1
    turn = found[0]
    assert turn.direction == "left"
    assert turn.angle_deg == pytest.approx(86, abs=8)
    assert turn.kind == "intersection"
    assert turn.start_s == pytest.approx(60, abs=1.5)


def test_heading_from_gyroscope_matches_gps_bearing(frame, session):
    result = turns.heading_check(frame, session)
    assert result["corr"] > 0.95
    assert result["slope"] == pytest.approx(1.0, abs=0.15)


def test_compare_with_phone_without_phone_turns_leaves_blanks(frame, session):
    table = turns.compare_with_phone(turns.detect_turns(frame, session), session)
    assert len(table) == 1
    assert table["phone_direction"].isna().all() or table["phone_direction"].iloc[0] is None
