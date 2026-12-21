import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


COMICINFO = "ComicInfo.xml"


class TaggingError(Exception):
    pass


class RateLimited(TaggingError):
    """Limite Comic Vine (~200 requêtes/heure) atteinte malgré l'attente de ComicTagger."""


# ordre des champs du schéma ComicInfo 2.0
_FIELDS = ("Title", "Series", "Number", "Count", "Volume", "Summary", "Notes", "Year", "Month", "Writer",
           "Penciller", "Inker", "Colorist", "Letterer", "Publisher", "Web", "LanguageISO", "Manga",
           "StoryArc", "StoryArcNumber", "GTIN")


def write_comicinfo(cbz: Path, fields: dict[str, str]) -> None:
    root = ET.Element("ComicInfo")
    for name in _FIELDS:
        if fields.get(name):
            ET.SubElement(root, name).text = fields[name]
    _replace_comicinfo(cbz, ET.tostring(root, encoding="utf-8", xml_declaration=True))


def write_minimal_comicinfo(cbz: Path, series: str, number: int | None, title: str | None) -> None:
    write_comicinfo(cbz, {"Series": series, "Number": None if number is None else str(number), "Title": title})


def set_fields(cbz: Path, fields: dict[str, str | None]) -> None:
    """Remplace des champs du ComicInfo.xml déjà présent ; None retire le champ."""
    with zipfile.ZipFile(cbz) as z:
        root = ET.fromstring(z.read(COMICINFO))
    for name, value in fields.items():
        node = root.find(name)
        if value is None:
            if node is not None:
                root.remove(node)
            continue
        if node is None:
            node = ET.SubElement(root, name)
        node.text = value
    _replace_comicinfo(cbz, ET.tostring(root, encoding="utf-8", xml_declaration=True))


def set_series(cbz: Path, series: str) -> None:
    set_fields(cbz, {"Series": series})


def _replace_comicinfo(cbz: Path, xml: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=cbz.parent, suffix=".tmp")
    os.close(fd)
    os.chmod(tmp, cbz.stat().st_mode & 0o7777)   # mkstemp crée en 600 : garder les droits du fichier (lisible par Kavita, partages…)
    try:
        with zipfile.ZipFile(cbz) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as dst:
            for item in src.infolist():
                if item.filename != COMICINFO:
                    dst.writestr(item, src.read(item))
            dst.writestr(COMICINFO, xml)
        os.replace(tmp, cbz)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _has_comicinfo(cbz: Path) -> bool:
    try:
        with zipfile.ZipFile(cbz) as z:
            return COMICINFO in z.namelist()
    except zipfile.BadZipFile:
        return False


def tag_with_comictagger(cbz: Path, issue_id: int, api_key: str) -> None:
    comictagger = shutil.which("comictagger")   # installé dans l'image Docker de l'interface web
    if not comictagger:
        raise TaggingError("ComicTagger introuvable (lancer l'outil dans son conteneur)")
    cmd = [comictagger, "-s", "-t", "CR", "--wait-on-cv-rate-limit", "--cv-api-key", api_key,
           "--id", str(issue_id), "-o", str(cbz.resolve())]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise TaggingError("ComicTagger n'a pas pu être lancé") from e
    output = (r.stdout + r.stderr).replace(api_key, "***")
    if r.returncode != 0 or "Save complete" not in output or not _has_comicinfo(cbz):
        last = output.strip().splitlines()[-1] if output.strip() else f"code {r.returncode}"
        error = RateLimited if "rate limit" in output.lower() else TaggingError
        raise error(f"ComicTagger a échoué : {last}")
