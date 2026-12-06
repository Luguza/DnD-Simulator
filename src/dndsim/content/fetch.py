"""`content fetch`: download the 5etools data at one pinned upstream commit.

The commit SHA is the content version every result cites (DESIGN.md § What is
a file, and what is not), so the files are read from that commit's tree, never
from a moving branch, and `VERSION` is written only once all of them are.
`docs/decisions.md` § w2a.
"""

import json
import re
import shutil
import sys
import tempfile
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Final

from dndsim.content.loader import DEFAULT_DATA_DIR, VERSION_FILE, ContentError
from dndsim.content.refs import CLASS_INDEX, OPTIONAL

__all__ = ["FILES", "PINNED", "fetch", "main"]

RAW: Final = "https://raw.githubusercontent.com/5etools-mirror-3/5etools-src"

PINNED: Final = "59e39dfbedd660ddaa044eed05972fe52c1b1f0c"
"""The commit a fetch with no SHA takes: the one the dataset test's counts were
written against. Moving it is a reviewed diff (`docs/decisions.md` § w3a)."""

FILES: Final = (
    "items-base.json",
    "races.json",
    "backgrounds.json",
    "feats.json",
    OPTIONAL,
    CLASS_INDEX,
)
"""The files read directly; the class files are the ones `CLASS_INDEX` names."""

Download = Callable[[str], bytes]

_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        body: bytes = response.read()
        return body


def fetch(
    dest: Path = DEFAULT_DATA_DIR,
    sha: str | None = None,
    download: Download = _download,
) -> str:
    """Replace `dest` with the data at commit `sha` (default: `PINNED`).

    Returns the SHA. Nothing at `dest` changes unless every file arrived.
    Raises `ContentError` for anything but a full 40-hex commit SHA: a branch
    or tag name moves, and could not reproduce a run that cites it.
    """
    sha = sha or PINNED
    if not _COMMIT.fullmatch(sha):
        raise ContentError(f"{sha!r} is not a 40-hex commit SHA")
    base = f"{RAW}/{sha}/data"
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".fetch-", dir=dest.parent))
    try:

        def get(path: str) -> None:
            target = staging / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(download(f"{base}/{path}"))

        for path in FILES:
            get(path)
        for name in json.loads((staging / CLASS_INDEX).read_bytes()).values():
            get(f"class/{name}")
        (staging / VERSION_FILE).write_text(sha + "\n", encoding="utf-8")
        if dest.exists():
            shutil.rmtree(dest)
        staging.rename(dest)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return sha


def main() -> int:
    """Fetch into the default directory and print the pinned SHA."""
    sha = fetch(sha=sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"fetched 5etools at {sha} into {DEFAULT_DATA_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
