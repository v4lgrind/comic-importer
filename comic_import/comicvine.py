import json
import os
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import httpx

BASE_URL = "https://comicvine.gamespot.com/api"
USER_AGENT = "comic-import/1.0 (homelab)"
_PAGE = 100
# Réponses gardées sur disque entre deux lancements : la limite Comic Vine (~200 requêtes/heure par
# type de requête) est le vrai goulot d'un gros pack, et les éditions/tomes changent rarement.
CACHE_TTL = 14 * 24 * 3600
_VOLUME_FIELDS = "id,name,start_year,publisher,count_of_issues,image"


@dataclass(frozen=True)
class Volume:
    id: int
    name: str
    start_year: str | None
    publisher: str | None
    count: int
    cover_url: str | None = None
    source: str = "cv"            # "cv" (Comic Vine) ou "gcd" (Grand Comics Database)

    @property
    def ref(self) -> str:
        """Identifiant pour les adresses de l'interface : « 4050-123 » (Comic Vine) ou « gcd-123 »."""
        return f"{'gcd' if self.source == 'gcd' else '4050'}-{self.id}"


def _volume(v: dict) -> Volume:
    return Volume(v["id"], (v.get("name") or "").strip(), v.get("start_year"), (v.get("publisher") or {}).get("name"),
                  v.get("count_of_issues") or 0, (v.get("image") or {}).get("small_url"))


@dataclass(frozen=True)
class Issue:
    id: int
    number: str
    name: str | None
    cover_url: str | None = None


class ComicVineError(Exception):
    pass


class ComicVineRateLimited(ComicVineError):
    pass


class ComicVine:
    def __init__(self, api_key: str, client: httpx.Client | None = None, cache_file: Path | None = None,
                 now=time.time):
        self._key = api_key
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=20)
        self._cache_file = cache_file
        self._now = now
        self._cache: dict[str, dict] = self._load()
        self.requests: Counter = Counter()   # appels réseau réels, par type (search, volumes, issues, issue)

    def _load(self) -> dict:
        try:
            return json.loads(self._cache_file.read_text()) if self._cache_file else {}
        except (OSError, ValueError):
            return {}

    def _save(self) -> None:
        if not self._cache_file:
            return
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._cache, ensure_ascii=False))
        os.replace(tmp, self._cache_file)

    def _get(self, path: str, **params) -> dict:
        cache_key = json.dumps([path, sorted(params.items())], ensure_ascii=False)   # sans la clé API
        hit = self._cache.get(cache_key)
        if hit and self._now() - hit["t"] < CACHE_TTL:
            return hit["data"]
        self.requests[path.strip("/").split("/")[0]] += 1
        try:
            r = self._client.get(path, params={"api_key": self._key, "format": "json", **params},
                                 headers={"User-Agent": USER_AGENT})
        except httpx.HTTPError as e:
            raise ComicVineError("Comic Vine injoignable (délai dépassé ou réseau)") from e
        if r.status_code == 401:
            raise ComicVineError("Clé Comic Vine refusée")
        if r.status_code in (420, 429):
            raise ComicVineRateLimited("Limite de requêtes Comic Vine atteinte, réessayez dans une heure")
        if r.status_code != 200:
            raise ComicVineError(f"Comic Vine indisponible (HTTP {r.status_code})")
        try:
            data = r.json()
        except ValueError as e:
            raise ComicVineError("Réponse Comic Vine illisible") from e
        if data.get("status_code") == 100:
            raise ComicVineError("Clé Comic Vine refusée")
        if data.get("status_code") == 107:
            raise ComicVineRateLimited("Limite de requêtes Comic Vine atteinte, réessayez dans une heure")
        if data.get("status_code") != 1:
            raise ComicVineError(f"Erreur Comic Vine : {data.get('error', 'inconnue')}")
        self._cache[cache_key] = {"t": self._now(), "data": data}
        self._save()
        return data

    def check_key(self) -> None:
        """Vraie requête, jamais servie par le cache (sa clé n'inclut pas la clé API) : ComicVineError si refusée."""
        self._cache.pop(json.dumps(["/types/", []]), None)
        self._get("/types/")

    def search_volumes(self, query: str) -> list[Volume]:
        fields = _VOLUME_FIELDS
        try:
            data = self._get("/search/", resources="volume", query=query, limit=20, field_list=fields)
        except ComicVineRateLimited:
            # la recherche a son propre quota horaire ; /volumes/ (nom contenant, éditions les plus
            # longues d'abord) en a un autre. Moins précis pour les noms très courants.
            data = self._get("/volumes/", filter=f"name:{query.replace(',', ' ')}", limit=100,
                             sort="count_of_issues:desc", field_list=fields)
        return [_volume(v) for v in data.get("results") or []]

    def volume(self, volume_id: int) -> Volume:
        """Édition par son identifiant (4050-xxxx dans l'adresse Comic Vine) : quand la recherche ne la trouve pas."""
        return _volume(self._get(f"/volume/4050-{volume_id}/", field_list=_VOLUME_FIELDS)["results"])

    def volume_of_issue(self, issue_id: int) -> Volume:
        """Édition d'un tome déjà tagué : évite une recherche par nom."""
        volume = self._get(f"/issue/4000-{issue_id}/", field_list="volume")["results"]["volume"]
        return Volume(volume["id"], (volume.get("name") or "").strip(), None, None, 0)

    def issues(self, volume_id: int) -> list[Issue]:
        out: list[Issue] = []
        offset = 0
        while True:
            data = self._get("/issues/", filter=f"volume:{volume_id}", field_list="id,issue_number,name,image",
                             sort="issue_number:asc", limit=_PAGE, offset=offset)
            results = data.get("results") or []
            out += [Issue(i["id"], i.get("issue_number") or "", (i.get("name") or "").strip() or None,
                          (i.get("image") or {}).get("small_url")) for i in results]
            offset += _PAGE
            if not results or offset >= (data.get("number_of_total_results") or 0):
                return out
