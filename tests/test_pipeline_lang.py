"""The report can be written in English; the default stays Serbian."""
from carsensors import i18n, report
from carsensors.pipeline import analyze


def test_english_report_has_no_serbian_headings(session_folder, tmp_path):
    analysis = analyze(session_folder)
    try:
        i18n.set_language("en")
        text = report.write_report(analysis, tmp_path, []).read_text(encoding="utf-8")
    finally:
        i18n.set_language("sr")
    assert "## Summary" in text and "## Turns" in text
    assert "## Sažetak" not in text and "tajmer" not in text


def test_default_report_is_serbian(session_folder, tmp_path):
    text = report.write_report(analyze(session_folder), tmp_path, []).read_text(encoding="utf-8")
    assert "## Sažetak" in text


def test_unknown_language_is_rejected():
    try:
        i18n.set_language("de")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
