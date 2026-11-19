"""Réglages : tout vient des variables d'environnement (voir README)."""
import os
import shutil
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent


def _path(var: str, default: Path | str) -> Path:
    return Path(os.environ.get(var) or default)


# dossier des téléchargements (un sous-dossier par pack), lu sans jamais être modifié
SOURCES_DIR = _path("COMIC_IMPORT_SOURCES", "/sources")
# bibliothèque de comics lue par Kavita : <Série>/<Série> - T<NN> - <Titre>.cbz
LIBRARY_DIR = _path("COMIC_IMPORT_LIBRARY", "/library")
EXTENSIONS = frozenset({".cbz", ".cbr", ".cb7", ".pdf"})
# 7zz : dans le PATH de l'image Docker ; .tools/7zz pour lancer les tests hors conteneur
SEVEN_ZIP = PROJECT_DIR / ".tools" / "7zz"
if not SEVEN_ZIP.exists() and shutil.which("7zz"):
    SEVEN_ZIP = Path(shutil.which("7zz"))
# état persistant sous HOME (/data dans le conteneur)
JOURNAL = Path.home() / ".local" / "state" / "comic-import" / "imported.jsonl"
CV_CACHE = Path.home() / ".cache" / "comic-import" / "comicvine.json"
COVER_CACHE = Path.home() / ".cache" / "comic-import" / "covers"
# conversion d'un tome à la fois avant copie dans la bibliothèque
WORK_DIR = Path.home() / ".cache" / "comic-import" / "work"
# dumps SQLite de la Grand Comics Database (« AAAA-MM-JJ.db », le plus récent est utilisé)
GCD_DIR = _path("COMIC_IMPORT_GCD_DIR", Path.home() / "gcd")


def read_cv_key() -> str:
    value = os.environ.get("COMICVINE_API_KEY")
    if value:
        return value
    raise RuntimeError("clé Comic Vine introuvable (variable COMICVINE_API_KEY)")
