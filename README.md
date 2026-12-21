<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img src="docs/assets/logo-light.svg" alt="ComicImporter" width="420">
  </picture>
</p>

<p align="center"><b>Your comic packs, filed like a long box.</b><br>
A small self-hosted web app that imports downloaded comic packs into a <a href="https://www.kavitareader.com/">Kavita</a> library.</p>

<p align="center">
  <a href="https://github.com/v4lgrind/comic-importer/actions/workflows/docker.yml"><img src="https://github.com/v4lgrind/comic-importer/actions/workflows/docker.yml/badge.svg" alt="Docker image build"></a>
  <a href="https://github.com/v4lgrind/comic-importer/pkgs/container/comic-importer"><img src="https://img.shields.io/badge/image-ghcr.io-141414?logo=docker&logoColor=white" alt="Image on GHCR"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-141414" alt="MIT license"></a>
  <a href="https://v4lgrind.github.io/comic-importer/"><img src="https://img.shields.io/badge/project%20page-v4lgrind.github.io-141414" alt="Project page"></a>
</p>

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/screens/series-dark.png"><img src="docs/assets/screens/series-light.png" alt="Series of a pack, filed behind A to Z dividers" width="240"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/screens/recap-dark.png"><img src="docs/assets/screens/recap-light.png" alt="Review page: your file's cover next to the matched cover" width="240"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/screens/review-dark.png"><img src="docs/assets/screens/review-light.png" alt="Picking an edition by comparing covers" width="240"></picture>
</p>

ComicImporter groups the files of a pack by series, finds the matching edition, converts everything to CBZ,
writes `ComicInfo.xml`, files each issue as `Series/Series - T01 - Title.cbz`, then asks Kavita to rescan.

Built for packs of hundreds of series (think "all of DC's New 52"), used from a phone over the local
network. The interface is available in English and French: it follows your browser language, and a
switch in the top bar changes it (kept in a cookie). Screenshots show a fictional demo pack.

## What it does

- **Groups a pack by series**: from existing `ComicInfo.xml`, then file names, then folder names.
  Handles reading-order prefixes (`0042-…`), relaunches (`Batman (2011)` vs `Batman (2016)`), double
  extensions and RAR archives disguised as `.cbz`.
- **Finds the edition automatically, only when it is sure**: one edition with the exact name (and year)
  that contains every issue number of the pack. Anything ambiguous is left for you to pick by hand.
- **Two metadata sources**:
  - English editions (VO): [Comic Vine](https://comicvine.gamespot.com/), tagged with
    [ComicTagger](https://github.com/comictagger/comictagger). Responses are cached for 14 days and
    issues that are already tagged cost no request at all.
  - French editions (VF: Urban Comics, Panini…): a local copy of the
    [Grand Comics Database](https://www.comics.org/) (see below). Title, ISBN, date, publisher,
    credits and the list of original US issues it reprints.
- **Always shows a review page before writing anything**: your file's cover next to the matched cover,
  per series, filed behind A–Z dividers.
- **Never touches your downloads**: sources are mounted read-only and copied, so you can keep seeding.
  An issue already in the library is skipped, never overwritten.
- **Long imports run in the background** (Comic Vine allows ~200 requests per hour): close the browser,
  come back later. Rate limits are waited out and retried.

## Run it with Docker

No need to clone or build: the image is published on GitHub (`ghcr.io/v4lgrind/comic-importer`).

```sh
mkdir comic-importer && cd comic-importer
curl -fsSLO https://raw.githubusercontent.com/v4lgrind/comic-importer/main/docker-compose.yml
curl -fsSL https://raw.githubusercontent.com/v4lgrind/comic-importer/main/.env.example -o .env
nano .env               # your folders, PUID/PGID; the Comic Vine key can be entered in the app instead
docker compose up -d
```

Open `http://<server>:8095`. To update: `docker compose pull && docker compose up -d`.

> **There is no login.** Keep it on your LAN or behind a VPN and never expose it to the Internet.
> By default it only listens on `127.0.0.1`; set `BIND` in `.env` (e.g. `192.168.1.10:8095`).

### Settings

| Variable | Required | Meaning |
|---|---|---|
| `COMICVINE_API_KEY` | no | [Comic Vine API key](https://comicvine.gamespot.com/api/) (free account). Empty: the web UI asks for it once and keeps it in `data/.config/comic-import/comicvine-key` (delete that file to enter another one) |
| `SOURCES_DIR` | yes | Host folder of your downloads: one sub-folder per pack, loose files at its root (mounted read-only) |
| `LIBRARY_DIR` | yes | Host folder of the Kavita comics library |
| `KAVITA_URL`, `KAVITA_API_KEY`, `KAVITA_LIBRARY_ID` | no | Rescan this Kavita library after each import |
| `PUID`, `PGID` | no | User and group the app runs as, owner of the library (`id -u` / `id -g`, default `1000`) |
| `BIND` | no | Address and port of the web UI (default `127.0.0.1:8095`) |

As in linuxserver images, the container starts as root, gives `./data` to `PUID:PGID`, then runs the app as
that user (without supplementary groups). That user needs write access to the library. `./data` holds
the import journal, the caches and the Grand Comics Database dump.

### French editions: the Grand Comics Database

Comic Vine barely knows French editions. For those, download the Grand Comics Database SQLite dump
(free account on [comics.org](https://www.comics.org/), *Download* page) and put it in `data/gcd/`,
keeping its dated name (`2026-11-15.db`). The newest dump is used; replace it about once a month.
Then choose **VF** as the pack language on the series page.

The dump has no cover images, so the review page compares titles, years and issue counts instead.

## How an import goes

1. **Folders**: pick a pack folder, or “Files at the root” for the loose files.
2. **Series**: tick the series to import; merge lines that belong to the same series; choose the pack
   language (VO / VF).
3. **Find matches**: editions are matched in the background.
4. **Review before importing**: every series with its covers; the ones that need you are flagged.
   For those, search an edition, paste a Comic Vine address, import without metadata, or skip.
5. **Import**: issues are converted, tagged, filed, and Kavita rescans.

Everything survives a restart of the container: the pack, your choices and the progress are kept in
`data/.local/state/comic-import/state.pickle`. An import or a search cut by a restart starts again on its own;
issues already handled are not redone. Delete that file to start from a clean slate.

## Development

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[web,dev]'
.venv/bin/pytest                       # the one test that calls Comic Vine runs with: -m network
COMICVINE_API_KEY=… .venv/bin/comic-import-web    # reads /sources, writes /library
docker build -t ghcr.io/v4lgrind/comic-importer:latest .   # the image used by docker-compose.yml, built locally
```

Pull requests, pushes to `main` and `v1.2.3` tags run the tests inside the image (GitHub Actions,
`.github/workflows/docker.yml`). Merging to `main` publishes `latest`; pushing a tag `v1.2.3` publishes `1.2.3`
and `1.2` (keep `version` in `pyproject.toml` in step). When `Batch`, `Group`, `Job`, `Result` or `Task` change,
bump `State.VERSION` in `web/server.py`: the state saved by the previous image is then ignored instead of misread.

Tests that build `.cb7` archives need `7zz` on the `PATH` (or in `.tools/7zz`). Tagging from Comic Vine
needs `comictagger` on the `PATH`; the Docker image has both.

Code layout (`comic_import/`): `grouping` (series detection), `parsing` (file names), `autoplan`
(automatic matching), `comicvine` and `gcd` (metadata sources), `pipeline` (convert, tag, file),
`web/` (FastAPI + Jinja templates). The visual design is described in [`DESIGN.md`](DESIGN.md).

The project page is `docs/index.html`, published by `.github/workflows/pages.yml`. To refresh the screenshots
(fictional pack, simulated Comic Vine, no network):
`uv run --no-project --with-editable '.[web]' --with playwright python docs/screenshots.py`.

## Credits

ComicImporter stands on the work of these projects. Thank you to their authors and contributors.

**Metadata sources**

- [Comic Vine](https://comicvine.gamespot.com/) — comic metadata and covers, through its
  [API](https://comicvine.gamespot.com/api/) (free key, subject to its terms of use).
- [Grand Comics Database](https://www.comics.org/) — volunteer-built database used for French
  editions. Its data is licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); every file tagged from it says so in
  `ComicInfo.xml` (`Notes`) and links back to the GCD issue page (`Web`).

**Tools in the Docker image**

- [ComicTagger](https://github.com/comictagger/comictagger) (Apache-2.0) — writes `ComicInfo.xml` from Comic Vine.
- [7-Zip](https://www.7-zip.org/) (`7zz`, LGPL-2.1 with the unRAR restriction) — opens RAR and 7z archives.
- [Poppler](https://poppler.freedesktop.org/) (`pdftoppm`, GPL) — renders the first page of PDF comics.

**Libraries**

- [FastAPI](https://fastapi.tiangolo.com/) (MIT), [Uvicorn](https://www.uvicorn.org/) (BSD-3-Clause),
  [Jinja](https://jinja.palletsprojects.com/) (BSD-3-Clause),
  [python-multipart](https://github.com/Kludex/python-multipart) (Apache-2.0) — web app.
- [HTTPX](https://www.python-httpx.org/) (BSD-3-Clause) — Comic Vine and Kavita API calls.
- [Pillow](https://python-pillow.github.io/) (MIT-CMU) — cover thumbnails.
- [pytest](https://pytest.org/) (MIT) and [img2pdf](https://gitlab.mister-muffin.de/josch/img2pdf) (LGPL-3.0) — tests only.

**Fonts** (SIL Open Font License 1.1, see `comic_import/web/static/fonts/LICENSE.txt`)

- [Archivo and Archivo Narrow](https://github.com/Omnibus-Type/Archivo) — Omnibus-Type.
- [Permanent Marker](https://fonts.google.com/specimen/Permanent+Marker) — Font Diner.

**Made for**

- [Kavita](https://www.kavitareader.com/) (GPL-3.0), the reading server ComicImporter feeds and rescans.
- The interface design was worked out with the [Impeccable](https://impeccable.style/) design plugin
  (its settings are in `.impeccable/`).

## License

[MIT](LICENSE). The bundled fonts keep their own license (SIL Open Font License 1.1).
