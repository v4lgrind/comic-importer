"""Un lot d'import, sans interface : séries cochées -> préparation -> vérifications -> tomes à importer.

Utilisé par l'interface web."""
import time
from collections.abc import Callable

from .autoplan import auto_plan, pack_publisher, split_tagged
from .comicvine import ComicVineError
from .grouping import Group
from .pipeline import Job

RATE_LIMIT_PAUSE = 900
RATE_LIMIT_RETRIES = 4


class Batch:
    def __init__(self, groups: list[Group], cv, sleep: Callable[[float], None] = time.sleep, gcd=None):
        self.groups = groups
        self.cv = cv
        self.gcd = gcd                           # fourni = pack en VF (Grand Comics Database)
        self.sleep = sleep
        self.jobs: dict[int, list[Job]] = {}     # n° de série -> tomes prêts
        self.editions: dict[int, str] = {}       # n° de série -> édition retenue
        self.covers: dict[int, str | None] = {}  # n° de série -> couverture Comic Vine retenue
        self.review: list[int] = []              # séries que la préparation n'a pas su faire seule
        self.skipped: set[int] = set()

    def __getstate__(self) -> dict:
        # clients Comic Vine / GCD (connexions) et sleep : remis par l'interface au rechargement
        return {k: v for k, v in self.__dict__.items() if k not in ("cv", "gcd", "sleep")}

    def _plan(self, group: Group, publisher: str | None, log: Callable[[str], None]):
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            try:
                return auto_plan(group, self.cv, publisher, self.gcd)
            except ComicVineError as e:
                if not str(e).startswith("Limite") or attempt == RATE_LIMIT_RETRIES:
                    log(f"{group.label} : {e}")
                    return None
                log(f"{e} : pause de {RATE_LIMIT_PAUSE // 60} min…")
                self.sleep(RATE_LIMIT_PAUSE)

    def prepare(self, log: Callable[[str], None] = lambda _: None,
                step: Callable[[int, int], None] = lambda done, total: None) -> None:
        self.jobs, self.editions, self.covers, self.review = {}, {}, {}, []   # relançable après un redémarrage
        publisher = pack_publisher([f for g in self.groups for f in g.files])
        for key, group in enumerate(self.groups):
            plan = self._plan(group, publisher, log)
            if plan:
                self.jobs[key], self.editions[key], self.covers[key] = plan
                log(f"{group.label} : {plan.edition}")
            else:
                self.review.append(key)
                log(f"{group.label} : à choisir à la main")
            step(key + 1, len(self.groups))

    def pending_review(self) -> list[int]:
        return [k for k in self.review if k not in self.jobs and k not in self.skipped]

    def validate(self, key: int, series: str, jobs: list[Job], edition: str, cover_url: str | None = None) -> None:
        """Série vérifiée à la main ; ses fichiers déjà tagués suivent le nom de série choisi."""
        kept, _ = split_tagged(self.groups[key].files, series)
        self.jobs[key], self.editions[key], self.covers[key] = kept + jobs, edition, cover_url
        self.skipped.discard(key)

    def skip(self, key: int) -> None:
        self.jobs.pop(key, None)
        self.editions.pop(key, None)
        self.covers.pop(key, None)
        self.skipped.add(key)

    def all_jobs(self) -> list[Job]:
        return [j for k in sorted(self.jobs) for j in self.jobs[k]]
