"""Grand Comics Database (comics.org) : les éditions françaises (Urban Comics…) que Comic Vine n'a pas.

Lit le dump SQLite téléchargé à la main (compte gratuit sur comics.org, page « Download ») et déposé
dans data/gcd/ ; le plus récent (nom « AAAA-MM-JJ.db ») est utilisé. Tout est local : aucune limite
de requêtes. Le dump ne contient pas les couvertures."""
import re
import sqlite3
from pathlib import Path

from .comicvine import Issue, Volume
from .i18n import tr

_DUMP = re.compile(r"\d{4}-\d{2}-\d{2}\.db")
# rôles GCD (gcd_credit_type) -> champs ComicInfo
_ROLES = {1: ("Writer",), 2: ("Penciller",), 3: ("Inker",), 4: ("Colorist",), 5: ("Letterer",),
          7: ("Penciller", "Inker")}
_COMIC_STORY = 19


def latest_dump(folder: Path) -> Path | None:
    dumps = sorted(p for p in folder.glob("*.db") if _DUMP.fullmatch(p.name)) if folder.is_dir() else []
    return dumps[-1] if dumps else None


class GCD:
    def __init__(self, path: Path, language: str = "fr"):
        self.path = path
        self.language = language

    def _query(self, sql: str, *args) -> list[tuple]:
        # une connexion par appel : les pages web et les tâches tournent dans des threads différents
        db = sqlite3.connect(f"file:{self.path}?mode=ro&immutable=1", uri=True)
        try:
            return db.execute(sql, args).fetchall()
        finally:
            db.close()

    def _volumes(self, where: str, *args) -> list[Volume]:
        rows = self._query(
            "select s.id, s.name, s.year_began, p.name, s.issue_count from gcd_series s "
            "join gcd_publisher p on p.id = s.publisher_id join stddata_language l on l.id = s.language_id "
            f"where s.deleted = 0 and {where} order by s.issue_count desc limit 100", *args)
        return [Volume(i, name, str(year) if year else None, pub, count, source="gcd")
                for i, name, year, pub, count in rows]

    def search_volumes(self, query: str) -> list[Volume]:
        """Séries de la langue du pack dont le nom contient tous les mots cherchés, dans l'ordre."""
        words = query.split()
        if not words:
            return []
        return self._volumes("l.code = ? and s.name like ?", self.language, "%" + "%".join(words) + "%")

    def volume(self, series_id: int) -> Volume:
        found = self._volumes("s.id = ?", series_id)
        if not found:
            raise LookupError(tr("gcd.series_not_found", id=series_id))
        return found[0]

    def issues(self, series_id: int) -> list[Issue]:
        """Tomes de la série, sans les variantes de couverture."""
        rows = self._query("select id, number, title from gcd_issue where series_id = ? and deleted = 0 "
                           "and variant_of_id is null order by sort_code", series_id)
        return [Issue(i, number, (title or "").strip() or None) for i, number, title in rows]

    def comicinfo(self, issue_id: int) -> dict[str, str]:
        """Champs ComicInfo d'un tome : titre, date, éditeur, ISBN, auteurs et numéros VO contenus."""
        (title, _number, key_date, isbn, barcode, year_began, publisher, language), = self._query(
            "select i.title, i.number, i.key_date, i.valid_isbn, i.barcode, s.year_began, p.name, l.code "
            "from gcd_issue i join gcd_series s on s.id = i.series_id join gcd_publisher p on p.id = s.publisher_id "
            "join stddata_language l on l.id = s.language_id where i.id = ?", issue_id)
        info: dict[str, str] = {}
        if title and title.strip():
            info["Title"] = title.strip()
        info["Volume"] = str(year_began)
        contents = self._contents(issue_id)
        if contents:
            info["Summary"] = "Contient : " + contents
        info["Notes"] = f"Tagué par comic-import depuis la Grand Comics Database [GCD issue {issue_id}]"
        year, month = (key_date or "")[:4], (key_date or "")[5:7]
        if year.isdigit() and year != "0000":
            info["Year"] = year
            if month.isdigit() and month != "00":
                info["Month"] = str(int(month))
        for field, names in self._credits(issue_id).items():
            info[field] = ", ".join(names)
        info["Publisher"] = publisher
        info["Web"] = f"https://www.comics.org/issue/{issue_id}/"
        info["LanguageISO"] = language
        if isbn or barcode:
            info["GTIN"] = isbn or barcode
        return info

    def _contents(self, issue_id: int) -> str:
        """Numéros VO repris dans ce tome, groupés par série : « Dark Nights: Metal #1, 2, 3 ; … »."""
        rows = self._query(
            "select s.name, i.number from gcd_issue i join gcd_series s on s.id = i.series_id where i.id in "
            "(select origin_issue_id from gcd_reprint where target_issue_id = ?) order by i.key_date, i.sort_code",
            issue_id)
        by_series: dict[str, list[str]] = {}
        for series, number in rows:
            numbers = by_series.setdefault(series, [])
            if number not in numbers:          # une variante de couverture reprise compte une fois
                numbers.append(number)
        return " ; ".join(f"{s} #{', '.join(numbers)}" for s, numbers in by_series.items())

    def _credits(self, issue_id: int) -> dict[str, list[str]]:
        """Auteurs des histoires du tome, ou à défaut des histoires VO qu'il reprend."""
        # deux requêtes indexées plutôt qu'un « or » qui parcourrait toute la table des histoires
        own = [i for i, in self._query("select id from gcd_story where issue_id = ? and deleted = 0 and type_id = ?",
                                       issue_id, _COMIC_STORY)]
        stories = own or [i for i, in self._query(
            "select st.id from gcd_reprint r join gcd_story st on st.id = r.origin_id "
            "where r.target_issue_id = ? and st.deleted = 0 and st.type_id = ?", issue_id, _COMIC_STORY)]
        if not stories:
            return {}
        rows = self._query(
            "select sc.credit_type_id, nd.name from gcd_story_credit sc join gcd_creator_name_detail nd on nd.id = sc.creator_id "
            f"where sc.deleted = 0 and sc.story_id in ({','.join('?' * len(stories))}) order by sc.story_id, sc.id", *stories)
        credits: dict[str, list[str]] = {}
        for role, name in rows:
            for field in _ROLES.get(role, ()):
                if name not in credits.setdefault(field, []):
                    credits[field].append(name)
        return credits
