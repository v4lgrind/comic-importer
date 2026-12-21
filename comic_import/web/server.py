"""Interface web de comic-import (réseau local / VPN uniquement, pas d'authentification).

Un seul utilisateur à la fois : l'état (dossier ouvert, séries, lot, tâche en cours) vit en mémoire.
Les tâches longues (analyse, préparation, import) tournent dans un thread ; les pages se rechargent
toutes seules tant qu'une tâche tourne. L'import continue si le navigateur est fermé."""
import dataclasses
import hashlib
import io
import mimetypes
import os
import pickle
import re
import shutil
import threading
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape
from starlette.concurrency import run_in_threadpool

from ..autoplan import Edition, edition_label, first_file_cover, gcd_edition, split_tagged
from ..batch import Batch
from ..comicvine import ComicVineError, ComicVineRateLimited, Issue
from ..config import CV_KEY_FILE, EXTENSIONS, JOURNAL, LIBRARY_DIR, SOURCES_DIR, WORK_DIR, save_cv_key
from ..covers import CoverStore
from ..grouping import Group, group_by_series, merge, normalize
from ..i18n import LANGUAGES, current, negotiate, plural_form, reset_lang, set_lang, tr, translate, trn, use_lang
from ..matching import associate
from ..naming import sanitize
from ..pipeline import Job, Result, gcd_jobs, jobs_from, result_text, run_batch
from ..servers import ScanResult, Scanner, scan_text, trigger_scans
from ..sources import find_sources

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")
mimetypes.add_type("font/woff2", ".woff2")   # l'image Python slim ne connaît pas ce type


def _fingerprint(path: Path) -> str:
    return hashlib.sha1(str(path).encode()).hexdigest()[:12]


def _file_cover_url(key: int, group: "Group", index: int) -> str:
    """L'empreinte du fichier rend l'adresse unique : le cache du navigateur ne peut pas montrer
    la pochette d'un autre fichier quand un nouveau lot réutilise les mêmes positions."""
    return f"/cover/file/{key}/{index}?f={_fingerprint(group.files[index])}"


TEMPLATES.env.globals["file_cover"] = _file_cover_url


def _letter(name: str) -> str:
    """Lettre de l'intercalaire : initiale sans accent ; chiffres et signes sous « # »."""
    first = normalize(name)[:1].upper()
    return first if first.isalpha() else "#"


def by_letter(items: list, name: Callable) -> list[tuple[str, list]]:
    """Range des éléments derrière leurs intercalaires, « # » d'abord puis A–Z (index de la long box)."""
    sections: dict[str, list] = {}
    for item in items:
        sections.setdefault(_letter(name(item)), []).append(item)
    return sorted(sections.items(), key=lambda kv: (kv[0] != "#", kv[0]))


STATUSES = ("imported", "skipped", "error")


def _add_vary(response: Response, *values: str) -> Response:
    """La page dépend de la langue (cookie, en-tête) : un cache ne doit pas servir la mauvaise version."""
    existing = [part.strip() for part in response.headers.get("vary", "").split(",") if part.strip()]
    for value in values:
        if value not in existing:
            existing.append(value)
    response.headers["Vary"] = ", ".join(existing)
    return response


def _safe_next(value: str) -> str:
    """Retour après bascule de langue : chemin du site uniquement (jamais //ailleurs ni \\)."""
    return value if re.fullmatch(r"/(?![/\\])[^\x00-\x1f]*", value) else "/"


@dataclass
class Settings:
    sources_root: Path
    cv: object | None                # None tant que la clé Comic Vine n'est pas saisie (page /setup)
    api_key: str
    cv_factory: Callable[[str], object] | None = None   # clé -> client Comic Vine
    key_file: Path = CV_KEY_FILE
    state_file: Path | None = None   # où garder le lot entre deux démarrages (None : en mémoire seulement)
    library: Path = LIBRARY_DIR
    workdir: Path = WORK_DIR
    journal: Path = JOURNAL
    runner: Callable = run_batch
    scanners: dict[str, Scanner] = field(default_factory=dict)
    sleep: Callable[[float], None] = time.sleep
    covers: CoverStore | None = None
    gcd: object | None = None        # Grand Comics Database locale (packs en VF), si le dump est présent
    background: bool = True          # False dans les tests : les tâches s'exécutent tout de suite


@dataclass
class Task:
    title: str
    total: int = 0
    done: int = 0
    log: deque = field(default_factory=lambda: deque(maxlen=400))
    finished: bool = False
    error: str | None = None
    lang: str = "fr"                 # langue de la requête qui a lancé la tâche

    @property
    def percent(self) -> int:
        return int(100 * self.done / self.total) if self.total else 0


class State:
    def __init__(self, settings: Settings):
        self.s = settings
        self.source: Path | None = None
        self.groups: list[Group] = []
        self.done_groups: list[Group] = []
        self.batch: Batch | None = None
        self.task: Task | None = None
        self.results: list[Result] = []
        self.scans: list[ScanResult] = []
        self.lang = "vo"                 # langue du dernier lot préparé : "vo" (Comic Vine) ou "vf" (GCD)
        self.job: str | None = None      # tâche en cours (« scan », « prepare », « import_all ») à reprendre au démarrage
        self.ui_lang = "fr"              # langue de l'interface, pour reprendre une tâche dans la bonne langue
        self._save_lock = threading.Lock()

    _SAVED = ("source", "groups", "done_groups", "batch", "task", "results", "scans", "lang", "job", "ui_lang")
    VERSION = 2   # à augmenter quand Batch, Group, Job, Result ou Task changent : l'ancien état sera ignoré

    def save(self) -> None:
        """Accessoire : un échec (disque plein, droits) est signalé dans les logs, jamais remonté."""
        path = self.s.state_file
        if path is None:
            return
        with self._save_lock:
            for _ in range(3):           # RuntimeError : lot modifié par l'autre thread pendant la copie
                try:
                    data = pickle.dumps({"v": self.VERSION, **{k: getattr(self, k) for k in self._SAVED}})
                    break
                except RuntimeError:
                    continue
                except Exception as e:   # objet impossible à copier : signalé, jamais bloquant
                    print(f"état non enregistré : {e}")
                    return
            else:
                print("état non enregistré : lot modifié pendant la copie")
                return
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                with tmp.open("wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())  # coupure de courant : jamais de fichier d'état tronqué
                os.replace(tmp, path)
            except OSError as e:
                print(f"état non enregistré : {e}")

    def load(self) -> None:
        path = self.s.state_file
        if path is None or not path.exists():
            return
        try:
            data = pickle.loads(path.read_bytes())   # fichier écrit par l'app elle-même, dans son dossier data
        except Exception as e:           # fichier abîmé : on repart d'un état vide
            print(f"état précédent illisible, ignoré : {e}")
            return
        if not isinstance(data, dict) or data.get("v") != self.VERSION:
            print("état d'une autre version, ignoré")
            return
        for k in self._SAVED:
            if k in data:
                setattr(self, k, data[k])
        if self.batch is not None:
            self.batch.cv, self.batch.sleep = self.s.cv, self.s.sleep
            self.batch.gcd = self.s.gcd if self.lang == "vf" else None

    def resume(self) -> None:
        """Relance la tâche coupée par un redémarrage ; l'import saute les tomes déjà traités."""
        if self.job is None or self.s.cv is None:    # sans clé : reprise après sa saisie (/setup)
            return
        with use_lang(self.task.lang if self.task else self.ui_lang):
            title = self.task.title if self.task else tr("task.resume")
            self.task = None
            self.run(title, getattr(self, self.job))
            self.task.log.appendleft(tr("resume.after_restart"))

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.finished

    def run(self, title: str, work: Callable[[Task], None]) -> None:
        if self.busy:
            raise HTTPException(409, tr("err.task_running"))
        task = self.task = Task(title, lang=self.ui_lang)
        self.job = work.__name__
        lang = task.lang
        self.save()

        def target():
            with use_lang(lang):     # une tâche de fond garde la langue de la requête qui l'a lancée
                try:
                    work(task)
                except Exception as e:  # la page affiche l'erreur au lieu de laisser la tâche « en cours »
                    task.error = str(e) or type(e).__name__
                finally:
                    task.finished = True
                    self.job = None
                    self.save()

        if self.s.background:
            threading.Thread(target=target, daemon=True).start()
        else:
            target()

    # --- tâches ---

    def scan(self, task: Task) -> None:
        task.log.append(tr("scan.analyzing", name=self.source.name))
        # la racine des téléchargements : ses seuls fichiers, les sous-dossiers sont des packs à part
        sources = find_sources([self.source], self.s.journal, recursive=self.source != self.s.sources_root.resolve())
        self.groups = group_by_series([f.path for f in sources if not f.imported])
        self.done_groups = group_by_series([f.path for f in sources if f.imported])
        task.log.append(f"{trn('scan.files', len(sources))}, {trn('scan.series_to_import', len(self.groups))}.")

    def prepare(self, task: Task) -> None:
        task.total = len(self.batch.groups)

        def step(done: int, total: int) -> None:
            task.done = done

        self.batch.prepare(log=task.log.append, step=step)

    def import_all(self, task: Task) -> None:
        jobs = self.batch.all_jobs()
        done = {r.job.src for r in self.results}     # reprise : tomes déjà traités avant le redémarrage
        task.total, task.done = len(jobs), len(self.results)

        def progress(i: int, total: int, r: Result) -> None:
            self.results.append(r)
            task.done = len(self.results)
            task.log.append(tr("import.log", status=tr(f"status.{r.status}"), name=r.job.src.name,
                               message=result_text(current(), r)))
            self.save()

        self.s.runner([j for j in jobs if j.src not in done], self.s.library, self.s.workdir, self.s.journal,
                      self.s.api_key, on_progress=progress, on_wait=task.log.append)
        if any(r.status == "imported" for r in self.results):
            self.scans = trigger_scans(self.s.scanners)
            task.log.extend(scan_text(current(), scan) for scan in self.scans)


def _volume_id(value: str) -> int:
    """« 52729 », « 4050-52729 » ou l'adresse Comic Vine complète de l'édition."""
    m = re.search(r"4050-(\d+)", value) or re.fullmatch(r"\s*(\d+)\s*", value)
    return int(m.group(1)) if m else 0


def _volume_ref(value: str) -> tuple[str, int]:
    """(« gcd », id) pour « gcd-123 » ; sinon une édition Comic Vine (voir _volume_id)."""
    m = re.fullmatch(r"\s*gcd-(\d+)\s*", value)
    return ("gcd", int(m.group(1))) if m else ("cv", _volume_id(value))


def _jpeg(img) -> Response:
    if img is None:
        raise HTTPException(404)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    return Response(buf.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


def _folders(root: Path) -> list[tuple[str, str | None, Path]]:
    """(valeur envoyée à /open, libellé, chemin) : les packs, plus « . » (libellé None) s'il y a des fichiers à la racine."""
    try:
        entries = [p for p in root.iterdir() if not p.name.startswith(".")]
    except OSError:
        return []
    dirs = sorted((p for p in entries if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    folders = [(p.name, p.name, p) for p in dirs]
    if any(p.is_file() and p.suffix.lower() in EXTENSIONS for p in entries):
        folders.insert(0, (".", None, root))
    return folders


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="comic-import", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    state = app.state.comic = State(settings)
    state.load()

    def page(request: Request, name: str, **ctx) -> HTMLResponse:
        lang = request.state.lang
        # textes du catalogue sûrs (apostrophes et guillemets gardés tels quels), valeurs insérées échappées
        def t(key: str, **kw) -> Markup:
            text = Markup(translate(lang, key))
            return text.format(**{k: escape(v) for k, v in kw.items()}) if kw else text

        def tn(key: str, n: int, **kw) -> Markup:
            return t(f"{key}.{plural_form(lang, n)}", n=n, **kw)

        return TEMPLATES.TemplateResponse(request, name, {
            "state": state, "lang": lang, "t": t, "tn": tn,
            "edition_label": lambda ed: edition_label(lang, ed),
            "result_text": lambda r: result_text(lang, r),
            "scan_text": lambda scan: scan_text(lang, scan),
            **ctx})

    def back(url: str) -> RedirectResponse:
        return RedirectResponse(url, status_code=303)

    @app.middleware("http")
    async def need_key(request: Request, call_next):
        lang = request.cookies.get("lang")
        if lang not in LANGUAGES:
            lang = negotiate(request.headers.get("accept-language"))
        request.state.lang = lang
        state.ui_lang = lang
        token = set_lang(lang)
        try:
            if settings.cv is None and not request.url.path.startswith(("/setup", "/static/", "/lang/")):
                return _add_vary(back("/setup"), "Cookie", "Accept-Language")
            if (request.method == "POST" and state.busy and request.url.path != "/setup"
                    and not request.url.path.startswith("/lang/")):
                # rien ne change pendant une tâche : l'état enregistré reste cohérent
                return _add_vary(back("/progress"), "Cookie", "Accept-Language")
            response = await call_next(request)
            if request.method == "POST":     # tout choix de l'utilisateur est gardé sur disque
                await run_in_threadpool(state.save)
            return _add_vary(response, "Cookie", "Accept-Language")
        finally:
            reset_lang(token)

    @app.post("/lang/{code}")
    def switch_language(request: Request, code: str, next: str = Form("/")):
        if code not in LANGUAGES:
            raise HTTPException(404)
        state.ui_lang = code
        response = back(_safe_next(next))
        response.set_cookie("lang", code, max_age=365 * 24 * 3600, path="/", samesite="lax",
                            httponly=True, secure=request.url.scheme == "https")
        return response

    @app.get("/setup", response_class=HTMLResponse)
    def setup(request: Request):
        return back("/") if settings.cv is not None else page(request, "setup.html", error=None)

    @app.post("/setup", response_class=HTMLResponse)
    def setup_save(request: Request, key: str = Form("")):
        if settings.cv is not None:      # clé déjà en place (variable d'environnement prioritaire)
            return back("/")
        key = key.strip()
        if not key:
            return page(request, "setup.html", error=tr("setup.blank_key"))
        cv = settings.cv_factory(key)
        try:
            cv.check_key()
        except ComicVineRateLimited:
            pass                     # quota atteint : la clé est donc reconnue
        except ComicVineError as e:
            return page(request, "setup.html", error=str(e))
        save_cv_key(settings.key_file, key)
        settings.cv, settings.api_key = cv, key
        if state.batch is not None:
            state.batch.cv = cv
        state.resume()
        return back("/")

    @app.get("/", response_class=HTMLResponse)
    def folders(request: Request):
        folders = [(value, tr("folders.root") if label is None else label,
                    time.strftime("%d/%m/%Y", time.localtime(p.stat().st_mtime)))
                   for value, label, p in _folders(settings.sources_root)]
        return page(request, "folders.html", folders=folders)

    @app.post("/open")
    def open_folder(folder: str = Form(...)):
        root = settings.sources_root.resolve()
        path = (root / folder).resolve()
        if path != root and path.parent != root or not path.is_dir():
            raise HTTPException(400, tr("err.unknown_folder"))
        state.source, state.batch, state.results, state.scans = path, None, [], []
        state.run(tr("task.scan"), state.scan)
        return back("/series")

    @app.get("/series", response_class=HTMLResponse)
    def series(request: Request):
        if state.source is None:
            return back("/")
        return page(request, "series.html", sections=by_letter(list(enumerate(state.groups)), lambda t: t[1].name))

    @app.post("/series")
    def series_action(action: str = Form(...), picked: list[int] = Form(default=[]), lang: str = Form("vo")):
        picked = sorted(n for n in picked if 0 <= n < len(state.groups))
        if action == "merge" and len(picked) >= 2:
            merged = merge([state.groups[n] for n in picked])
            state.groups = [g for n, g in enumerate(state.groups) if n not in picked]
            state.groups.insert(picked[0], merged)
            return back("/series")
        if action == "prepare" and picked:
            state.lang = "vf" if lang == "vf" and settings.gcd is not None else "vo"
            gcd = settings.gcd if state.lang == "vf" else None
            state.batch = Batch([state.groups[n] for n in picked], settings.cv, settings.sleep, gcd)
            state.run(tr("task.prepare_gcd" if gcd else "task.prepare_cv"), state.prepare)
            return back("/prepare")
        return back("/series")

    @app.get("/prepare", response_class=HTMLResponse)
    def prepare(request: Request):
        if state.batch is None:
            return back("/series")
        if not state.busy and state.task and not state.task.error:
            return back("/recap")
        return page(request, "task.html")

    @app.get("/recap", response_class=HTMLResponse)
    def recap(request: Request):
        if state.batch is None:
            return back("/series")
        b = state.batch
        def first_number(k: int) -> int | None:   # tome du 1er fichier, pour légender sa couverture Comic Vine
            job = next((j for j in b.jobs[k] if j.src == b.groups[k].files[0]), None)
            return job.number if job and job.issue_id else None

        rows = [(k, b.jobs[k][0].series if b.jobs[k] else b.groups[k].label,
                 b.editions.get(k) or Edition("none"), len(b.jobs[k]),
                 b.covers.get(k), first_number(k)) for k in sorted(b.jobs)]
        jobs = b.all_jobs()
        return page(request, "recap.html", rows=rows, sections=by_letter(rows, lambda r: r[1]), total=len(jobs), kept=sum(j.keep_info for j in jobs),
                    review=[(k, b.groups[k]) for k in b.pending_review()],
                    skipped=[(k, b.groups[k]) for k in sorted(b.skipped)])

    @app.post("/import")
    def start_import():
        if state.batch is None or not state.batch.all_jobs():
            return back("/recap")
        state.results = []
        state.run(tr("task.import"), state.import_all)
        return back("/progress")

    @app.get("/progress", response_class=HTMLResponse)
    def progress(request: Request):
        counts = {s: sum(r.status == s for r in state.results) for s in STATUSES}
        return page(request, "progress.html", counts=counts)

    # --- vérification à la main d'une série ---

    def group_of(key: int) -> Group:
        if state.batch is None or not 0 <= key < len(state.batch.groups):
            raise HTTPException(404, tr("err.unknown_series"))
        return state.batch.groups[key]

    def after_review() -> RedirectResponse:
        pending = state.batch.pending_review()
        return back(f"/review/{pending[0]}" if pending else "/recap")

    @app.get("/review/{key}", response_class=HTMLResponse)
    def review(request: Request, key: int, q: str | None = None):
        group = group_of(key)
        q = group.name if q is None else q
        volumes, gcd_volumes, error = [], [], None
        if q.strip():
            if state.batch.gcd is not None:
                gcd_volumes = state.batch.gcd.search_volumes(q)
            try:
                volumes = settings.cv.search_volumes(q)
            except ComicVineError as e:
                error = str(e)
        kept, rest = split_tagged(group.files, group.name)
        return page(request, "review.html", key=key, group=group, q=q, volumes=volumes, gcd_volumes=gcd_volumes,
                    error=error, kept=len(kept), rest=rest, pending=state.batch.pending_review())

    def assignments_for(group: Group, ref: str):
        _, rest = split_tagged(group.files, group.name)
        source, volume_id = _volume_ref(ref)
        db = settings.gcd if source == "gcd" else settings.cv
        if db is None:
            raise HTTPException(404, tr("err.gcd_missing"))
        vol, issues = None, []
        if volume_id:
            try:
                vol, issues = db.volume(volume_id), db.issues(volume_id)
            except LookupError:
                raise HTTPException(404, tr("err.gcd_unknown_series"))
        return vol, issues, associate(rest, issues)

    @app.get("/review/{key}/issues", response_class=HTMLResponse)
    def review_issues(request: Request, key: int, volume: str = "0"):
        group = group_of(key)
        try:
            vol, issues, assignments = assignments_for(group, volume)
        except ComicVineError as e:
            return page(request, "review.html", key=key, group=group, q=group.name, volumes=[], error=str(e),
                        kept=0, rest=[], pending=state.batch.pending_review())
        rows = [(n, group.files.index(a.src), a) for n, a in enumerate(assignments)]
        return page(request, "issues.html", key=key, group=group, vol=vol, issues=issues, rows=rows,
                    kept=len(group.files) - len(assignments), series=vol.name if vol else group.name)

    # --- un tome pris dans une autre série (ex. #0 Free Comic Book Day) : morceaux de l'écran des tomes ---

    @app.get("/review/{key}/find", response_class=HTMLResponse)
    def find_volumes(request: Request, key: int, q: str = ""):
        group_of(key)
        try:
            volumes = settings.cv.search_volumes(q) if q.strip() else []
        except ComicVineError as e:
            return page(request, "_find.html", error=str(e))
        return page(request, "_find.html", volumes=volumes)

    @app.get("/review/{key}/find/{volume_id}", response_class=HTMLResponse)
    def find_issues(request: Request, key: int, volume_id: int, name: str = ""):
        group_of(key)
        try:
            issues = settings.cv.issues(volume_id)
        except ComicVineError as e:
            return page(request, "_find.html", error=str(e))
        return page(request, "_find.html", issues=issues, volume_name=name)

    @app.post("/review/{key}/issues")
    async def review_validate(request: Request, key: int):
        group = group_of(key)
        form = await request.form()
        series = str(form.get("series", "")).strip()
        if not sanitize(series):
            raise HTTPException(400, tr("err.empty_series_name"))
        vol, issues, assignments = assignments_for(group, str(form.get("volume", "0")))
        by_id = {i.id: i for i in issues}
        elsewhere: list[Job] = []        # tomes liés à une autre série Comic Vine (ex. #0 Free Comic Book Day)
        for n, a in enumerate(assignments):
            if other := str(form.get(f"other_{n}", "")).strip():
                # numéro du fichier (modifiable) : un « #1 » d'une autre série n'écrase pas le T01 de celle-ci
                number = str(form.get(f"othernum_{n}", "")).strip()
                if not other.isdecimal() or number and not number.isdecimal():
                    raise HTTPException(400, tr("err.bad_linked_issue"))
                title = str(form.get(f"othername_{n}", "")).strip() or a.parsed.title
                elsewhere.append(Job(a.src, series, int(number) if number else None, title, int(other), elsewhere=True))
                a.issue = Issue(int(other), "", title, str(form.get(f"othercover_{n}", "")) or None)  # couverture du bilan
            elif vol:
                a.issue = by_id.get(_volume_id(str(form.get(f"issue_{n}", ""))))
            else:
                number = str(form.get(f"number_{n}", "")).strip()
                a.parsed = dataclasses.replace(a.parsed, number=int(number) if number.isdigit() else None)
        linked = {j.src for j in elsewhere}
        rest = [a for a in assignments if a.src not in linked]
        if vol and vol.source == "gcd":
            jobs, edition = gcd_jobs(rest, series, settings.gcd), gcd_edition(vol)
        elif vol:
            jobs, edition = jobs_from(rest, series), Edition("cv", vol.name, vol.start_year, vol.publisher,
                                                             from_tags=not vol.start_year)
        else:
            jobs, edition = jobs_from(rest, series), Edition("none")
        taken = Counter(j.number for j in jobs + elsewhere if j.number is not None)
        if clash := sorted({j.number for j in elsewhere if j.number is not None and taken[j.number] > 1}):
            raise HTTPException(400, tr("err.duplicate_number", number=f"T{clash[0]:02d}"))
        jobs = sorted(jobs + elsewhere, key=lambda j: group.files.index(j.src))
        state.batch.validate(key, series, jobs, edition, first_file_cover(group, assignments, vol))
        return after_review()

    @app.post("/review/{key}/skip")
    def review_skip(key: int):
        group_of(key)
        state.batch.skip(key)
        return after_review()

    # --- pochettes ---

    @app.get("/cover/file/{key}/{index}")
    def cover_file(key: int, index: int, f: str = ""):
        files = group_of(key).files
        if settings.covers is None or not 0 <= index < len(files) or f != _fingerprint(files[index]):
            raise HTTPException(404)   # page d'un ancien lot : pas la pochette d'un autre fichier
        return _jpeg(settings.covers.file(files[index]))

    @app.get("/cover/cv")
    def cover_cv(url: str):
        host = urlparse(url).hostname or ""
        if settings.covers is None or not (host == "comicvine.gamespot.com" or host.endswith(".comicvine.gamespot.com")):
            raise HTTPException(404)
        return _jpeg(settings.covers.comicvine(url))

    state.resume()
    return app


def main() -> None:
    import uvicorn

    from ..comicvine import ComicVine
    from ..config import COVER_CACHE, CV_CACHE, GCD_DIR, STATE_FILE, read_cv_key
    from ..gcd import GCD, latest_dump
    from ..servers import default_scanners

    key = read_cv_key()
    shutil.rmtree(WORK_DIR, ignore_errors=True)   # tome à moitié converti par un arrêt pendant l'import
    dump = latest_dump(GCD_DIR)
    def comicvine(k: str) -> ComicVine:
        return ComicVine(k, cache_file=CV_CACHE)

    settings = Settings(sources_root=SOURCES_DIR, cv=comicvine(key) if key else None, api_key=key,
                        cv_factory=comicvine, scanners=default_scanners(), state_file=STATE_FILE,
                        covers=CoverStore(COVER_CACHE), gcd=GCD(dump) if dump else None)
    uvicorn.run(create_app(settings), host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8095")))
