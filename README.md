# ComicImporter

A small self-hosted web app that imports downloaded comic packs into a [Kavita](https://www.kavitareader.com/)
library: it groups the files of a pack by series, finds the matching edition, converts everything to CBZ,
writes `ComicInfo.xml`, files each issue as `Series/Series - T01 - Title.cbz`, then asks Kavita to rescan.

Built for packs of hundreds of series (think "all of DC's New 52"), used from a phone over the local
network. The interface is in French.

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

```sh
git clone https://github.com/v4lgrind/ComicImporter.git
cd ComicImporter
cp .env.example .env    # then fill it in
docker compose up -d --build
```

Open `http://<server>:8095`.

> **There is no login.** Keep it on your LAN or behind a VPN and never expose it to the Internet.
> By default it only listens on `127.0.0.1`; set `BIND` in `.env` (e.g. `192.168.1.10:8095`).

### Settings

| Variable | Required | Meaning |
|---|---|---|
| `COMICVINE_API_KEY` | yes | [Comic Vine API key](https://comicvine.gamespot.com/api/) (free account) |
| `SOURCES_DIR` | yes | Host folder of your downloads, one sub-folder per pack (mounted read-only) |
| `LIBRARY_DIR` | yes | Host folder of the Kavita comics library |
| `KAVITA_URL`, `KAVITA_API_KEY`, `KAVITA_LIBRARY_ID` | no | Rescan this Kavita library after each import |
| `BIND` | no | Address and port of the web UI (default `127.0.0.1:8095`) |

The container runs as uid/gid `1000`: it needs write access to the library and to `./data`, which holds
the import journal, the caches and the Grand Comics Database dump.

### French editions: the Grand Comics Database

Comic Vine barely knows French editions. For those, download the Grand Comics Database SQLite dump
(free account on [comics.org](https://www.comics.org/), *Download* page) and put it in `data/gcd/`,
keeping its dated name (`2026-11-15.db`). The newest dump is used; replace it about once a month.
Then choose **VF** as the pack language on the series page.

The dump has no cover images, so the review page compares titles, years and issue counts instead.

## How an import goes

1. **Dossiers**: pick a pack folder.
2. **Séries**: tick the series to import; merge lines that belong to the same series; choose the pack
   language (VO / VF).
3. **Chercher les correspondances**: editions are matched in the background.
4. **Vérifier avant l'import**: every series with its covers; the ones that need you are flagged.
   For those, search an edition, paste a Comic Vine address, import without metadata, or skip.
5. **Importer**: issues are converted, tagged, filed, and Kavita rescans.

## Development

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[web,dev]'
.venv/bin/pytest                       # the one test that calls Comic Vine runs with: -m network
COMICVINE_API_KEY=… COMIC_IMPORT_SOURCES=… COMIC_IMPORT_LIBRARY=… .venv/bin/comic-import-web
```

Tests that build `.cb7` archives need `7zz` on the `PATH` (or in `.tools/7zz`). Tagging from Comic Vine
needs `comictagger` on the `PATH`; the Docker image has both.

Code layout (`comic_import/`): `grouping` (series detection), `parsing` (file names), `autoplan`
(automatic matching), `comicvine` and `gcd` (metadata sources), `pipeline` (convert, tag, file),
`web/` (FastAPI + Jinja templates). The visual design is described in [`DESIGN.md`](DESIGN.md).

## License

[MIT](LICENSE). The bundled fonts (Archivo, Archivo Narrow, Permanent Marker) are under the
SIL Open Font License, see `comic_import/web/static/fonts/LICENSE.txt`.
