import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import server.app as server_app
from server.runner import render_html
from server.service import AnalysisFailed

client = TestClient(server_app.app)
TOKEN = "secret"


@pytest.fixture(autouse=True)
def configured_token(monkeypatch):
    monkeypatch.setenv("API_TOKEN", TOKEN)
    monkeypatch.delenv("ALLOW_NO_TOKEN", raising=False)


def zip_folder(folder: Path, nested: bool) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in folder.iterdir():
            archive.write(path, f"{folder.name}/{path.name}" if nested else path.name)
    return buffer.getvalue()


def zip_folder_windows_style(folder: Path) -> bytes:
    """What PowerShell 5.1 Compress-Archive produces: backslash separators in the entry names."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in folder.iterdir():
            archive.write(path, f"{folder.name}\\{path.name}")
    return buffer.getvalue()


def make_zip(entries: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def post(content: bytes, token: str | bytes | None = TOKEN):
    headers = {"X-Token": token} if token is not None else {}
    return client.post("/analyze", files={"file": ("s.zip", content, "application/zip")}, headers=headers)


def test_health_is_open_and_the_upload_page_is_served():
    assert client.get("/health").json() == {"status": "ok"}
    assert "fetch('/analyze'" in client.get("/").text


def test_interactive_docs_are_not_exposed():
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


@pytest.mark.parametrize("nested", [True, False])
def test_zip_of_a_session_gives_a_self_contained_html_report(session_folder, nested):
    response = post(zip_folder(session_folder, nested))
    assert response.status_code == 200
    assert "Analiza sesije" in response.text
    assert "data:image/png;base64," in response.text          # figures are embedded
    assert "<table>" in response.text                         # markdown tables are rendered
    assert response.headers["cache-control"] == "no-store"


def test_zip_made_by_windows_powershell_with_backslashes_works(session_folder):
    response = post(zip_folder_windows_style(session_folder))
    assert response.status_code == 200
    assert "Analiza sesije" in response.text


def test_backslash_path_traversal_is_rejected():
    assert post(make_zip({"..\\evil.txt": "x"})).status_code == 422


def test_token_is_checked_before_anything_else(session_folder):
    data = zip_folder(session_folder, True)
    assert post(data, token=None).status_code == 401
    assert post(data, token="wrong").status_code == 401
    assert post(data, token="šifra".encode("utf-8")).status_code == 401   # non-ASCII must not crash it


def test_without_a_configured_token_analyze_is_closed(monkeypatch, session_folder):
    monkeypatch.delenv("API_TOKEN")
    assert post(zip_folder(session_folder, True)).status_code == 503
    monkeypatch.setenv("ALLOW_NO_TOKEN", "1")
    assert post(zip_folder(session_folder, True), token=None).status_code == 200


def test_not_a_zip_is_rejected_with_a_message():
    response = post(b"this is not a zip")
    assert response.status_code == 422
    assert "zip" in response.json()["detail"].lower()


def test_zip_without_session_json_is_rejected():
    response = post(make_zip({"readme.txt": "x"}))
    assert response.status_code == 422
    assert "session.json" in response.json()["detail"]


def test_broken_session_json_is_a_message_not_a_server_error():
    assert post(make_zip({"session.json": "{not json"})).status_code == 422
    assert post(make_zip({"session.json": "{}"})).status_code == 422


def test_path_traversal_in_the_zip_is_rejected():
    assert post(make_zip({"../evil.txt": "x"})).status_code == 422


def test_zip_with_too_many_entries_is_rejected():
    response = post(make_zip({f"f{i}.txt": "x" for i in range(300)}))
    assert response.status_code == 422 and "entries" in response.json()["detail"]


def test_session_over_the_unpacked_limit_is_rejected_with_an_explanation(monkeypatch, session_folder):
    monkeypatch.setenv("MAX_UNPACKED_MB", "0.1")
    response = post(zip_folder(session_folder, True))
    assert response.status_code == 422
    assert "MB" in response.json()["detail"]


def test_upload_over_the_limit_is_rejected_before_it_is_read(monkeypatch, session_folder):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0")
    assert post(zip_folder(session_folder, True)).status_code == 413


def test_slow_analysis_is_stopped_and_the_lock_is_released(monkeypatch, session_folder):
    monkeypatch.setenv("ANALYSIS_TIMEOUT_S", "0.05")
    assert post(zip_folder(session_folder, True)).status_code == 504
    monkeypatch.setenv("ANALYSIS_TIMEOUT_S", "100")
    assert post(zip_folder(session_folder, True)).status_code == 200


def test_crash_gives_a_generic_message(monkeypatch, session_folder):
    def boom(_):
        raise AnalysisFailed("The analysis failed on the server.")
    monkeypatch.setattr(server_app, "analyze_zip", boom)
    response = post(zip_folder(session_folder, True))
    assert response.status_code == 500
    assert "Traceback" not in response.text


def test_second_request_while_busy_gets_503_and_does_not_break_the_first(session_folder):
    assert server_app._busy.acquire(blocking=False)
    try:
        assert post(zip_folder(session_folder, True)).status_code == 503
    finally:
        server_app._busy.release()
    assert post(zip_folder(session_folder, True)).status_code == 200


def test_text_from_the_session_cannot_become_markup(tmp_path):
    page = render_html("# Analiza <script>alert(1)</script> & tako\n\n| a |\n|---|\n| stoji (< 1 km/h) |\n",
                       tmp_path, "t")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "&lt; 1 km/h" in page                               # a harmless '<' still shows as text
