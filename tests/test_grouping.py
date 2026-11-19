import zipfile
from pathlib import Path

from comic_import.grouping import group_by_series, merge, normalize


def touch(p: Path, comicinfo: str | None = None) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    if comicinfo is None:
        p.write_bytes(b"x")
    else:
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("ComicInfo.xml", f"<ComicInfo>{comicinfo}</ComicInfo>")
    return p


def summary(groups):
    return [(g.name, g.year, sorted(p.name for p in g.files)) for g in groups]


def test_normalize_ignores_case_accents_and_punctuation():
    assert normalize("Le Château des Animaux") == normalize("le chateau des animaux")
    assert normalize("Spider-Man") == normalize("spider man")


def test_groups_by_filename_series_ignoring_accents(tmp_path):
    files = [touch(tmp_path / n) for n in (
        "Le Château des Animaux (T2) - Les Marguerites.cbr",
        "Le chateau des animaux T3 - La Nuit des Justes.cbz",
        "Hellboy (Delcourt) - 10 - La grande battue.cbr")]
    assert summary(group_by_series(files)) == [
        ("Hellboy", None, ["Hellboy (Delcourt) - 10 - La grande battue.cbr"]),
        ("Le Château des Animaux", None, ["Le Château des Animaux (T2) - Les Marguerites.cbr",
                                          "Le chateau des animaux T3 - La Nuit des Justes.cbz"])]


def test_year_separates_relaunches(tmp_path):
    files = [touch(tmp_path / n) for n in (
        "Amazing Spider-Man 001 (1963).cbz", "Amazing Spider-Man 002 (1963).cbz",
        "Amazing Spider-Man 001 (2018).cbz")]
    assert [(g.name, g.year, len(g.files)) for g in group_by_series(files)] == [
        ("Amazing Spider-Man", "1963", 2), ("Amazing Spider-Man", "2018", 1)]


def test_file_without_year_joins_the_only_dated_group(tmp_path):
    files = [touch(tmp_path / n) for n in ("Saga 001 (2012).cbz", "Saga 002.cbz")]
    assert [(g.name, g.year, len(g.files)) for g in group_by_series(files)] == [("Saga", "2012", 2)]


def test_folder_name_used_when_filename_has_no_series(tmp_path):
    d = tmp_path / "Sandman - T1-11 2003-2009"
    files = [touch(d / "T1 - Préludes Nocturnes.cbz"), touch(d / "T10 - Veillée Mortuaire.cbz")]
    assert summary(group_by_series(files)) == [
        ("Sandman", None, ["T1 - Préludes Nocturnes.cbz", "T10 - Veillée Mortuaire.cbz"])]


def test_comicinfo_series_and_volume_win(tmp_path):
    files = [touch(tmp_path / "asm-1.cbz", "<Series>Amazing Spider-Man</Series><Volume>1963</Volume>"),
             touch(tmp_path / "weird name 2.cbz", "<Series>Amazing Spider-Man</Series><Volume>1963</Volume>"),
             touch(tmp_path / "Silent Jenny.cbz", "<Publisher>Rue de Sèvres</Publisher>")]
    assert summary(group_by_series(files)) == [
        ("Amazing Spider-Man", "1963", ["asm-1.cbz", "weird name 2.cbz"]),
        ("Silent Jenny", None, ["Silent Jenny.cbz"])]


def test_unreadable_cbz_falls_back_to_filename(tmp_path):
    f = touch(tmp_path / "Hellboy - 01.cbz")  # pas un zip
    assert summary(group_by_series([f])) == [("Hellboy", None, ["Hellboy - 01.cbz"])]


def test_merge_keeps_first_name_and_all_files(tmp_path):
    a, b = group_by_series([touch(tmp_path / "Dune - 01.cbz"), touch(tmp_path / "Dune Atreides - 02.cbz")])
    m = merge([a, b])
    assert (m.name, sorted(p.name for p in m.files)) == ("Dune", ["Dune - 01.cbz", "Dune Atreides - 02.cbz"])


def test_cover_year_does_not_split_a_series(tmp_path):
    files = [touch(tmp_path / n) for n in (
        "Action Comics 001 (2011).cbr", "Action Comics 000 (2012).cbr",
        "Action Comics 013 (2012).cbr", "Action Comics 052 (2016).cbr")]
    assert [(g.name, g.year, len(g.files)) for g in group_by_series(files)] == [("Action Comics", "2011", 4)]


def test_repeated_issue_number_means_relaunch(tmp_path):
    files = [touch(tmp_path / n) for n in (
        "Amazing Spider-Man 001 (1963).cbz", "Amazing Spider-Man 441 (1998).cbz",
        "Amazing Spider-Man 001 (1999).cbz", "Amazing Spider-Man 002 (1999).cbz")]
    assert [(g.name, g.year, len(g.files)) for g in group_by_series(files)] == [
        ("Amazing Spider-Man", "1963", 2), ("Amazing Spider-Man", "1999", 2)]


def test_villains_month_point_one_stays_in_series(tmp_path):
    files = [touch(tmp_path / n) for n in ("Batman 023 (2013).cbr", "Batman 023.1 - The Joker (2013).cbr")]
    assert [(g.name, len(g.files)) for g in group_by_series(files)] == [("Batman", 2)]


def test_folder_year_names_the_series(tmp_path):
    d = tmp_path / "Batman (2011)"
    files = [touch(d / "Batman 001 (2011).cbr"), touch(d / "Batman 030 (2014).cbr")]
    assert [(g.name, g.year, len(g.files)) for g in group_by_series(files)] == [("Batman", "2011", 2)]


def test_existing_comicvine_tag_is_detected(tmp_path):
    from comic_import.grouping import existing_tag
    tagged = touch(tmp_path / "0149-Team 7 #005.cbz", "<Series>Team 7</Series><Number>5</Number><Title>The Spartan Way</Title>"
                   "<Year>2013</Year><Web>http://www.comicvine.com/team-7-5/4000-366380/</Web>")
    plain = touch(tmp_path / "Silent Jenny.cbz", "<Series>Silent Jenny</Series>")
    t = existing_tag(tagged)
    assert (t.series, t.number, t.title, t.year) == ("Team 7", 5, "The Spartan Way", "2013")
    assert existing_tag(plain) is None and existing_tag(touch(tmp_path / "x.cbr")) is None


def test_normalize_treats_ampersand_as_and():
    assert normalize("Penguin: Pain & Prejudice") == normalize("Penguin - Pain and Prejudice")
    assert normalize("Hawk & Dove") == normalize("Hawk and Dove")
