"""Prépare une série sans écran quand c'est sûr, pour les gros packs (centaines de séries).

- Fichiers déjà tagués depuis Comic Vine : gardés tels quels (aucun appel Comic Vine).
- Autres fichiers : édition d'un tome déjà tagué de la série (identifiant Comic Vine), sinon
  UNE seule édition Comic Vine au nom exact (et même année si connue) ; chaque fichier doit y
  trouver son numéro de tome.
Pack en VF (base GCD fournie) : la Grand Comics Database remplace la recherche Comic Vine, avec le même
principe (une seule série au nom exact, ou à défaut finissant par ce nom : « Death Metal » -> « Batman Death
Metal ») ; jamais de correspondance Comic Vine automatique, ses homonymes VO ou étrangers trompent.
Sinon la série part en vérification manuelle. Tout passe par l'écran récapitulatif avant l'import."""
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from .comicvine import Volume
from .grouping import Group, existing_tag, normalize
from .i18n import translate
from .matching import associate
from .parsing import parse_filename
from .pipeline import Job, gcd_jobs, jobs_from


class Edition(NamedTuple):
    kind: str                    # "tags" (entièrement taguée), "cv", "gcd" ou "none"
    name: str | None = None
    year: str | None = None
    publisher: str | None = None
    from_tags: bool = False      # édition Comic Vine déduite des tags du fichier (sans année)

    @property
    def via_tags(self) -> bool:
        return self.kind == "tags" or self.from_tags


def edition_label(lang: str, edition: Edition) -> str:
    """Texte de l'édition retenue, traduit à l'affichage (la langue peut changer entre-temps)."""
    if edition.kind == "tags":
        return translate(lang, "edition.tagged")
    if edition.kind == "none":
        return translate(lang, "edition.no_cv")
    if edition.kind == "gcd":
        return f"{edition.name} ({edition.year or '?'}, {edition.publisher}) · GCD"
    if edition.year:
        return f"{edition.name} ({edition.year})"
    return translate(lang, "edition.from_tags", name=edition.name)


class Plan(NamedTuple):
    jobs: list[Job]
    edition: Edition             # correspondance retenue, pour l'écran de vérification
    cover_url: str | None = None  # couverture Comic Vine (1er tome associé, sinon l'édition)


def first_file_cover(group: Group, assignments: list, volume: Volume | None) -> str | None:
    """Couverture Comic Vine montrée face au 1er fichier de la série : celle du tome associé à CE fichier,
    sinon celle de l'édition. Jamais le tome d'un autre fichier, pour que la comparaison reste juste."""
    first = next((a for a in assignments if a.src == group.files[0]), None)
    if first and first.issue and first.issue.cover_url:
        return first.issue.cover_url
    return volume.cover_url if volume else None


def split_tagged(files: list[Path], series: str) -> tuple[list[Job], list[Path]]:
    kept, rest = [], []
    for f in files:
        tag = existing_tag(f)
        if tag:
            kept.append(Job(f, series, tag.number, tag.title, None, keep_info=True))
        else:
            rest.append(f)
    return kept, rest


def year_hint(group: Group) -> str | None:
    years = [t.year for t in map(existing_tag, group.files) if t and t.year]
    return min(years) if years else group.year


def pack_publisher(files: list[Path]) -> str | None:
    """Éditeur le plus fréquent dans les tags déjà présents (ex. « DC Comics » pour un pack New 52)."""
    counts = Counter(t.publisher for t in map(existing_tag, files) if t and t.publisher)
    return counts.most_common(1)[0][0] if counts else None


def pick_volume(volumes: list[Volume], name: str, year: str | None,
                min_count: int | None = None, publisher: str | None = None) -> Volume | None:
    exact = [v for v in volumes if normalize(v.name) == normalize(name)]
    if year:
        exact = [v for v in exact if v.start_year == year]
    # départage : l'édition doit contenir le plus grand numéro présent, puis éditeur du pack
    if len(exact) > 1 and min_count:
        exact = [v for v in exact if v.count >= min_count]
    if len(exact) > 1 and publisher:
        exact = [v for v in exact if normalize(v.publisher or "") == normalize(publisher)] or exact
    return exact[0] if len(exact) == 1 else None


def gcd_edition(volume: Volume) -> Edition:
    return Edition("gcd", volume.name, volume.start_year, volume.publisher)


def pick_gcd_series(volumes: list[Volume], name: str, year: str | None, min_count: int | None) -> Volume | None:
    wanted = normalize(name)
    for same in (lambda v: normalize(v.name) == wanted, lambda v: normalize(v.name).endswith(" " + wanted)):
        found = [v for v in volumes if same(v)]
        if year:
            found = [v for v in found if v.start_year == year]
        if len(found) > 1 and min_count:
            found = [v for v in found if v.count >= min_count]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def _gcd_plan(group: Group, kept: list[Job], rest: list[Path], gcd) -> Plan | None:
    numbers = [n for n in (parse_filename(f.name).number for f in rest) if n is not None]
    volume = pick_gcd_series(gcd.search_volumes(group.name), group.name, year_hint(group), max(numbers) if numbers else None)
    if volume is None:
        return None
    issues = gcd.issues(volume.id)
    assignments = associate(rest, issues)
    if len(assignments) == 1 and assignments[0].issue is None and assignments[0].parsed.number is None and len(issues) == 1:
        assignments[0].issue = issues[0]   # one-shot (« Doom War.cbz ») face à une série d'un seul tome
    if any(a.issue is None for a in assignments):
        return None
    return Plan(kept + gcd_jobs(assignments, group.name, gcd), gcd_edition(volume))


def auto_plan(group: Group, cv, publisher: str | None = None, gcd=None) -> Plan | None:
    """(tomes prêts, édition retenue) ou None si la série doit être vérifiée à la main.
    `gcd` fourni = pack en VF : la Grand Comics Database remplace la recherche Comic Vine."""
    kept, rest = split_tagged(group.files, group.name)
    if not rest:
        return Plan(kept, Edition("tags"))
    tagged_ids = [t.issue_id for t in map(existing_tag, group.files) if t and t.issue_id]
    if gcd is not None and not tagged_ids:
        return _gcd_plan(group, kept, rest, gcd)
    if tagged_ids:
        volume = cv.volume_of_issue(tagged_ids[0])
    else:
        numbers = [n for n in (parse_filename(f.name).number for f in rest) if n is not None]
        volume = pick_volume(cv.search_volumes(group.name), group.name, year_hint(group),
                             max(numbers) if numbers else None, publisher)
    if volume is None:
        return None
    assignments = associate(rest, cv.issues(volume.id))
    if any(a.issue is None for a in assignments):
        return None
    edition = Edition("cv", volume.name, volume.start_year, volume.publisher, from_tags=not volume.start_year)
    return Plan(kept + jobs_from(assignments, group.name), edition, first_file_cover(group, assignments, volume))
