import os
import shutil
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .convert import to_cbz
from .i18n import translate, tr
from .matching import Assignment, issue_int
from .naming import target_path
from .sources import record_import
from .tagging import RateLimited, set_fields, set_series, tag_with_comictagger, write_comicinfo, write_minimal_comicinfo

# Après l'attente propre à ComicTagger (~20 min), on patiente encore avant de réessayer le même tome :
# la limite Comic Vine porte sur une heure glissante.
RATE_LIMIT_PAUSE = 900
RATE_LIMIT_RETRIES = 4


@dataclass(frozen=True)
class Job:
    src: Path
    series: str
    number: int | None
    title: str | None
    issue_id: int | None
    keep_info: bool = False   # déjà tagué depuis Comic Vine : garder son ComicInfo.xml
    info: tuple = ()          # champs ComicInfo déjà connus (Grand Comics Database), écrits tels quels
    elsewhere: bool = False   # tome pris dans une autre série Comic Vine : son numéro est celui du fichier


@dataclass(frozen=True)
class Result:
    job: Job
    status: Literal["imported", "skipped", "error"]
    message: str
    target: Path
    message_key: str | None = None   # clé du catalogue pour les messages connus, traduits à l'affichage


def result_text(lang: str, result: Result) -> str:
    return translate(lang, result.message_key) if result.message_key else result.message


def jobs_from(assignments: list[Assignment], series: str) -> list[Job]:
    jobs = []
    for a in assignments:
        if a.issue is not None:
            number = issue_int(a.issue)
            jobs.append(Job(a.src, series, number if number is not None else a.parsed.number,
                            a.issue.name or a.parsed.title, a.issue.id))
        else:
            jobs.append(Job(a.src, series, a.parsed.number, a.parsed.title, None))
    return jobs


def gcd_jobs(assignments: list[Assignment], series: str, gcd) -> list[Job]:
    """Tomes associés à la Grand Comics Database : leurs champs ComicInfo sont lus tout de suite (base locale)."""
    jobs = []
    for a in assignments:
        if a.issue is None:
            jobs.append(Job(a.src, series, a.parsed.number, a.parsed.title, None))
            continue
        number = issue_int(a.issue)
        if number is None:
            # « [nn] » = tome sans numéro dans la GCD (one-shot) : tome 1, comme le reste de la bibliothèque
            number = a.parsed.number if a.parsed.number is not None else 1 if a.issue.number.strip() == "[nn]" else None
        jobs.append(Job(a.src, series, number, a.issue.name or a.parsed.title, None,
                        info=tuple(gcd.comicinfo(a.issue.id).items())))
    return jobs


def _import_one(job: Job, target: Path, workdir: Path, api_key: str, tagger) -> None:
    jobdir = Path(tempfile.mkdtemp(dir=workdir))
    try:
        cbz = to_cbz(job.src, jobdir)
        if job.keep_info:
            set_series(cbz, job.series)
        elif job.issue_id is not None:
            tagger(cbz, job.issue_id, api_key)
            if job.elsewhere:     # numéro et nombre de tomes de l'autre série : Kavita mélangerait les tomes
                set_fields(cbz, {"Series": job.series, "Number": None if job.number is None else str(job.number),
                                 "Count": None})
            else:
                set_series(cbz, job.series)
        elif job.info:
            write_comicinfo(cbz, {**dict(job.info), "Series": job.series,
                                  "Number": None if job.number is None else str(job.number)})
        else:
            write_minimal_comicinfo(cbz, job.series, job.number, job.title)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        try:
            shutil.copyfile(cbz, part)
            os.replace(part, target)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
    finally:
        shutil.rmtree(jobdir, ignore_errors=True)


def run_batch(jobs: list[Job], library: Path, workdir: Path, journal: Path, api_key: str,
              on_progress: Callable[[int, int, Result], None] | None = None,
              tagger=tag_with_comictagger, on_wait: Callable[[str], None] | None = None,
              sleep: Callable[[float], None] = time.sleep) -> list[Result]:
    results = []
    for i, job in enumerate(jobs, 1):
        target = library
        try:
            target = target_path(library, job.series, job.number, job.title)
            if target.exists():
                result = Result(job, "skipped", tr("pipeline.exists"), target, "pipeline.exists")
            else:
                workdir.mkdir(parents=True, exist_ok=True)
                for attempt in range(RATE_LIMIT_RETRIES + 1):
                    try:
                        _import_one(job, target, workdir, api_key, tagger)
                        break
                    except RateLimited:
                        if attempt == RATE_LIMIT_RETRIES:
                            raise
                        if on_wait:
                            on_wait(tr("pipeline.rate_wait", minutes=RATE_LIMIT_PAUSE // 60, name=job.src.name))
                        sleep(RATE_LIMIT_PAUSE)
                record_import(journal, job.src, target)
                result = Result(job, "imported", tr("pipeline.imported"), target, "pipeline.imported")
        except Exception as e:  # un fichier en erreur ne doit pas arrêter le lot
            result = Result(job, "error", str(e) or type(e).__name__, target)
        results.append(result)
        if on_progress:
            on_progress(i, len(jobs), result)
    return results
