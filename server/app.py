"""FastAPI app: GET /health, GET / (upload page), POST /analyze (zip of a session folder -> HTML report).

Environment:
  API_TOKEN         required for /analyze (header X-Token). Without it /analyze answers 503 (fails closed);
                    ALLOW_NO_TOKEN=1 switches the check off for local tests only.
  MAX_UPLOAD_MB     upload size limit, default 100 (the zip is much smaller than the unpacked session).
  MAX_UNPACKED_MB   unpacked session limit, default 45.
  ANALYSIS_TIMEOUT_S  default 100.

Run with ONE worker process: the lock below serializes the analyses and keeps memory in bounds.
"""
from __future__ import annotations

import hmac
import os
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse

from .service import AnalysisFailed, AnalysisTimeout, BadSession, analyze_zip

app = FastAPI(title="CarSensors analysis", docs_url=None, redoc_url=None, openapi_url=None)

_busy = threading.Lock()
MULTIPART_SLACK = 64 * 1024

PAGE = """<!doctype html><html lang="sr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Analiza vožnje</title></head>
<body style="font-family:system-ui,sans-serif;max-width:600px;margin:0 auto;padding:16px">
<h2>Analiza vožnje</h2>
<form id="f">
<p><input type="file" id="file" accept=".zip" required></p>
<p><input type="password" id="token" placeholder="token" required></p>
<p><button type="submit" style="padding:8px 16px">Analiziraj</button></p>
</form>
<p id="status"></p>
<p>Zip foldera sesije (u kojem je session.json). Prvi poziv posle mirovanja može da traje oko minut.</p>
<script>
document.getElementById('f').addEventListener('submit', async (e) => {
  e.preventDefault();
  const status = document.getElementById('status');
  status.textContent = 'Šaljem i analiziram, može potrajati...';
  const body = new FormData();
  body.append('file', document.getElementById('file').files[0]);
  try {
    const r = await fetch('/analyze', {method: 'POST', headers: {'X-Token': document.getElementById('token').value}, body});
    const text = await r.text();
    if (r.ok) { document.open(); document.write(text); document.close(); return; }
    let message = text;
    try { message = JSON.parse(text).detail; } catch (_) {}
    status.textContent = 'Greška ' + r.status + ': ' + message;
  } catch (err) {
    status.textContent = 'Nema veze sa serverom: ' + err;
  }
});
</script></body></html>"""


def _max_upload_bytes() -> int:
    return int(float(os.environ.get("MAX_UPLOAD_MB", "100")) * 1024 * 1024)


def _token_problem(given: str | None) -> tuple[int, str] | None:
    expected = os.environ.get("API_TOKEN")
    if not expected:
        if os.environ.get("ALLOW_NO_TOKEN") == "1":
            return None
        return 503, "The server has no API_TOKEN configured."
    if not hmac.compare_digest((given or "").encode("utf-8"), expected.encode("utf-8")):
        return 401, "Wrong or missing token."
    return None


@app.middleware("http")
async def guard_analyze(request: Request, call_next):
    """Token and size are checked BEFORE the body is read: form parsing would store the whole upload first."""
    if request.method == "POST" and request.url.path == "/analyze":
        problem = _token_problem(request.headers.get("x-token"))
        if problem:
            return JSONResponse({"detail": problem[1]}, status_code=problem[0])
        limit = _max_upload_bytes()
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > limit + MULTIPART_SLACK:
            return JSONResponse({"detail": f"Upload is over the {limit // 2**20} MB limit."}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"          # reports contain GPS-derived data
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE


def _save_upload(upload: UploadFile, target: Path, limit: int) -> None:
    written = 0
    with target.open("wb") as handle:
        while chunk := upload.file.read(1024 * 1024):
            written += len(chunk)
            if written > limit:
                raise HTTPException(status_code=413, detail=f"Upload is over the {limit // 2**20} MB limit.")
            handle.write(chunk)


@app.post("/analyze", response_class=HTMLResponse)
async def analyze_endpoint(file: UploadFile = File(...)) -> str:
    if not _busy.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="Another analysis is running, try again in a minute.")
    try:
        work = Path(tempfile.mkdtemp(prefix="upload_"))
        try:
            zip_path = work / "session.zip"
            await run_in_threadpool(_save_upload, file, zip_path, _max_upload_bytes())
            try:
                return await run_in_threadpool(analyze_zip, zip_path)
            except BadSession as error:
                raise HTTPException(status_code=422, detail=str(error)) from error
            except AnalysisTimeout as error:
                raise HTTPException(status_code=504, detail=str(error)) from error
            except AnalysisFailed as error:
                raise HTTPException(status_code=500, detail=str(error)) from error
        finally:
            shutil.rmtree(work, ignore_errors=True)
    finally:
        _busy.release()
