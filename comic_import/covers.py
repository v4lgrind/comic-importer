"""Pochettes pour l'écran d'association : 1re page du fichier, couverture Comic Vine du tome.

Les images Comic Vine viennent de /a/uploads/ (pas de l'API : hors quota) et sont gardées sur disque."""
import hashlib
import io
import subprocess
import zipfile
from pathlib import Path

import httpx
from PIL import Image

from .comicvine import USER_AGENT
from .config import SEVEN_ZIP
from .convert import IMAGE_RE

_MAX = (400, 600)   # assez pour l'écran de vérification, et léger en mémoire


def _shrink(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.thumbnail(_MAX)
    return img.convert("RGB")


def _first_page(path: Path) -> bytes:
    if path.suffix.lower() == ".pdf":
        return subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-png", "-scale-to", str(_MAX[1]), str(path)],
                              check=True, capture_output=True, timeout=60).stdout
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return z.read(min(n for n in z.namelist() if IMAGE_RE.search(n) and "__MACOSX" not in n))
    # .cbr, .cb7 et faux .cbz (RAR renommé) : 7zz
    listing = subprocess.run([str(SEVEN_ZIP), "l", "-slt", str(path)], check=True, capture_output=True,
                             text=True, timeout=60).stdout
    first = min(l[7:] for l in listing.splitlines()[1:] if l.startswith("Path = ") and IMAGE_RE.search(l))
    return subprocess.run([str(SEVEN_ZIP), "e", "-so", str(path), first], check=True, capture_output=True,
                          timeout=60).stdout


class CoverStore:
    def __init__(self, cache_dir: Path, client: httpx.Client | None = None):
        self.cache_dir = cache_dir
        self.client = client or httpx.Client(timeout=20, follow_redirects=True)
        self._files: dict[Path, Image.Image | None] = {}

    def file(self, path: Path) -> Image.Image | None:
        if path not in self._files:
            try:
                self._files[path] = _shrink(_first_page(path))
            except Exception:  # archive illisible, pas d'image… : pas de pochette, sans bloquer l'écran
                self._files[path] = None
        return self._files[path]

    def comicvine(self, url: str | None) -> Image.Image | None:
        if not url:
            return None
        cached = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".img")
        try:
            if not cached.exists():
                r = self.client.get(url, headers={"User-Agent": USER_AGENT})
                r.raise_for_status()
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(r.content)
            return _shrink(cached.read_bytes())
        except Exception:
            return None
