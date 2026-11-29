import pytest

from carsensors.session import clock, load_session


def test_time_axis_starts_at_session_start(session):
    assert session.accel["t_s"].iloc[0] == pytest.approx(0.0)
    assert session.accel["t_s"].iloc[-1] == pytest.approx(120.0, abs=0.01)
    assert session.gps["recv_s"].iloc[0] == pytest.approx(0.2)


def test_metadata_properties(session):
    assert session.name == "synthetic"
    assert session.format_version == 2
    assert not session.has_video
    assert session.duration_s == pytest.approx(120.0)
    assert not session.has_phone_bands          # synthetic derived table has no vibration columns


def test_events_of_filters_by_type(session):
    markers = session.events_of("marker")
    assert len(markers) == 1
    assert markers["kind"].iloc[0] == "pothole"
    assert markers["t_s"].iloc[0] == pytest.approx(91.5)


def test_folder_without_session_json_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_session(tmp_path)


def test_clock_formats_like_the_phone_timer():
    assert clock(0) == "0:00"
    assert clock(78.4) == "1:18"
    assert clock(float("nan")) == "-"


def test_session_without_gps_readings_is_rejected_with_a_clear_message(session_folder, tmp_path):
    import shutil
    folder = tmp_path / "s"
    shutil.copytree(session_folder, folder)
    header = (folder / "gps.csv").read_text(encoding="utf-8").splitlines()[0]
    (folder / "gps.csv").write_text(header + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no GPS fix"):
        load_session(folder)
