from pathlib import Path

from comic_import.autoplan import auto_plan, pick_gcd_series, edition_label
from comic_import.comicvine import Volume
from comic_import.gcd import GCD, latest_dump
from comic_import.grouping import Group


def test_latest_dump_takes_the_most_recent_dated_file(tmp_path):
    (tmp_path / "2026-10-01.db").write_bytes(b""); (tmp_path / "2026-11-15.db").write_bytes(b"")
    (tmp_path / "notes.db").write_bytes(b"")
    assert latest_dump(tmp_path).name == "2026-11-15.db"
    assert latest_dump(tmp_path / "absent") is None


def test_search_keeps_the_pack_language(gcd_db):
    found = GCD(gcd_db).search_volumes("Batman Metal")
    # VF seulement (pas la série VO homonyme n° 5), les plus longues d'abord ; « Batman Death Metal » contient aussi les mots
    assert [(v.id, v.publisher, v.source, v.ref) for v in found] == [(2, "Urban Comics", "gcd", "gcd-2"), (1, "Urban Comics", "gcd", "gcd-1")]
    assert [v.name for v in GCD(gcd_db).search_volumes("Death Metal")] == ["Batman Death Metal"]


def test_issues_skip_cover_variants(gcd_db):
    assert [(i.id, i.number, i.name) for i in GCD(gcd_db).issues(1)] == [(101, "1", "La Forge"), (103, "2", "Les Chevaliers noirs")]


def test_comicinfo_has_isbn_date_contents_and_credits_of_the_reprinted_issues(gcd_db):
    info = GCD(gcd_db).comicinfo(101)
    assert info["Title"] == "La Forge" and "Number" not in info and info["Volume"] == "2018"
    assert info["Year"] == "2018" and info["Month"] == "5" and info["GTIN"] == "9791026813781"
    assert info["Publisher"] == "Urban Comics" and info["LanguageISO"] == "fr"
    assert info["Summary"] == "Contient : Dark Nights: Metal #1, 2"
    assert info["Writer"] == "Scott Snyder" and info["Penciller"] == "Greg Capullo" and info["Inker"] == "Greg Capullo"
    assert "Jock" not in info.values()          # crédit d'une couverture, pas d'une histoire
    assert info["Web"] == "https://www.comics.org/issue/101/"
    assert "Title" not in GCD(gcd_db).comicinfo(201)


def test_pick_gcd_series_exact_name_then_name_ending():
    a = Volume(1, "Batman Death Metal", "2020", "Urban Comics", 11, source="gcd")
    b = Volume(2, "Death Metal Rising", "2021", "Urban Comics", 2, source="gcd")
    assert pick_gcd_series([a, b], "Death Metal", None, 4) == a
    exact = Volume(3, "Death Metal", "2022", "Urban Comics", 4, source="gcd")
    assert pick_gcd_series([a, exact], "Death Metal", None, 4) == exact
    assert pick_gcd_series([a, Volume(4, "Superman Death Metal", "2020", "X", 11, source="gcd")], "Death Metal", None, 4) is None


class NoCV:
    def search_volumes(self, q): raise AssertionError("pas de Comic Vine automatique pour un pack VF")


def test_vf_pack_is_planned_from_the_gcd_only(gcd_db, tmp_path):
    files = [tmp_path / "Batman Metal 1.cbz", tmp_path / "Batman Metal 2.cbz"]
    plan = auto_plan(Group("Batman Metal", None, files), NoCV(), gcd=GCD(gcd_db))
    assert plan.edition.kind == "gcd" and edition_label("fr", plan.edition) == "Batman Metal (2018, Urban Comics) · GCD" and plan.cover_url is None
    assert [(j.number, j.title, j.issue_id) for j in plan.jobs] == [(1, "La Forge", None), (2, "Les Chevaliers noirs", None)]
    assert dict(plan.jobs[0].info)["GTIN"] == "9791026813781"


def test_vf_series_with_a_missing_issue_goes_to_review(gcd_db, tmp_path):
    files = [tmp_path / "Batman Metal 1.cbz", tmp_path / "Batman Metal 3.cbz"]
    assert auto_plan(Group("Batman Metal", None, files), NoCV(), gcd=GCD(gcd_db)) is None


def test_one_shot_file_matches_a_single_issue_series(gcd_db, tmp_path):
    plan = auto_plan(Group("No Justice", None, [tmp_path / "No Justice.cbz"]), NoCV(), gcd=GCD(gcd_db))
    assert plan.edition.name == "Justice League - No Justice" and dict(plan.jobs[0].info)["Web"].endswith("/issue/401/")
    assert plan.jobs[0].number == 1          # « [nn] » dans la GCD
