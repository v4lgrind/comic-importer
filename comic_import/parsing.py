import re
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True)
class Parsed:
    series: str
    number: int | None
    title: str | None


_PREFIX = re.compile(r"^comics[ .]fr[ .]-[ .]", re.IGNORECASE)
_READING_ORDER = re.compile(r"^\d{3,5}-(?=[^\d\s-])")          # pack en ordre de lecture : « 0052-Aquaman #005 »
_EXTRA_EXT = re.compile(r"\.(?:cbz|cbr|cb7|pdf)$", re.IGNORECASE)  # « x.cbz.cbz »
_NUMBER_PATTERNS = (
    re.compile(r"\(T(\d{1,3})\)", re.IGNORECASE),
    re.compile(r"\b(?:tome|vol\.?)\s*(\d{1,3})\b", re.IGNORECASE),
    re.compile(r"\bv\d{1,2}\s+#?(\d{1,4})(?:\.\d+)?(?=\s|$)", re.IGNORECASE),   # « Batman v2 002 »
    re.compile(r"\b[tv](\d{1,3})\b", re.IGNORECASE),
    re.compile(r"\bissue\s*#?(\d{1,4})\b", re.IGNORECASE),   # « Green Lantern - Issue #32 »
    re.compile(r"#(\d{1,4})\b"),
    re.compile(r"\s-\s(\d{1,3})\b"),
    re.compile(r"\s(\d{1,3})(?:\.\d+)?(?=\s|$)"),   # dernier nombre : « Earth 2 001 », « Batman 023.1 »
)
_EDGES = " -"


def _strip_parens(s: str) -> str:
    return re.sub(r"\([^)]*\)", " ", s)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(_EDGES)


def _last(pattern: re.Pattern, s: str) -> re.Match | None:
    matches = list(pattern.finditer(s))
    return matches[-1] if matches else None


def parse_filename(name: str) -> Parsed:
    stem = PurePath(name).stem
    stem = _READING_ORDER.sub("", _EXTRA_EXT.sub("", stem))
    stem = _PREFIX.sub("", stem)

    slug = False
    if stem.count(".") + stem.count("_") > stem.count(" "):
        stem = stem.replace(".", " ").replace("_", " ")
    elif " " not in stem and stem.count("-") >= 2:
        stem = stem.replace("-", " ")
        slug = True

    stem = re.sub(r"\[[^\]]*\]", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()

    for pattern in _NUMBER_PATTERNS:
        m = pattern.search(stem) if pattern is not _NUMBER_PATTERNS[-1] else _last(pattern, stem)
        if m:
            break
    else:
        return Parsed(_clean(_strip_parens(stem)), None, None)

    series = _clean(_strip_parens(stem[: m.start()]))
    title = _clean(stem[m.end():].split("(", 1)[0]) or None
    if slug:
        series = series.title()
        if title:
            title = title[0].upper() + title[1:]
    return Parsed(series, int(m.group(1)), title)


def guess_series(names: list[str]) -> str:
    counts = Counter(parse_filename(n).series for n in names)
    if not counts:
        return ""
    best = max(counts.values())
    return next(s for s in counts if counts[s] == best)
