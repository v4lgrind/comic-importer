from pathlib import Path

from fastapi.testclient import TestClient

from comic_import.comicvine import Issue, Volume
from comic_import.pipeline import Result
from comic_import.servers import ScanResult
from comic_import.web.server import Settings, Task, create_app


class CV:
    VOLUMES = {"Batman": [Volume(6, "Batman", "2011", "DC Comics", 52)],
               "Aquaman": [Volume(7, "Aquaman", "2011", "DC Comics", 52), Volume(8, "Aquaman", "2011", "DC Comics", 3)]}
    def search_volumes(self, q): return self.VOLUMES.get(q, [])
    def issues(self, vid): return [Issue(vid * 100 + n, str(n), None, f"https://comicvine.gamespot.com/a/{vid}-{n}.jpg") for n in (1, 2)]
    def volume(self, vid): return next(v for vs in self.VOLUMES.values() for v in vs if v.id == vid)


def make(tmp_path, names=("Batman 001 (2011).cbr", "Batman 002 (2011).cbr", "Aquaman 001 (2011).cbr")):
    root = tmp_path / "downloads"; pack = root / "DC New 52"; pack.mkdir(parents=True)
    (root / "Autre").mkdir()
    for n in names: (pack / n).write_bytes(b"z")
    seen, scans = {}, []
    def runner(jobs, library, workdir, journal, api_key, on_progress=None, on_wait=None):
        seen["jobs"] = jobs
        results = [Result(j, "imported", "importé", library / f"{j.series}.cbz", "pipeline.imported") for j in jobs]
        for i, r in enumerate(results, 1): on_progress(i, len(results), r)
        return results
    settings = Settings(sources_root=root, cv=CV(), api_key="KEY", library=tmp_path / "lib", workdir=tmp_path / "w",
                        journal=tmp_path / "j.jsonl", runner=runner, scanners={"Kavita": lambda: scans.append(1)},
                        background=False)
    return TestClient(create_app(settings)), seen, scans


def test_full_web_flow(tmp_path):
    client, seen, scans = make(tmp_path)
    home = client.get("/").text
    assert "DC New 52" in home and "Autre" in home
    r = client.post("/open", data={"folder": "DC New 52"})
    assert r.status_code == 200 and "2 séries à importer" in r.text            # redirection suivie vers /series
    assert "Aquaman (2011)" in r.text and "Batman (2011)" in r.text
    r = client.post("/series", data={"action": "prepare", "picked": ["0", "1"]})
    # Aquaman : 2 éditions homonymes de 2011 → à vérifier ; Batman : automatique
    assert "Vérifier avant l'import" in r.text and "Batman (2011)" in r.text and "à choisir à la main" in r.text
    assert "/cover/file/1/0?f=" in r.text and "/cover/cv?url=" in r.text and "6-1.jpg" in r.text   # pochettes de Batman
    r = client.post("/import")
    assert "1 importé" in r.text or "2 importé" in r.text
    assert [j.issue_id for j in seen["jobs"]] == [601, 602] and scans == [1]


def test_merge_then_prepare(tmp_path):
    client, seen, _ = make(tmp_path, names=("Batman 001 (2011).cbr", "Batman Eternal 002 (2014).cbr"))
    client.post("/open", data={"folder": "DC New 52"})
    r = client.post("/series", data={"action": "merge", "picked": ["0", "1"]})
    assert "1 série à importer" in r.text
    client.post("/series", data={"action": "prepare", "picked": ["0"]})
    client.post("/import")
    assert sorted(j.src.name for j in seen["jobs"]) == ["Batman 001 (2011).cbr", "Batman Eternal 002 (2014).cbr"]


def test_cannot_open_folder_outside_downloads(tmp_path):
    client, _, _ = make(tmp_path)
    assert client.post("/open", data={"folder": "../.."}).status_code == 400
    assert client.post("/open", data={"folder": "absent"}).status_code == 400


def test_files_at_root_of_downloads(tmp_path):
    client, _, _ = make(tmp_path)
    assert "Fichiers à la racine" not in client.get("/").text   # aucun fichier à la racine : pas d'entrée
    (tmp_path / "downloads" / "Hellboy 001 (1994).cbz").write_bytes(b"z")
    assert "Fichiers à la racine" in client.get("/").text
    r = client.post("/open", data={"folder": "."})
    # seuls les fichiers de la racine : les packs des sous-dossiers restent à part
    assert "1 série à importer" in r.text and "Hellboy" in r.text and "Batman" not in r.text


def test_task_error_is_shown(tmp_path):
    client, _, _ = make(tmp_path)
    client.app.state.comic.s.runner = lambda *a, **k: (_ for _ in ()).throw(OSError(30, "Read-only file system"))
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["1"]})
    r = client.post("/import")
    assert "Read-only file system" in r.text


def _ready_for_review(tmp_path, **kw):
    client, seen, scans = make(tmp_path, **kw)
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["0", "1"]})     # 0 = Aquaman (à choisir), 1 = Batman
    return client, seen


def test_choose_edition_and_issues_by_hand(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    r = client.get("/review/0")
    assert r.text.count("/review/0/issues?volume=") == 3      # 2 éditions + « sans Comic Vine »
    r = client.get("/review/0", params={"q": "Batman"})
    assert "Batman" in r.text
    r = client.get("/review/0/issues", params={"volume": "7"})
    assert "n°1" in r.text and "n°2" in r.text and "Valider cette série" in r.text
    r = client.post("/review/0/issues", data={"volume": "7", "series": "Aquaman", "issue_0": "702"})
    assert "Vérifier avant l'import" in r.text and "à choisir à la main" not in r.text   # plus rien à choisir
    assert "Aquaman (2011)" in r.text
    client.post("/import")
    assert [(j.series, j.issue_id) for j in seen["jobs"]] == [("Aquaman", 702), ("Batman", 601), ("Batman", 602)]


def test_edition_pasted_from_comicvine_address(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    r = client.get("/review/0/issues", params={"volume": "https://comicvine.gamespot.com/aquaman/4050-8/"})
    assert "Aquaman" in r.text and 'value="4050-8"' in r.text


def test_import_without_comicvine_with_typed_numbers(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    r = client.get("/review/0/issues", params={"volume": "0"})
    assert 'name="number_0"' in r.text
    client.post("/review/0/issues", data={"volume": "0", "series": "Aquaman", "number_0": "5"})
    client.post("/import")
    assert ("Aquaman", 5, None) in [(j.series, j.number, j.issue_id) for j in seen["jobs"]]


def test_skip_a_series(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    r = client.post("/review/0/skip")
    assert "Pas importée" in r.text and "à choisir à la main" not in r.text
    client.post("/import")
    assert {j.series for j in seen["jobs"]} == {"Batman"}


def test_covers_are_served_and_limited_to_comicvine(tmp_path):
    from PIL import Image
    class Covers:
        def file(self, p): return Image.new("RGB", (20, 30))
        def comicvine(self, url): return Image.new("RGB", (20, 30))
    client, _ = _ready_for_review(tmp_path)
    client.app.state.comic.s.covers = Covers()
    import re
    url = re.search(r'src="(/cover/file/0/0\?f=[0-9a-f]+)"', client.get("/review/0").text).group(1)
    assert client.get(url).headers["content-type"] == "image/jpeg"
    assert client.get("/cover/file/0/0").status_code == 404                           # sans empreinte
    assert client.get("/cover/file/0/0?f=000000000000").status_code == 404            # empreinte d'un autre fichier
    assert client.get("/cover/file/0/9").status_code == 404
    assert client.get("/cover/cv", params={"url": "https://comicvine.gamespot.com/a/uploads/x.jpg"}).status_code == 200
    assert client.get("/cover/cv", params={"url": "https://evil.example/x.jpg"}).status_code == 404


def test_recap_compares_the_first_file_with_its_own_issue(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    r = client.get("/recap")
    assert "6-1.jpg" in r.text and "Comic Vine<br>T01" in r.text                     # Batman 001 ↔ n°1
    # on change le tome du 2e fichier seulement : la comparaison du 1er ne bouge pas
    client.post("/review/1/issues", data={"volume": "6", "series": "Batman", "issue_0": "601", "issue_1": "601"})
    r = client.get("/recap")
    assert "6-1.jpg" in r.text and "Comic Vine<br>T01" in r.text
    # on change le tome du 1er fichier : sa couverture et sa légende suivent
    client.post("/review/1/issues", data={"volume": "6", "series": "Batman", "issue_0": "602", "issue_1": "601"})
    r = client.get("/recap")
    assert "6-2.jpg" in r.text and "Comic Vine<br>T02" in r.text


def test_series_are_filed_behind_letter_dividers(tmp_path):
    client, _, _ = make(tmp_path, names=("Batman 001 (2011).cbr", "Aquaman 001 (2011).cbr", "52 001 (2011).cbr"))
    r = client.post("/open", data={"folder": "DC New 52"})
    tabs = __import__("re").findall(r'class="tab[^"]*" href="#(l-[^"]+)"', r.text)
    assert tabs == ["l-num", "l-A", "l-B"]                                  # « # » d'abord, puis A–Z
    assert 'id="l-A"' in r.text and r.text.index("Aquaman") < r.text.index("Batman")


def test_fonts_are_served_locally(tmp_path):
    client, _, _ = make(tmp_path)
    assert "Permanent Marker" in client.get("/static/fonts/fonts.css").text
    assert client.get("/static/fonts/PermanentMarker-400-latin.woff2").status_code == 200


def test_vf_pack_uses_the_gcd_and_writes_its_comicinfo(tmp_path, gcd_db):
    from comic_import.gcd import GCD
    client, seen, _ = make(tmp_path, names=("Batman Metal 1.cbz", "Batman Metal 2.cbz", "No Justice.cbz"))
    client.app.state.comic.s.gcd = GCD(gcd_db)
    client.post("/open", data={"folder": "DC New 52"})
    assert "Langue du pack" in client.get("/series").text
    r = client.post("/series", data={"action": "prepare", "picked": ["0", "1"], "lang": "vf"})
    # Batman Metal : automatique (GCD) ; No Justice : « Justice League - No Justice » finit par le nom, mais sans numéro
    # de tome dans le fichier il faut le choisir à la main
    assert "Batman Metal (2018, Urban Comics) · GCD" in r.text and ">GCD<" in r.text
    r = client.get("/review/1", params={"q": "No Justice"})
    assert "Éditions françaises" in r.text and "/review/1/issues?volume=gcd-4" in r.text
    r = client.get("/review/1/issues", params={"volume": "gcd-4"})
    assert 'value="gcd-4"' in r.text and "pas de couverture" in r.text
    client.post("/review/1/issues", data={"volume": "gcd-4", "series": "No Justice", "issue_0": "401"})
    client.post("/import")
    infos = {j.src.name: dict(j.info) for j in seen["jobs"]}
    assert infos["Batman Metal 1.cbz"]["Title"] == "La Forge" and infos["No Justice.cbz"]["Web"].endswith("/issue/401/")


def test_vo_pack_never_touches_the_gcd(tmp_path, gcd_db):
    from comic_import.gcd import GCD
    client, _ = _ready_for_review(tmp_path)
    client.app.state.comic.s.gcd = GCD(gcd_db)
    assert "Éditions françaises" not in client.get("/review/0").text


class CheckedCV(CV):
    def __init__(self, key): self.key = key
    def check_key(self):
        from comic_import.comicvine import ComicVineError
        from comic_import.comicvine import ComicVineRateLimited
        from comic_import.i18n import tr
        if self.key == "BUSY": raise ComicVineRateLimited(tr("cv.rate_limited"))
        if self.key != "GOOD": raise ComicVineError(tr("cv.key_refused"))


def test_without_key_every_page_asks_for_it_then_works(tmp_path):
    client, _, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.cv, s.api_key, s.cv_factory, s.key_file = None, "", CheckedCV, tmp_path / "conf" / "key"
    r = client.get("/")
    assert r.url.path == "/setup" and "comicvine.gamespot.com/api" in r.text
    assert client.get("/static/fonts/fonts.css").status_code == 200
    assert client.post("/open", data={"folder": "DC New 52"}).url.path == "/setup"
    r = client.post("/setup", data={"key": "BAD"})
    assert "refusée" in r.text and not s.key_file.exists() and s.cv is None
    r = client.post("/setup", data={"key": " GOOD "})
    assert r.url.path == "/" and "DC New 52" in r.text
    assert s.key_file.read_text() == "GOOD" and s.api_key == "GOOD" and s.cv.key == "GOOD"
    assert client.get("/setup").url.path == "/"          # clé en place : plus de page de réglage
    client.post("/setup", data={"key": "OTHER"})
    assert s.api_key == "GOOD" and s.key_file.read_text() == "GOOD"   # ni remplacée ni réécrite


def test_setup_rejects_blank_key_and_accepts_a_rate_limited_one(tmp_path):
    client, _, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.cv, s.api_key, s.cv_factory, s.key_file = None, "", CheckedCV, tmp_path / "key"
    assert "Colle ta clé" in client.post("/setup", data={"key": "   "}).text
    client.post("/setup", data={"key": "BUSY"})          # quota atteint = clé reconnue par Comic Vine
    assert s.key_file.read_text() == "BUSY" and s.api_key == "BUSY"


def _restart(client):
    """Nouveau serveur, mêmes réglages : comme un redémarrage du conteneur."""
    return TestClient(create_app(client.app.state.comic.s))


def test_choices_survive_a_restart(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    client.app.state.comic.s.state_file = tmp_path / "state.pickle"
    client.post("/review/0/issues", data={"volume": "7", "series": "Aquaman", "issue_0": "702"})
    client = _restart(client)
    r = client.get("/recap")
    assert "à choisir à la main" not in r.text and "Aquaman (2011)" in r.text
    client.post("/import")
    assert [(j.series, j.issue_id) for j in seen["jobs"]] == [("Aquaman", 702), ("Batman", 601), ("Batman", 602)]


def test_interrupted_import_resumes_on_startup_without_redoing_files(tmp_path):
    client, seen, scans = make(tmp_path)
    s = client.app.state.comic.s
    s.state_file = tmp_path / "state.pickle"
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["1"]})          # Batman, 2 tomes
    state = client.app.state.comic
    first = state.batch.all_jobs()[0]
    # serveur arrêté pendant l'import, après le 1er tome
    state.task, state.job = Task("Import dans la bibliothèque"), "import_all"
    state.results = [Result(first, "imported", "importé", tmp_path / "lib" / "a.cbz")]
    state.save()
    r = _restart(client).get("/progress")
    assert [j.src for j in seen["jobs"]] == [state.batch.all_jobs()[1].src]     # le 1er n'est pas refait
    assert "Import terminé" in r.text and "2 importés" in r.text and scans == [1]


def test_interrupted_preparation_restarts_without_duplicates(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    s = client.app.state.comic.s
    s.state_file = tmp_path / "state.pickle"
    state = client.app.state.comic
    state.task, state.job = Task("Recherche des correspondances Comic Vine"), "prepare"
    state.save()
    client = _restart(client)
    assert client.app.state.comic.batch.pending_review() == [0]
    assert "1 série à choisir à la main" in client.get("/recap").text


def test_waits_for_the_key_before_resuming(tmp_path):
    client, seen, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.state_file, s.key_file, s.cv_factory = tmp_path / "state.pickle", tmp_path / "key", lambda k: CheckedCV(k)
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["1"]})
    state = client.app.state.comic
    state.task, state.job = Task("Import dans la bibliothèque"), "import_all"
    state.save()
    s.cv = None
    client = _restart(client)
    assert "jobs" not in seen                                  # pas de reprise sans clé
    client.post("/setup", data={"key": "GOOD"})
    assert len(seen["jobs"]) == 2


def test_unreadable_state_is_ignored(tmp_path):
    client, _, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.state_file = tmp_path / "state.pickle"
    s.state_file.write_bytes(b"not a pickle")
    assert "DC New 52" in _restart(client).get("/").text


def test_actions_are_refused_while_a_task_runs(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    state = client.app.state.comic
    batch = state.batch
    state.task = Task("Import dans la bibliothèque")                 # tâche en cours
    for url, data in [("/open", {"folder": "DC New 52"}), ("/series", {"action": "prepare", "picked": ["0"]}),
                      ("/review/0/skip", {}), ("/import", {})]:
        assert client.post(url, data=data).url.path == "/progress"
    assert state.batch is batch and not batch.skipped and "jobs" not in seen


def test_state_file_errors_never_block_the_app(tmp_path):
    client, seen, _ = make(tmp_path)
    (tmp_path / "ro").write_text("")                                 # un fichier à la place du dossier : écriture impossible
    client.app.state.comic.s.state_file = tmp_path / "ro" / "state.pickle"
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["1"]})
    assert "Import terminé" in client.post("/import").text and len(seen["jobs"]) == 2


def test_state_from_another_version_is_ignored(tmp_path):
    import pickle
    client, _, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.state_file = tmp_path / "state.pickle"
    s.state_file.write_bytes(pickle.dumps({"v": 0, "job": "import_all", "lang": "vf"}))
    state = _restart(client).app.state.comic
    assert state.job is None and state.lang == "vo" and state.task is None


def test_find_an_issue_in_another_series_without_leaving_the_page(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    assert "Chercher ce tome ailleurs" in client.get("/review/0/issues", params={"volume": "7"}).text
    r = client.get("/review/0/find", params={"q": "Batman"})              # morceau de page : éditions
    assert 'data-volume="6"' in r.text and "<html" not in r.text
    r = client.get("/review/0/find/6", params={"name": "Batman"})        # morceau de page : tomes
    assert 'data-issue="601"' in r.text and 'data-name="Batman n°1"' in r.text and "6-1.jpg" in r.text
    assert "Aucune édition" in client.get("/review/0/find", params={"q": "Inconnu"}).text


def test_comicvine_error_is_shown_in_the_search_box(tmp_path):
    from comic_import.comicvine import ComicVineError
    client, _ = _ready_for_review(tmp_path)
    def down(*a): raise ComicVineError("Comic Vine injoignable")
    client.app.state.comic.s.cv.search_volumes = down
    client.app.state.comic.s.cv.issues = down
    assert "Comic Vine injoignable" in client.get("/review/0/find", params={"q": "x"}).text
    assert "Comic Vine injoignable" in client.get("/review/0/find/6").text


def test_issue_linked_elsewhere_keeps_the_file_number_and_takes_the_other_metadata(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    r = client.post("/review/0/issues", data={"volume": "7", "series": "Aquaman", "issue_0": "702",
                                              "other_0": "601", "othername_0": "Free Comic Book Day", "othernum_0": "0",
                                              "othercover_0": "https://comicvine.gamespot.com/a/6-1.jpg"})
    assert "Vérifier avant l'import" in r.text and "6-1.jpg" in r.text        # couverture du tome lié dans le bilan
    client.post("/import")
    aquaman = [j for j in seen["jobs"] if j.series == "Aquaman"]
    assert [(j.number, j.issue_id, j.title) for j in aquaman] == [(0, 601, "Free Comic Book Day")]


def test_issue_linked_elsewhere_also_works_without_an_edition_and_with_no_number(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    client.post("/review/0/issues", data={"volume": "0", "series": "Aquaman", "number_0": "5",
                                          "other_0": "601", "othername_0": "", "othernum_0": ""})
    client.post("/import")
    job = next(j for j in seen["jobs"] if j.series == "Aquaman")
    assert (job.number, job.issue_id) == (None, 601)


def test_invalid_linked_issue_is_refused(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    r = client.post("/review/0/issues", data={"volume": "7", "series": "Aquaman", "other_0": "abc"})
    assert r.status_code == 400


def test_linked_issue_mixed_with_the_series_own_issues(tmp_path):
    client, seen = _ready_for_review(tmp_path)
    client.post("/review/1/issues", data={"volume": "6", "series": "Batman", "issue_0": "601", "issue_1": "602",
                                          "other_0": "990", "othername_0": "FCBD", "othernum_0": "0"})
    client.post("/import")
    assert [(j.src.name[:10], j.number, j.issue_id, j.elsewhere) for j in seen["jobs"] if j.series == "Batman"] == [
        ("Batman 001", 0, 990, True), ("Batman 002", 2, 602, False)]


def test_linked_issue_cannot_take_a_number_already_used_in_the_series(tmp_path):
    client, _ = _ready_for_review(tmp_path)
    r = client.post("/review/1/issues", data={"volume": "6", "series": "Batman", "issue_1": "602",
                                              "other_0": "990", "othernum_0": "2"})
    assert r.status_code == 400 and "T02" in r.text


def test_search_results_are_escaped(tmp_path):
    from comic_import.comicvine import Volume
    client, _ = _ready_for_review(tmp_path)
    client.app.state.comic.s.cv.search_volumes = lambda q: [Volume(9, '"><script>alert(1)</script>', "2015", "X", 1)]
    r = client.get("/review/0/find", params={"q": "x"})
    assert "<script>alert" not in r.text and "&lt;script&gt;" in r.text


def test_pages_link_the_favicon(tmp_path):
    client, _, _ = make(tmp_path)
    home = client.get("/").text
    assert '/static/favicon.svg' in home and '/static/apple-touch-icon.png' in home
    for icon in ("/static/favicon.svg", "/static/apple-touch-icon.png"):
        assert client.get(icon).status_code == 200


def test_interface_follows_the_browser_language(tmp_path):
    client, _, _ = make(tmp_path)
    r = client.get("/", headers={"Accept-Language": "en-US,en;q=0.9"})
    assert '<html lang="en">' in r.text and "Choose a folder" in r.text and "Choisir un dossier" not in r.text
    r = client.get("/", headers={"Accept-Language": "fr-FR,fr;q=0.9"})
    assert '<html lang="fr">' in r.text and "Choisir un dossier" in r.text
    r = client.get("/", headers={"Accept-Language": "de-DE"})     # langue inconnue : français par défaut
    assert '<html lang="fr">' in r.text and "Choisir un dossier" in r.text


def test_manual_language_switch_is_kept_in_a_cookie(tmp_path):
    client, _, _ = make(tmp_path)
    r = client.post("/lang/en", data={"next": "/"}, follow_redirects=False, headers={"Accept-Language": "fr-FR"})
    assert r.status_code == 303 and r.headers["location"] == "/" and "lang=en" in r.headers["set-cookie"]
    r = client.get("/", headers={"Accept-Language": "fr-FR"})
    assert '<html lang="en">' in r.text and "Choose a folder" in r.text
    r = client.post("/lang/fr", data={"next": "/"}, follow_redirects=False)
    assert "lang=fr" in r.headers["set-cookie"]
    assert "Choisir un dossier" in client.get("/", headers={"Accept-Language": "en-US"}).text
    assert client.post("/lang/de", data={"next": "/"}, follow_redirects=False).status_code == 404
    r = client.post("/lang/en", data={"next": "https://evil.example/"}, follow_redirects=False)
    assert r.headers["location"] == "/"                               # jamais de redirection hors du site
    for bad in ("//evil.example/", "/\\evil.example/"):
        assert client.post("/lang/en", data={"next": bad}, follow_redirects=False).headers["location"] == "/"
    r = client.post("/lang/en", data={"next": "/review/0/issues?volume=7"}, follow_redirects=False)
    assert r.headers["location"] == "/review/0/issues?volume=7"       # chemin et paramètres conservés
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=lax" in r.headers["set-cookie"].lower()
    assert client.get("/lang/en", follow_redirects=False).status_code == 405
    client.cookies.set("lang", "de", domain="testserver")
    assert '<html lang="en">' in client.get("/", headers={"Accept-Language": "en-US"}).text  # cookie inconnu ignoré
    assert client.get("/", headers={"Accept-Language": "en-US"}).headers["vary"] == "Cookie, Accept-Language"


def test_english_flow_end_to_end(tmp_path):
    client, _, _ = make(tmp_path)
    en = {"Accept-Language": "en-GB,en;q=0.9"}
    r = client.post("/open", data={"folder": "DC New 52"}, headers=en)
    assert "2 series to import" in r.text and "Find matches" in r.text and "Check all" in r.text
    assert "séries à importer" not in r.text
    r = client.post("/series", data={"action": "prepare", "picked": ["0", "1"]}, headers=en)
    assert "Review before importing" in r.text and "to choose manually" in r.text and "1 series" in r.text
    r = client.get("/review/0", headers=en)
    assert "Find the edition" in r.text and "Your file" in r.text
    r = client.get("/review/0/issues", params={"volume": "7"}, headers=en)
    assert "Validate this series" in r.text and "#1" in r.text and "n°1" not in r.text
    client.post("/review/0/issues", data={"volume": "7", "series": "Aquaman", "issue_0": "702"}, headers=en)
    r = client.post("/import", headers=en)
    assert "Import finished" in r.text and "Imported" in r.text
    assert "Importé" not in r.text


def test_server_messages_follow_the_interface_language(tmp_path):
    client, _, _ = make(tmp_path)
    en = {"Accept-Language": "en"}
    s = client.app.state.comic.s
    s.cv, s.api_key, s.cv_factory, s.key_file = None, "", CheckedCV, tmp_path / "key"
    r = client.post("/setup", data={"key": "   "}, headers=en)
    assert "Paste your Comic Vine key." in r.text
    r = client.post("/setup", data={"key": "BAD"}, headers=en)
    assert "refused" in r.text
    client.post("/setup", data={"key": "GOOD"}, headers=en)
    client.post("/open", data={"folder": "DC New 52"}, headers=en)
    state = client.app.state.comic
    assert state.task.title == "Scanning folder"
    assert any("Scanning DC New 52" in line for line in state.task.log)



def test_persisted_results_and_scans_are_translated_when_displayed(tmp_path):
    client, _, _ = make(tmp_path)
    s = client.app.state.comic.s
    s.state_file = tmp_path / "state.pickle"
    client.post("/open", data={"folder": "DC New 52"})
    client.post("/series", data={"action": "prepare", "picked": ["1"]})
    state = client.app.state.comic
    first, second = state.batch.all_jobs()
    state.task, state.job = Task("Import dans la bibliothèque", finished=True), None
    state.results = [Result(first, "imported", "importé", tmp_path / "a.cbz", "pipeline.imported"),
                     Result(second, "skipped", "existe déjà", tmp_path / "b.cbz", "pipeline.exists")]
    state.scans = [ScanResult("Kavita", "started"), ScanResult("Autre", "http", "401")]
    r = client.get("/progress", headers={"Accept-Language": "en"})
    assert "already exists" in r.text and "Kavita: scan started" in r.text and "Autre: scan failed (HTTP 401)" in r.text
    assert "existe déjà" not in r.text and "scan lancé" not in r.text
    r = client.get("/progress", headers={"Accept-Language": "fr"})
    assert "existe déjà" in r.text and "Kavita : scan lancé" in r.text


def test_background_task_keeps_the_language_of_its_request(tmp_path):
    import time

    client, _, _ = make(tmp_path)
    state = client.app.state.comic
    state.s.background = True
    client.post("/open", data={"folder": "DC New 52"}, headers={"Accept-Language": "en-GB"})
    deadline = time.time() + 5
    while state.busy and time.time() < deadline:
        time.sleep(0.01)
    assert state.task.lang == "en" and state.task.title == "Scanning folder"
    assert any("Scanning DC New 52" in line for line in state.task.log)
    client.get("/series", headers={"Accept-Language": "fr-FR"})     # une requête française ne change pas la tâche
    assert state.task.lang == "en" and any("Scanning DC New 52" in line for line in state.task.log)
