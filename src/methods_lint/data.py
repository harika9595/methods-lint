"""Reference data: where it lives and how the Cellosaurus index is built.

methods-lint does not bundle Cellosaurus. ``methods-lint update-data``
downloads the flat file once and stores a small index of the cell lines that
Cellosaurus marks as problematic. Checks then run offline.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional

CELLOSAURUS_URL = "https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt"
INDEX_NAME = "problematic_cell_lines.json"
INDEX_FORMAT = 2

_PROBLEMATIC = re.compile(r"^Problematic cell line:\s*(.*)$", re.IGNORECASE)


def data_dir() -> Path:
    """Directory holding downloaded reference data."""
    override = os.environ.get("METHODS_LINT_DATA")
    if override:
        return Path(override)
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "methods-lint"


def index_path() -> Path:
    return data_dir() / INDEX_NAME


def normalize(name: str) -> str:
    """Key used to compare names: lower case, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def parse_cellosaurus(lines: Iterable[str]) -> Iterator[dict]:
    """Yield one dict per entry of a Cellosaurus flat file (cellosaurus.txt).

    Each entry is a block of ``XX   value`` lines closed by ``//``. Only the
    fields methods-lint uses are kept: ID, AC, SY and CC.
    """
    entry: Optional[dict] = None
    for raw in lines:
        line = raw.rstrip("\n")
        if line.startswith("//"):
            if entry and entry.get("name") and entry.get("accession"):
                yield entry
            entry = None
            continue
        if len(line) < 6 or line[2:5] != "   ":
            continue  # header text, separators
        code, value = line[:2], line[5:].strip()
        if code == "ID":
            entry = {"name": value, "accession": "", "synonyms": [], "comments": []}
        elif entry is None:
            continue
        elif code == "AC":
            entry["accession"] = value
        elif code == "SY":
            entry["synonyms"].extend(s.strip() for s in value.split(";") if s.strip())
        elif code == "CC":
            entry["comments"].append(value)


def cellosaurus_version(lines: Iterable[str]) -> str:
    """Best-effort read of the release number from the file header."""
    for i, line in enumerate(lines):
        m = re.search(r"Version:\s*(\S+)", line)
        if m:
            return m.group(1)
        if i > 200 or line.startswith("ID   "):
            break
    return ""


def build_index(source: Path) -> dict:
    """Build the problematic-cell-line index from a cellosaurus.txt file."""
    with source.open(encoding="utf-8", errors="replace") as fh:
        version = cellosaurus_version(fh)

    names: Dict[str, List[int]] = {}
    labels: Dict[str, List[str]] = {}
    lines: List[dict] = []
    total = 0
    with source.open(encoding="utf-8", errors="replace") as fh:
        for entry in parse_cellosaurus(fh):
            total += 1
            problems = []
            for comment in entry["comments"]:
                m = _PROBLEMATIC.match(comment)
                if m:
                    problems.append(m.group(1).strip())
            if not problems:
                continue
            idx = len(lines)
            lines.append(
                {
                    "name": entry["name"],
                    "accession": entry["accession"],
                    "problem": " ".join(problems),
                }
            )
            for label in [entry["name"], *entry["synonyms"]]:
                key = normalize(label)
                if len(key) < 2 or key.isdigit():
                    continue
                bucket = names.setdefault(key, [])
                if idx not in bucket:
                    bucket.append(idx)
                spellings = labels.setdefault(key, [])
                if label not in spellings:
                    spellings.append(label)

    return {
        "format": INDEX_FORMAT,
        "source": "Cellosaurus",
        "source_version": version,
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "entries_scanned": total,
        "lines": lines,
        "names": names,
        "labels": labels,
    }


def write_index(index: dict, path: Optional[Path] = None) -> Path:
    path = path or index_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    return path


def load_index(path: Optional[Path] = None) -> Optional[dict]:
    """Return the index, or None if it is missing or from an older version."""
    path = path or index_path()
    if not path.exists():
        return None
    index = json.loads(path.read_text(encoding="utf-8"))
    if index.get("format") != INDEX_FORMAT:
        return None
    return index


def index_is_outdated(path: Optional[Path] = None) -> bool:
    """True if an index file exists but was built by an older version."""
    path = path or index_path()
    if not path.exists():
        return False
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("format") != INDEX_FORMAT
    except ValueError:
        return True


def download_cellosaurus(dest: Path, url: str = CELLOSAURUS_URL) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "methods-lint"})
    with urllib.request.urlopen(request) as response, dest.open("wb") as out:
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
    return dest
