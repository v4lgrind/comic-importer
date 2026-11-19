import pytest
from pathlib import Path
from comic_import.naming import sanitize, target_path
L = Path("/lib")

def test_target_with_title():
    assert target_path(L, "Old Man Logan", 1, "Folie furieuse") == L / "Old Man Logan" / "Old Man Logan - T01 - Folie furieuse.cbz"

def test_target_without_title():
    assert target_path(L, "Hellboy", 16, None) == L / "Hellboy" / "Hellboy - T16.cbz"

def test_target_one_shot():
    assert target_path(L, "Silent Jenny", None, None) == L / "Silent Jenny" / "Silent Jenny.cbz"

def test_target_three_digits():
    assert target_path(L, "X", 123, None).name == "X - T123.cbz"

def test_sanitize_keeps_accents_apostrophes_ampersand():
    assert sanitize("  L'appel des ténèbres  &  co: vol/2? ") == "L'appel des ténèbres & co vol 2"

def test_slash_becomes_space():
    assert sanitize("Batman/Superman") == "Batman Superman"

@pytest.mark.parametrize("series", ["../x", ".hidden"])
def test_target_stays_inside_library(series):
    t = target_path(L, series, 1, None)
    assert t.parent.parent == L and not t.parent.name.startswith(".")

@pytest.mark.parametrize("series", ["..", "."])
def test_dot_series_refused(series):
    with pytest.raises(ValueError):
        target_path(L, series, 1, None)

def test_empty_series_refused():
    with pytest.raises(ValueError):
        target_path(L, "???", 1, None)
