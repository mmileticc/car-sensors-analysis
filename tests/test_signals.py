import numpy as np
import pytest

from carsensors import signals


def test_uniform_grid_recovers_the_rate():
    t = np.cumsum(np.full(1000, 1 / 421.0))
    grid, fs = signals.uniform_grid(t)
    assert fs == pytest.approx(421.0, rel=1e-6)
    assert grid[0] == t[0]
    assert len(grid) == pytest.approx(1000, abs=1)


def test_window_rms_of_a_sine_is_amplitude_over_root_two():
    t = np.arange(0, 10, 1 / 400)
    centres, rms = signals.window_rms(t, (2 * np.sin(2 * np.pi * 30 * t)) ** 2)
    assert np.nanmedian(rms) == pytest.approx(2 / np.sqrt(2), rel=0.02)
    assert centres[0] == pytest.approx(0.05)


def test_highpass_removes_a_constant_without_a_start_up_spike():
    x = np.full(2000, 9.81)
    y = signals.highpass(x, 400.0, 10.0)
    assert np.abs(y).max() < 1e-6


def test_lowpass_keeps_slow_and_removes_fast():
    t = np.arange(0, 10, 1 / 400)
    slow = np.sin(2 * np.pi * 1 * t)
    fast = np.sin(2 * np.pi * 100 * t)
    y = signals.lowpass(slow + fast, 400.0, 10.0)[800:]
    # The filter delays the 1 Hz wave slightly, so compare amplitudes, not sample by sample.
    assert np.std(y) == pytest.approx(np.std(slow), rel=0.05)
    assert abs(np.corrcoef(y, fast[800:])[0, 1]) < 0.05


def test_exp_lowpass_starts_at_init_and_converges():
    x = np.full(4000, 5.0)
    y = signals.exp_lowpass(x, 400.0, 1.0, init=0.0)
    assert y[0] < 0.1
    assert y[-1] == pytest.approx(5.0, abs=0.05)


def test_wrap_pi():
    assert signals.wrap_pi(np.array([3 * np.pi / 2]))[0] == pytest.approx(-np.pi / 2)
