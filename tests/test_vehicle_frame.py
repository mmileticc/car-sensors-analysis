import numpy as np
import pytest

from carsensors.vehicle_frame import build_vehicle_frame
from tests.conftest import FORWARD, LEFT, UP, long_accel


@pytest.fixture(scope="module")
def frame(session):
    return build_vehicle_frame(session)


def angle_deg(a, b):
    return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))


def test_up_matches_gravity_direction(frame):
    assert angle_deg(frame.up.mean(axis=0) / np.linalg.norm(frame.up.mean(axis=0)), UP) < 2.0


def test_forward_axis_is_found_from_gps_acceleration(frame):
    assert angle_deg(frame.forward, FORWARD) < 5.0
    assert frame.estimate.corr > 0.9
    assert angle_deg(frame.left, LEFT) < 5.0


def test_longitudinal_acceleration_follows_the_truth(frame):
    truth = long_accel(frame.t_s)
    moving = frame.t_s > 30
    assert np.corrcoef(frame.long_accel[moving], truth[moving])[0, 1] > 0.95


def test_yaw_rate_is_positive_for_a_left_turn(frame):
    turning = (frame.t_s > 62) & (frame.t_s < 68)
    assert frame.yaw_rate[turning].mean() == pytest.approx(0.15, abs=0.02)
