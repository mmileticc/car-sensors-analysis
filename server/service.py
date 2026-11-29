"""Light front of the analysis: runs each analysis in a child process.

Why a child process: numpy/scipy/matplotlib keep memory after a run (peak memory grew with repeated runs in
one process), and the free hosting plans have 512 MB. A child returns every byte to the OS when it exits, can
be killed on a timeout, and keeps matplotlib away from the web server's threads.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger("carsensors.server")
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class BadSession(ValueError):
    """The upload is not a usable session (the message is shown to the user as is)."""


class AnalysisTimeout(RuntimeError):
    """The analysis did not finish in time and was stopped."""


class AnalysisFailed(RuntimeError):
    """The analysis crashed (details are in the server log, not shown to the user)."""


EXIT_BAD_SESSION = 2


def timeout_s() -> float:
    return float(os.environ.get("ANALYSIS_TIMEOUT_S", "100"))


def analyze_zip(zip_path: Path) -> str:
    """HTML report of the session inside [zip_path]. Writes next to the zip, the caller removes that folder."""
    out = zip_path.with_suffix(".html")
    try:
        done = subprocess.run(
            [sys.executable, "-m", "server.worker", str(zip_path), str(out)],
            cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=timeout_s(),
        )
    except subprocess.TimeoutExpired as error:
        raise AnalysisTimeout(f"The analysis took longer than {timeout_s():.0f} s and was stopped.") from error
    if done.returncode == EXIT_BAD_SESSION:
        raise BadSession(done.stdout.strip() or "The session cannot be analyzed.")
    if done.returncode != 0:
        # Negative = killed by a signal (most likely the out-of-memory killer).
        log.error("analysis failed (exit %s): %s", done.returncode, done.stderr[-2000:])
        raise AnalysisFailed("The analysis failed on the server.")
    return out.read_text(encoding="utf-8")
