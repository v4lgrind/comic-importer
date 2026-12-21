import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import EXTENSIONS


@dataclass(frozen=True)
class SourceFile:
    path: Path
    size: int
    imported: bool


def _imported_keys(journal: Path) -> set[tuple[str, int]]:
    if not journal.exists():
        return set()
    keys = set()
    for line in journal.read_text().splitlines():
        try:
            entry = json.loads(line)
            keys.add((entry["src"], entry["size"]))
        except (ValueError, KeyError):
            continue
    return keys


def find_sources(dirs: Iterable[Path], journal: Path, recursive: bool = True) -> list[SourceFile]:
    done = _imported_keys(journal)
    found = []
    for d in dirs:
        if not d.is_dir():
            continue
        for p in (d.rglob("*") if recursive else d.iterdir()):
            if p.is_file() and p.suffix.lower() in EXTENSIONS:
                p = p.absolute()
                size = p.stat().st_size
                found.append(SourceFile(p, size, (str(p), size) in done))
    return sorted(found, key=lambda f: str(f.path))


def record_import(journal: Path, src: Path, target: Path) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    src = src.absolute()
    entry = {"src": str(src), "size": src.stat().st_size, "target": str(target),
             "date": datetime.now().isoformat(timespec="seconds")}
    with journal.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
