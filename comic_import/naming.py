import re
from pathlib import Path

from .i18n import tr

_FORBIDDEN = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')


def sanitize(s: str) -> str:
    s = re.sub(r"\s+", " ", _FORBIDDEN.sub(" ", s)).strip()
    return s.lstrip(". ").strip()


def target_path(library: Path, series: str, number: int | None, title: str | None) -> Path:
    series = sanitize(series)
    if not series:
        raise ValueError(tr("naming.empty_series"))
    name = series
    if number is not None:
        name += f" - T{number:02d}"
        if title and sanitize(title):
            name += f" - {sanitize(title)}"
    return library / series / f"{name}.cbz"
