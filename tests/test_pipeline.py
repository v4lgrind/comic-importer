import zipfile
from pathlib import Path
from comic_import.comicvine import Issue
from comic_import.matching import Assignment
from comic_import.parsing import Parsed
from comic_import.pipeline import Job, run_batch, jobs_from

def fake_tagger(cbz, issue_id, api_key):
    from comic_import.tagging import write_minimal_comicinfo
    write_minimal_comicinfo(cbz, "CV", 1, f"issue {issue_id}")

def run(jobs, tmp_path):
    return run_batch(jobs, tmp_path / "lib", tmp_path / "work", tmp_path / "j.jsonl", "KEY", tagger=fake_tagger)

def test_import_with_accents_and_source_untouched(make_cbz, tmp_path):
    src = make_cbz(tmp_path, 2); before = src.read_bytes()
    r = run([Job(src, "L'appel des ténèbres & co", 1, "Été", 42)], tmp_path)[0]
    assert r.status == "imported"
    assert r.target == tmp_path / "lib" / "L'appel des ténèbres & co" / "L'appel des ténèbres & co - T01 - Été.cbz"
    assert r.target.exists() and src.read_bytes() == before
    assert list((tmp_path / "work").iterdir()) == []

def test_same_target_twice_second_skipped(make_cbz, tmp_path):
    a, b = make_cbz(tmp_path, 1, name="a.cbz"), make_cbz(tmp_path, 1, name="b.cbz")
    rs = run([Job(a, "S", 1, None, None), Job(b, "S", 1, None, None)], tmp_path)
    assert [r.status for r in rs] == ["imported", "skipped"] and "existe déjà" in rs[1].message

def test_existing_target_never_overwritten(make_cbz, tmp_path):
    t = tmp_path / "lib" / "S" / "S - T01.cbz"; t.parent.mkdir(parents=True); t.write_bytes(b"old")
    r = run([Job(make_cbz(tmp_path, 1), "S", 1, None, None)], tmp_path)[0]
    assert r.status == "skipped" and t.read_bytes() == b"old"

def test_error_does_not_stop_batch(make_cbz, tmp_path):
    bad = tmp_path / "bad.cbr"; bad.write_bytes(b"nope")
    gone = tmp_path / "gone.cbz"
    rs = run([Job(bad, "S", 1, None, None), Job(gone, "S", 2, None, None), Job(make_cbz(tmp_path, 1), "S", 3, None, None)], tmp_path)
    assert [r.status for r in rs] == ["error", "error", "imported"]
    assert list((tmp_path / "work").iterdir()) == []

def test_imported_is_journaled(make_cbz, tmp_path):
    from comic_import.sources import find_sources
    src = make_cbz(tmp_path, 1)
    run([Job(src, "S", 1, None, None)], tmp_path)
    assert find_sources([src.parent], tmp_path / "j.jsonl")[0].imported is True

def test_jobs_from_prefers_cv_title():
    a = [Assignment(Path("x - 01 - fichier.cbz"), Parsed("x", 1, "fichier"), Issue(7, "1", "Titre CV")),
         Assignment(Path("x - 02 - fichier2.cbz"), Parsed("x", 2, "fichier2"), None)]
    js = jobs_from(a, "Série")
    assert [(j.series, j.number, j.title, j.issue_id) for j in js] == [("Série", 1, "Titre CV", 7), ("Série", 2, "fichier2", None)]

def test_part_removed_when_copy_fails(make_cbz, tmp_path, monkeypatch):
    import comic_import.pipeline as pl
    real_copy = pl.shutil.copyfile
    def broken_copy(src, dst):
        if not str(dst).endswith(".part"):
            return real_copy(src, dst)
        open(dst, "wb").write(b"partial"); raise OSError(28, "No space left on device")
    monkeypatch.setattr(pl.shutil, "copyfile", broken_copy)
    r = run([Job(make_cbz(tmp_path, 1), "S", 1, None, None)], tmp_path)[0]
    assert r.status == "error" and list((tmp_path / "lib" / "S").iterdir()) == []

def test_tagger_failure_is_an_error_and_batch_continues(make_cbz, tmp_path):
    from comic_import.tagging import TaggingError
    def failing(cbz, issue_id, api_key): raise TaggingError("ComicTagger n'a pas pu être lancé (Docker ?)")
    rs = run_batch([Job(make_cbz(tmp_path, 1, name="a.cbz"), "S", 1, None, 5), Job(make_cbz(tmp_path, 1, name="b.cbz"), "S", 2, None, None)],
                   tmp_path / "lib", tmp_path / "work", tmp_path / "j.jsonl", "KEY", tagger=failing)
    assert [r.status for r in rs] == ["error", "imported"] and "Docker" in rs[0].message

def test_edited_series_name_kept_in_comicinfo(make_cbz, tmp_path):
    import zipfile, xml.etree.ElementTree as ET
    r = run([Job(make_cbz(tmp_path, 1), "Old Man Logan", 1, None, 42)], tmp_path)[0]
    assert ET.fromstring(zipfile.ZipFile(r.target).read("ComicInfo.xml")).findtext("Series") == "Old Man Logan"

def test_comicvine_rate_limit_pauses_then_retries_same_file(make_cbz, tmp_path):
    from comic_import.tagging import RateLimited
    calls, waits, slept = [], [], []
    def tagger(cbz, issue_id, api_key):
        calls.append(issue_id)
        if len(calls) <= 2:
            raise RateLimited("ComicTagger a échoué : Comic Vine rate limit exceeded")
        fake_tagger(cbz, issue_id, api_key)
    rs = run_batch([Job(make_cbz(tmp_path, 1), "S", 1, None, 42)], tmp_path / "lib", tmp_path / "work",
                   tmp_path / "j.jsonl", "KEY", tagger=tagger, on_wait=waits.append, sleep=slept.append)
    assert [r.status for r in rs] == ["imported"] and calls == [42, 42, 42]
    assert len(waits) == 2 and "Comic Vine" in waits[0] and slept == [900, 900]

def test_rate_limit_gives_up_after_retries(make_cbz, tmp_path):
    from comic_import.tagging import RateLimited
    def tagger(cbz, issue_id, api_key): raise RateLimited("rate limit")
    rs = run_batch([Job(make_cbz(tmp_path, 1), "S", 1, None, 42)], tmp_path / "lib", tmp_path / "work",
                   tmp_path / "j.jsonl", "KEY", tagger=tagger, sleep=lambda s: None)
    assert rs[0].status == "error"

def test_already_tagged_file_keeps_its_comicinfo(make_cbz, tmp_path):
    import zipfile, xml.etree.ElementTree as ET
    src = make_cbz(tmp_path, 1)
    with zipfile.ZipFile(src, "a") as z:
        z.writestr("ComicInfo.xml", "<ComicInfo><Series>Green Lantern: New Guardians</Series><Number>16</Number>"
                   "<Writer>Tony Bedard</Writer></ComicInfo>")
    def tagger(*a): raise AssertionError("pas d'appel Comic Vine")
    r = run_batch([Job(src, "Green Lantern - New Guardians", 16, "Let Love Rule", None, keep_info=True)],
                  tmp_path / "lib", tmp_path / "work", tmp_path / "j.jsonl", "KEY", tagger=tagger)[0]
    assert r.status == "imported"
    x = ET.fromstring(zipfile.ZipFile(r.target).read("ComicInfo.xml"))
    assert (x.findtext("Series"), x.findtext("Writer")) == ("Green Lantern - New Guardians", "Tony Bedard")


def test_gcd_info_is_written_as_comicinfo(tmp_path, make_cbz):
    import xml.etree.ElementTree as ET
    info = (("Title", "La Forge"), ("GTIN", "9791026813781"), ("Series", "ignoré"))
    r = run([Job(make_cbz(tmp_path, 1), "Batman Metal", 1, "La Forge", None, info=info)], tmp_path)[0]
    assert r.status == "imported" and r.target.name == "Batman Metal - T01 - La Forge.cbz"
    with zipfile.ZipFile(r.target) as z:
        root = ET.fromstring(z.read("ComicInfo.xml"))
    assert [e.tag for e in root] == ["Title", "Series", "Number", "GTIN"]          # ordre du schéma
    assert root.findtext("Number") == "1"                                           # numéro du tome, pas celui de la GCD
    assert root.findtext("Series") == "Batman Metal" and root.findtext("GTIN") == "9791026813781"


def test_issue_linked_elsewhere_gets_the_file_number_in_comicinfo(make_cbz, tmp_path):
    import xml.etree.ElementTree as ET
    def other_series_tagger(cbz, issue_id, api_key):     # ComicTagger : numéro et nombre de tomes de l'AUTRE série
        from comic_import.tagging import write_comicinfo
        write_comicinfo(cbz, {"Series": "Free Comic Book Day 2015", "Number": "1", "Count": "1", "Title": "FCBD"})
    linked = Job(make_cbz(tmp_path, 1, name="a.cbz"), "Secret Wars", 0, "FCBD", 99, elsewhere=True)
    unnumbered = Job(make_cbz(tmp_path, 1, name="b.cbz"), "Secret Wars", None, "Bonus", 98, elsewhere=True)
    normal = Job(make_cbz(tmp_path, 1, name="c.cbz"), "Secret Wars", 1, None, 97)
    rs = run_batch([linked, unnumbered, normal], tmp_path / "lib", tmp_path / "work", tmp_path / "j.jsonl", "KEY",
                   tagger=other_series_tagger)
    info = [ET.fromstring(zipfile.ZipFile(r.target).read("ComicInfo.xml")) for r in rs]
    assert [(i.findtext("Series"), i.findtext("Number"), i.findtext("Count")) for i in info] == [
        ("Secret Wars", "0", None), ("Secret Wars", None, None), ("Secret Wars", "1", "1")]   # tome normal : rien ne change
