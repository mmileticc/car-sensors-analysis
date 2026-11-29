"""The heavy part, imported only by the worker process: unpack, analyze, render the HTML report."""
from __future__ import annotations

import base64
import html
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import markdown

from carsensors import plots, report
from carsensors.pipeline import analyze

from .service import BadSession

MAX_ENTRIES = 200


def max_unpacked_bytes() -> int:
    # Measured: peak memory is about 165 MB + 4.5 x the unpacked size. 45 MB (about 20 min of driving) keeps
    # the worker plus the web server under 512 MB.
    return int(float(os.environ.get("MAX_UNPACKED_MB", "45")) * 1024 * 1024)


def safe_extract(zip_path: Path, target: Path) -> None:
    """Extracts a zip, refusing path traversal, too many entries and too much content."""
    try:
        archive = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as error:
        raise BadSession("The file is not a valid zip archive.") from error
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES:
            raise BadSession(f"The archive has {len(infos)} entries, a session has fewer than {MAX_ENTRIES}.")
        total = sum(info.file_size for info in infos)
        limit = max_unpacked_bytes()
        if total > limit:
            raise BadSession(
                f"The session is {total / 2**20:.0f} MB unpacked, over the {limit / 2**20:.0f} MB the server "
                "can analyze (roughly 20 minutes of driving). Use the analysis program on the laptop for this one.")
        root = target.resolve()
        # Windows PowerShell (Compress-Archive) writes backslash separators, which are an ordinary character
        # on Linux: normalize them, then check every destination before anything is written.
        names = [info.filename.replace("\\", "/") for info in infos]
        for name in names:
            destination = (target / name).resolve()
            if root != destination and root not in destination.parents:
                raise BadSession("The archive contains an unsafe path.")
        for info, name in zip(infos, names):
            destination = target / name
            if name.endswith("/"):
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, destination.open("wb") as sink:
                shutil.copyfileobj(source, sink)


def find_session_folder(root: Path) -> Path:
    """The folder that holds session.json (the zip may contain the session folder or its content)."""
    found = sorted(root.rglob("session.json"), key=lambda p: len(p.parts))
    if not found:
        raise BadSession("No session.json in the archive: zip the session folder (or its content).")
    return found[0].parent


def _embed_images(page: str, folder: Path) -> str:
    def swap(match: re.Match) -> str:
        path = folder / match.group(1)
        if not path.is_file():
            return match.group(0)
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f'src="data:image/png;base64,{data}"'
    return re.sub(r'src="([^"/]+\.png)"', swap, page)


PAGE = """<!doctype html><html lang="sr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:12px;line-height:1.45}}
table{{border-collapse:collapse;display:block;overflow-x:auto;margin:8px 0}}
th,td{{border:1px solid #bbb;padding:3px 8px;font-size:14px;white-space:nowrap}}
th{{background:#eee}} img{{max-width:100%;height:auto}}
</style></head><body>{body}</body></html>"""


def render_html(report_md: str, folder: Path, title: str) -> str:
    # The report contains text from the uploaded session.json (session name, device): escape it so that
    # nothing in an upload can become markup or script. Markdown keeps the entities as they are.
    body = markdown.markdown(html.escape(report_md, quote=False), extensions=["tables"])
    return PAGE.format(title=html.escape(title), body=_embed_images(body, folder))


def analyze_zip_here(zip_path: Path) -> str:
    """Runs the whole analysis in this process; every temporary file is removed."""
    work = Path(tempfile.mkdtemp(prefix="session_"))
    try:
        unpacked = work / "in"
        unpacked.mkdir()
        safe_extract(zip_path, unpacked)
        session_folder = find_session_folder(unpacked)
        out = work / "out"
        try:
            result = analyze(session_folder)
        except (ValueError, KeyError, FileNotFoundError) as error:
            raise BadSession(f"The session could not be analyzed: {error}") from error
        figures = plots.make_all(result, out)
        report_path = report.write_report(result, out, figures)
        return render_html(report_path.read_text(encoding="utf-8"), out, f"Analiza {result.session.name}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
