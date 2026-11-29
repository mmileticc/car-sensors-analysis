"""Child process: python -m server.worker <zip> <output html>. Exit 0 = ok, 2 = unusable session (message on stdout)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

from .runner import analyze_zip_here  # noqa: E402  (after MPLBACKEND)
from .service import EXIT_BAD_SESSION, BadSession  # noqa: E402


def main(argv: list[str]) -> int:
    zip_path, out_path = Path(argv[1]), Path(argv[2])
    try:
        out_path.write_text(analyze_zip_here(zip_path), encoding="utf-8")
    except BadSession as error:
        print(error)
        return EXIT_BAD_SESSION
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
