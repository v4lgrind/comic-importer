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
# lot en cours (séries, choix faits à la main, avancement) : survit à un redémarrage du conteneur
STATE_FILE = Path.home() / ".local" / "state" / "comic-import" / "state.pickle"
CV_CACHE = Path.home() / ".cache" / "comic-import" / "comicvine.json"
COVER_CACHE = Path.home() / ".cache" / "comic-import" / "covers"
# conversion d'un tome à la fois avant copie dans la bibliothèque
WORK_DIR = Path.home() / ".cache" / "comic-import" / "work"
# dumps SQLite de la Grand Comics Database (« AAAA-MM-JJ.db », le plus récent est utilisé)
GCD_DIR = _path("COMIC_IMPORT_GCD_DIR", Path.home() / "gcd")


# clé Comic Vine saisie dans l'interface (la variable COMICVINE_API_KEY reste prioritaire)
CV_KEY_FILE = Path.home() / ".config" / "comic-import" / "comicvine-key"


def read_cv_key(key_file: Path = CV_KEY_FILE) -> str:
    """Clé Comic Vine : variable d'environnement, sinon celle saisie dans l'interface ; "" si aucune."""
    if value := os.environ.get("COMICVINE_API_KEY", "").strip():
        return value
    try:
        return key_file.read_text().strip()
    except OSError:
        return ""


def save_cv_key(key_file: Path, key: str) -> None:
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.touch(mode=0o600)
    key_file.chmod(0o600)        # touch ne change pas les droits d'un fichier déjà là
    key_file.write_text(key.strip())
