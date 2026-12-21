import zipfile
from pathlib import Path

from comic_import.autoplan import auto_plan, edition_label, pick_volume
from comic_import.comicvine import Issue, Volume
from comic_import.grouping import Group

TAG = "<Series>Batman</Series><Number>{n}</Number><Year>2011</Year><Web>http://www.comicvine.com/b/4000-{n}/</Web>"


def cbz(p: Path, info: str | None = None) -> Path:
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("p.jpg", b"x")
        if info:
            z.writestr("ComicInfo.xml", f"<ComicInfo>{info}</ComicInfo>")
    return p


class CV:
    def __init__(self, volumes): self.volumes, self.calls = volumes, []
    def search_volumes(self, q): self.calls.append(q); return self.volumes
    def issues(self, vid): return [Issue(vid * 100 + n, str(n), f"t{n}", f"https://cv/{vid}-{n}.jpg") for n in (1, 2, 3)]
    def volume_of_issue(self, iid): self.calls.append(("issue", iid)); return Volume(6, "Batman", None, None, 0)


def test_fully_tagged_group_needs_no_comicvine(tmp_path):
    g = Group("Batman", None, [cbz(tmp_path / "a.cbz", TAG.format(n=1)), cbz(tmp_path / "b.cbz", TAG.format(n=2))])
    cv = CV([])
    jobs, edition, cover = auto_plan(g, cv)
    assert cv.calls == [] and edition_label("fr", edition) == "déjà identifiée (tags du fichier)"
    assert edition_label("en", edition) == "already identified (file tags)"
    assert [(j.number, j.keep_info, j.issue_id) for j in jobs] == [(1, True, None), (2, True, None)]


def test_mixed_series_takes_its_edition_from_a_tagged_file(tmp_path):
    g = Group("Batman", None, [cbz(tmp_path / "Batman #001.cbz", TAG.format(n=1)), cbz(tmp_path / "Batman 003.cbz")])
    cv = CV([Volume(5, "Batman", "1940", "DC", 700), Volume(6, "Batman", "2011", "DC", 52)])
    jobs, edition, cover = auto_plan(g, cv)
    assert cv.calls == [("issue", 1)]     # aucune recherche par nom
    assert edition_label("fr", edition) == "Batman (d'après les tags du fichier)"
    assert edition_label("en", edition) == "Batman (from the file's tags)"
    assert [(j.number, j.keep_info, j.issue_id) for j in jobs] == [(1, True, None), (3, False, 603)]


def test_untagged_series_uses_exact_name_and_year(tmp_path):
    g = Group("Batman", "2011", [cbz(tmp_path / "Batman 003 (2011).cbz")])
    jobs, edition, cover = auto_plan(g, CV([Volume(5, "Batman", "1940", "DC", 700), Volume(6, "Batman", "2011", "DC", 52)]))
    assert edition_label("fr", edition) == "Batman (2011)" and [j.issue_id for j in jobs] == [603]


def test_ambiguous_or_missing_issue_goes_to_review(tmp_path):
    g = Group("Batman", None, [cbz(tmp_path / "Batman 003.cbz")])
    assert auto_plan(g, CV([Volume(5, "Batman", "1940", "DC", 700), Volume(6, "Batman", "2011", "DC", 52)])) is None
    g = Group("Batman", None, [cbz(tmp_path / "Batman 009.cbz")])            # n°9 absent de l'édition
    assert auto_plan(g, CV([Volume(6, "Batman", "2011", "DC", 52)])) is None


def test_pick_volume_needs_exact_name():
    vols = [Volume(1, "Batman: Year One", "1987", "DC", 4), Volume(2, "Batman Eternal", "2014", "DC", 52)]
    assert pick_volume(vols, "Batman", None) is None
    assert pick_volume(vols, "batman eternal", None).id == 2


def test_tie_break_drops_editions_too_short_for_the_files():
    vols = [Volume(1, "Arkham Manor", "2014", "DC Comics", 6), Volume(2, "Arkham Manor", "2015", "DC Comics", 1)]
    assert pick_volume(vols, "Arkham Manor", None, min_count=6).id == 1
    assert pick_volume(vols, "Arkham Manor", None) is None                     # sans indice : on ne choisit pas


def test_tie_break_prefers_the_pack_publisher():
    vols = [Volume(1, "Bizarro", "1993", "Atlantic Förlags AB", 12), Volume(2, "Bizarro", "2015", "DC Comics", 6),
            Volume(3, "Bizarro", "2016", "DC Comics", 1)]
    assert pick_volume(vols, "Bizarro", None, min_count=6, publisher="DC Comics").id == 2


def test_auto_plan_uses_highest_issue_number_and_publisher(tmp_path):
    g = Group("Bizarro", None, [cbz(tmp_path / f"Bizarro #00{n}.cbz") for n in (1, 3)])
    cv = CV([Volume(1, "Bizarro", "1993", "Atlantic", 12), Volume(2, "Bizarro", "2015", "DC Comics", 3),
             Volume(3, "Bizarro", "2016", "DC Comics", 1)])
    jobs, edition, cover = auto_plan(g, cv, publisher="DC Comics")
    assert edition_label("fr", edition) == "Bizarro (2015)" and [j.issue_id for j in jobs] == [201, 203]


def test_pack_publisher_is_the_most_common_in_existing_tags(tmp_path):
    from comic_import.autoplan import pack_publisher
    files = [cbz(tmp_path / f"{n}.cbz", TAG.format(n=n) + "<Publisher>DC Comics</Publisher>") for n in (1, 2)]
    files.append(cbz(tmp_path / "x.cbz", TAG.format(n=3) + "<Publisher>Vertigo</Publisher>"))
    files.append(cbz(tmp_path / "plain.cbz"))
    assert pack_publisher(files) == "DC Comics" and pack_publisher([files[-1]]) is None


def test_plan_carries_the_comicvine_cover_of_the_first_matched_issue(tmp_path):
    g = Group("Batman", "2011", [cbz(tmp_path / "Batman 003 (2011).cbz")])
    plan = auto_plan(g, CV([Volume(6, "Batman", "2011", "DC", 52)]))
    assert plan.cover_url == "https://cv/6-3.jpg"
    tagged = Group("Batman", None, [cbz(tmp_path / "a.cbz", TAG.format(n=1))])
    assert auto_plan(tagged, CV([])).cover_url is None                  # déjà identifiée : pas d'appel pour une image
