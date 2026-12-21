"""Captures d'écran de la page du projet et du README, sur un pack de démo entièrement fictif.

Aucun appel réseau : Comic Vine est simulé, les pochettes sont dessinées ici, l'import ne fait que patienter.
Lancer depuis la racine du dépôt (Chromium de Playwright requis : `playwright install chromium`) :

    uv run --no-project --with-editable '.[web]' --with playwright python docs/screenshots.py [CHROMIUM]

CHROMIUM : chemin d'un Chromium déjà présent, si sa version diffère de celle attendue par Playwright.

Les PNG sont écrits dans docs/assets/screens/.
"""
import io
import random
import shutil
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import uvicorn
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from comic_import.comicvine import Issue, Volume
from comic_import.covers import CoverStore
from comic_import.pipeline import Result
from comic_import.web.server import Settings, create_app

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "comic_import/web/static/fonts/ArchivoNarrow-700-latin.woff2"
OUT = ROOT / "docs/assets/screens"
PORT = 8197
PACK = "Indie Showcase Pack"

# (série, année, tomes, cas) — « auto » : une seule édition exacte ; « pick » : deux éditions homonymes,
# à choisir à la main ; « tagged » : fichiers déjà tagués depuis Comic Vine ; « none » : introuvable.
SERIES = [
    ("Ashfall", "2019", 6, "auto"), ("Brass Lanterns", "2021", 4, "auto"), ("Cinder & Crow", "2018", 5, "pick"),
    ("Deep Orbit", "2020", 3, "tagged"), ("Hollow Kings", "2017", 8, "auto"), ("Marrow Street", "2022", 4, "auto"),
    ("Night Ferry", "2016", 6, "pick"), ("Paper Wolves", "2023", 3, "auto"), ("Saltmarsh", "2015", 5, "auto"),
    ("Tin Saints", "2020", 4, "auto"), ("Vantage Point", "2019", 2, "none"), ("Wireframe", "2024", 3, "auto"),
]
PALETTES = [("#1d3557", "#e63946"), ("#2a9d8f", "#f4a261"), ("#3d405b", "#f2cc8f"), ("#0b090a", "#4cc9f0"),
            ("#6a040f", "#ffba08"), ("#283618", "#dda15e"), ("#14213d", "#fca311"), ("#5f0f40", "#9ad1d4"),
            ("#264653", "#e9c46a"), ("#3a0ca3", "#f72585"), ("#432818", "#99582a"), ("#212529", "#80ed99")]


def cover(series: str, number: int, variant: int = 0) -> Image.Image:
    """Pochette fictive : aplat, motif géométrique, titre et numéro (même dessin pour le fichier et « Comic Vine »)."""
    i = [s[0] for s in SERIES].index(series)
    bg, accent = PALETTES[(i + variant * 5) % len(PALETTES)]
    rnd = random.Random(f"{series}-{number}-{variant}")
    w, h = 400, 600
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    r = rnd.randint(120, 200)
    cx, cy = rnd.randint(80, 320), rnd.randint(260, 420)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent)
    for k in range(rnd.randint(2, 5)):   # bandes obliques façon trame
        x = rnd.randint(-200, 400)
        d.polygon([(x, h), (x + 60, h), (x + 260, 160), (x + 200, 160)], fill=bg if k % 2 else "#f8f8f4")
    size = 64
    while True:   # titre réduit jusqu'à tenir dans la largeur
        title = ImageFont.truetype(str(FONT), size)
        title.set_variation_by_axes([700])
        if title.getlength(series.upper()) <= w - 40:
            break
        size -= 4
    d.rectangle((0, 0, w, 120), fill="#f8f8f4")
    d.text((20, 60), series.upper(), font=title, fill=bg, anchor="lm")
    num = ImageFont.truetype(str(FONT), 96)
    num.set_variation_by_axes([700])
    d.text((w - 24, h - 20), f"#{number}", font=num, fill="#f8f8f4", anchor="rd", stroke_width=5, stroke_fill=bg)
    small = ImageFont.truetype(str(FONT), 22)
    d.rectangle((20, h - 62, 128, h - 26), outline="#f8f8f4", width=3)
    d.text((74, h - 44), "DEMO", font=small, fill="#f8f8f4", anchor="mm")
    return img


def cbz(path: Path, series: str, year: str, number: int, tagged_id: int | None = None) -> None:
    buf = io.BytesIO()
    cover(series, number).save(buf, "JPEG", quality=85)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("page000.jpg", buf.getvalue())
        if tagged_id:
            z.writestr("ComicInfo.xml", f"<ComicInfo><Series>{series}</Series><Number>{number}</Number>"
                       f"<Year>{year}</Year><Web>https://comicvine.gamespot.com/x/4000-{tagged_id}/</Web></ComicInfo>")


class DemoCV:
    """Comic Vine simulé : une édition par série, deux pour les cas « pick », aucune pour « none »."""
    def __init__(self):
        self.volumes: dict[str, list[Volume]] = {}
        vid = 1000
        for name, year, count, case in SERIES:
            editions = {"auto": [count], "tagged": [count], "pick": [count + 7, count + 2], "none": []}[case]
            self.volumes[name] = []
            for n in editions:
                vid += 1
                self.volumes[name].append(Volume(vid, name, year, "Demo Comics", n, self._url(vid, 1)))

    @staticmethod
    def _url(vid: int, n: int) -> str:
        return f"https://comicvine.gamespot.com/a/demo/{vid}-{n}.jpg"

    def search_volumes(self, q): return [v for name, vs in self.volumes.items() if q.lower() in name.lower() for v in vs]
    def volume(self, vid): return next(v for vs in self.volumes.values() for v in vs if v.id == vid)
    def volume_of_issue(self, issue_id): return self.volume(issue_id // 100)
    def issues(self, vid): return [Issue(vid * 100 + n, str(n), None, self._url(vid, n)) for n in range(1, self.volume(vid).count + 1)]


class DemoCovers(CoverStore):
    def __init__(self, cv: DemoCV, cache_dir: Path):
        super().__init__(cache_dir)
        self.cv = cv

    def comicvine(self, url):
        if not url:
            return None
        vid, n = map(int, url.rsplit("/", 1)[1].removesuffix(".jpg").split("-"))
        vol = self.cv.volume(vid)
        return cover(vol.name, n, variant=[v.id for v in self.cv.volumes[vol.name]].index(vid))


def build_downloads(root: Path, cv: DemoCV) -> None:
    pack = root / PACK
    pack.mkdir(parents=True)
    for name, year, count, case in SERIES:
        tagged = cv.volumes[name][0].id if case == "tagged" else None
        for n in range(1, count + 1):
            cbz(pack / f"{name} {n:03d} ({year}).cbz", name, year, n, tagged * 100 + n if tagged else None)
    for other in ("Space Opera Bundle", "Noir Weekly 2025"):
        (root / other).mkdir()
    cbz(root / "Ashfall Annual 001 (2020).cbz", "Ashfall", "2020", 1)


def slow_runner(jobs, library, workdir, journal, api_key, on_progress=None, on_wait=None):
    results = []
    for i, j in enumerate(jobs, 1):
        time.sleep(0.35)
        r = Result(j, "imported", "importé", library / f"{j.series}.cbz")
        results.append(r)
        on_progress(i, len(jobs), r)
    return results


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="comic-demo-"))
    cv = DemoCV()
    build_downloads(tmp / "downloads", cv)
    settings = Settings(sources_root=tmp / "downloads", cv=cv, api_key="demo", library=tmp / "library",
                        workdir=tmp / "work", journal=tmp / "journal.jsonl", runner=slow_runner, covers=DemoCovers(cv, tmp / "covers"))
    server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=PORT, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            sys.exit(f"le serveur de démo n'a pas démarré (port {PORT} déjà pris ?)")
        time.sleep(0.05)
    base = f"http://127.0.0.1:{PORT}"
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(**({"executable_path": sys.argv[1]} if len(sys.argv) > 1 else {}))
        pages = {scheme: browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                          color_scheme=scheme) for scheme in ("light", "dark")}
        ui = pages["light"]

        def shot(name: str, path: str) -> None:
            for scheme, pg in pages.items():
                pg.goto(base + path)
                pg.wait_for_load_state("networkidle")
                pg.screenshot(path=OUT / f"{name}-{scheme}.png")

        shot("folders", "/")
        ui.goto(base + "/")   # le parcours passe par les vrais boutons de l'interface
        ui.locator("form", has_text=PACK).get_by_role("button").click()
        ui.wait_for_url("**/series")
        shot("series", "/series")
        ui.check("#all")
        ui.click("button[value=prepare]")
        ui.wait_for_url("**/recap", timeout=60_000)   # la page de tâche se recharge seule jusqu'au récap
        shot("recap", "/recap")
        shot("review", f"/review/{[s[0] for s in SERIES].index('Cinder & Crow')}")   # séries rangées par nom
        ui.goto(base + "/recap")
        ui.locator("form[action='/import'] button").click()
        time.sleep(4)   # import à moitié : la barre de progression a avancé
        shot("progress", "/progress")
        browser.close()
    server.should_exit = True
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"captures dans {OUT}")


if __name__ == "__main__":
    main()
