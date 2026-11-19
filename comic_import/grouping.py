"""Regroupe les fichiers d'un pack par série, pour importer plusieurs séries d'un coup.

Pour chaque fichier, la série vient (dans l'ordre) : du ComicInfo.xml déjà présent, du nom
du fichier, puis du nom de son dossier. L'année (« (1963) », ou Volume du ComicInfo)
sépare les relances d'une même série."""
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .parsing import parse_filename

_YEAR = re.compile(r"\(((?:19|20)\d{2})\)")


@dataclass
class Group:
    name: str
    year: str | None
    files: list[Path] = field(default_factory=list)

    @property
    def label(self) -> str:
        return self.name + (f" ({self.year})" if self.year else "")


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("&", " and ")   # « Pain & Prejudice »
    return " ".join(re.sub(r"[^\w]+", " ", s).split())


def _read_comicinfo(path: Path) -> ET.Element | None:
    if path.suffix.lower() != ".cbz":
        return None
    try:
        with zipfile.ZipFile(path) as z:
            return ET.fromstring(z.read("ComicInfo.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError):
        return None


@dataclass(frozen=True)
class ExistingTag:
    series: str
    number: int | None
    title: str | None
    year: str | None
    issue_id: int | None = None
    publisher: str | None = None


def existing_tag(path: Path) -> ExistingTag | None:
    """ComicInfo déjà rempli depuis Comic Vine (ComicTagger) : on le garde, sans rappeler Comic Vine."""
    root = _read_comicinfo(path)
    if root is None:
        return None
    series = (root.findtext("Series") or "").strip()
    source = ((root.findtext("Web") or "") + (root.findtext("Notes") or "")).lower()
    if not series or "comicvine" not in source.replace(" ", ""):
        return None
    try:
        number = int(float(root.findtext("Number") or ""))
    except ValueError:
        number = None
    year = (root.findtext("Year") or "").strip()
    m = re.search(r"4000-(\d+)|issue id (\d+)", source)
    return ExistingTag(series, number, (root.findtext("Title") or "").strip() or None,
                       year if re.fullmatch(r"(?:19|20)\d{2}", year) else None,
                       int(m.group(1) or m.group(2)) if m else None,
                       (root.findtext("Publisher") or "").strip() or None)


def _comicinfo(path: Path) -> tuple[str | None, str | None]:
    root = _read_comicinfo(path)
    if root is None:
        return None, None
    series = (root.findtext("Series") or "").strip() or None
    volume = (root.findtext("Volume") or "").strip()
    return series, volume if re.fullmatch(r"(?:19|20)\d{2}", volume) else None


@dataclass(frozen=True)
class _File:
    path: Path
    series: str
    year: str | None          # année de la série (ComicInfo Volume, dossier « Batman (2011) »)
    cover_year: str | None    # année de parution du tome, dans le nom du fichier
    issue: tuple | None       # (numéro, titre) : un numéro répété = relance de la série


def _year(name: str) -> str | None:
    m = _YEAR.search(name)
    return m.group(1) if m else None


def _describe(path: Path) -> _File:
    parsed = parse_filename(path.name)
    issue = (parsed.number, parsed.title) if parsed.number is not None else None
    series, year = _comicinfo(path)
    if series:
        return _File(path, series, year, None, issue)
    series = parsed.series
    folder = path.parent.name
    folder_series = parse_filename(folder + ".dir").series or folder
    if not series:
        series = folder_series
    year = _year(folder) if normalize(folder_series) == normalize(series) else None
    return _File(path, series, year, _year(path.name), issue)


def _split_relaunches(files: list[_File]) -> list[list[_File]]:
    """Fichiers d'un même nom de série sans année de série connue : on suit l'ordre de parution
    et on ouvre une nouvelle série dès qu'un numéro de tome revient (Amazing Spider-Man 1963 puis 1999)."""
    dated = sorted((f for f in files if f.cover_year), key=lambda f: (f.cover_year, str(f.path)))
    undated = [f for f in files if not f.cover_year]
    clusters: list[list[_File]] = []
    seen: set = set()
    for f in dated:
        if not clusters or (f.issue is not None and f.issue in seen):
            clusters.append([])
            seen = set()
        clusters[-1].append(f)
        if f.issue is not None:
            seen.add(f.issue)
    if undated:
        if len(clusters) == 1:
            clusters[0] += undated
        else:
            clusters.append(undated)
    return clusters


def group_by_series(files: list[Path]) -> list[Group]:
    buckets: dict[tuple[str, str | None], list[_File]] = defaultdict(list)
    for f in map(_describe, files):
        buckets[(normalize(f.series), f.year)].append(f)

    found: dict[tuple[str, str | None], list[_File]] = defaultdict(list)
    for (norm, year), members in buckets.items():
        for cluster in ([members] if year else _split_relaunches(members)):
            years = [f.cover_year for f in cluster if f.cover_year]
            found[(norm, year or (min(years) if years else None))] += cluster

    # sans aucune année : rejoint la série de même nom si elle est la seule
    for norm, year in [k for k in found if k[1] is None]:
        dated = [k for k in found if k[0] == norm and k[1] is not None]
        if len(dated) == 1:
            found[dated[0]] += found.pop((norm, None))

    groups = []
    for (norm, year), members in found.items():
        name = Counter(f.series for f in sorted(members, key=lambda f: str(f.path))).most_common(1)[0][0]
        groups.append(Group(name, year, sorted((f.path for f in members), key=str)))
    return sorted(groups, key=lambda g: (normalize(g.name), g.year or ""))


def merge(groups: list[Group]) -> Group:
    """Fusion manuelle (ex. « Dune » + « Dune: House Atreides ») : garde le nom du premier."""
    return Group(groups[0].name, groups[0].year, sorted((f for g in groups for f in g.files), key=str))
