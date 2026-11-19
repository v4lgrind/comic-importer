import pytest
from comic_import.parsing import parse_filename, guess_series, Parsed

@pytest.mark.parametrize("name,expected", [
    ("Comics.FR.-.Old.Man.Logan.(Panini-Marvel.Now.!).-.01.-.Folie.furieuse.-.(Lemire-Sorrentino).-.[RIP.Club-Digital-1920].cbr",
     Parsed("Old Man Logan", 1, "Folie furieuse")),
    ("Comics.FR.-.Old Man Logan (All-New All-Different) - 05 - Vies passées (Panini - Marvel Now!) [Digital-1920].cbr",
     Parsed("Old Man Logan", 5, "Vies passées")),
    ("Hellboy (Delcourt) - 10 - La grande battue.cbr", Parsed("Hellboy", 10, "La grande battue")),
    ("Le Château des Animaux (T2) - Les Marguerites de l'hiver.cbr",
     Parsed("Le Château des Animaux", 2, "Les Marguerites de l'hiver")),
    ("Comics.FR.-.Dune - Maison Atréides - 02 (Huginn & Muninn) [Digital-3314] (RIP-Club - Prof.X).pdf",
     Parsed("Dune - Maison Atréides", 2, None)),
    ("T9 - Les Bienveillantes.pdf", Parsed("", 9, "Les Bienveillantes")),
])
def test_parse_filename(name, expected):
    assert parse_filename(name) == expected

def test_slug_name_number_and_title():
    p = parse_filename("hellboy-delcourt-16-le-cirque-de-minuit.cbr")
    assert p.number == 16 and p.title == "Le cirque de minuit"

def test_one_shot_has_no_number():
    assert parse_filename("SILENT.JENNY.Mathieu.Bablet.One.Shot.cbr").number is None

def test_guess_series_majority():
    names = ["Old Man Logan - 01 - A.cbr", "Old Man Logan - 02 - B.cbr", "Other - 01.cbr"]
    assert guess_series(names) == "Old Man Logan"

@pytest.mark.parametrize("name,number", [
    ("blake-et-mortimer-t01-le-secret.cbz", 1), ("Batman #001.cbz", 1), ("Saga v01.cbz", 1)])
def test_more_number_styles(name, number):
    assert parse_filename(name).number == number

def test_tome_word():
    assert parse_filename("Astérix - Tome 12 - Le Tour de Gaule.cbz") == Parsed("Astérix", 12, "Le Tour de Gaule")

@pytest.mark.parametrize("name,expected", [
    ("Earth 2 001 (2012) (Digital).cbr", Parsed("Earth 2", 1, None)),
    ("Batman v2 002 (2011).cbz", Parsed("Batman", 2, None)),
    ("Batman 023.1 - The Joker (2013) (Digital).cbr", Parsed("Batman", 23, "The Joker")),
    ("Action Comics 000 (2012) (Digital) (Zone-Empire).cbr", Parsed("Action Comics", 0, None)),
])
def test_english_pack_names(name, expected):
    assert parse_filename(name) == expected

@pytest.mark.parametrize("name,expected", [
    ("0052-All-Star Western #023 - Man Out of Time.cbz", Parsed("All-Star Western", 23, "Man Out of Time")),
    ("0026-Red Lanterns 000.cbz.cbz", Parsed("Red Lanterns", 0, None)),
    ("2452-Justice League of America v4 06.cbz", Parsed("Justice League of America", 6, None)),
    ("1452-Batman - The Dark Knight V2 #024 - Captive Audience.cbz", Parsed("Batman - The Dark Knight", 24, "Captive Audience")),
])
def test_reading_order_pack_names(name, expected):
    assert parse_filename(name) == expected

@pytest.mark.parametrize("name,expected", [
    ("1497-Green Lantern - Issue #32.cbz", Parsed("Green Lantern", 32, None)),
    ("1377-Green Lantern Annual - Issue #02.cbz", Parsed("Green Lantern Annual", 2, None)),
    ("0357-Voodoo #005 - Identity Issues.cbz", Parsed("Voodoo", 5, "Identity Issues")),
])
def test_issue_word(name, expected):
    assert parse_filename(name) == expected
