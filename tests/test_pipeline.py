from carsensors import plots, report
from carsensors.pipeline import analyze


def test_whole_pipeline_writes_report_and_figures(session_folder, tmp_path):
    result = analyze(session_folder)
    figures = plots.make_all(result, tmp_path)
    path = report.write_report(result, tmp_path, figures)
    text = path.read_text(encoding="utf-8")
    assert "# Analiza sesije synthetic" in text
    assert "## Markeri" in text
    assert all((tmp_path / name).stat().st_size > 1000 for name in figures)
    assert result.frame.estimate.corr > 0.9
