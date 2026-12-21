import re

from comic_import import i18n


def test_negotiate_picks_supported_language_by_browser_order():
    assert i18n.negotiate("en-US,en;q=0.9,fr;q=0.8") == "en"
    assert i18n.negotiate("fr-FR,fr;q=0.9,en;q=0.8") == "fr"
    assert i18n.negotiate("de-DE,de;q=0.9,en;q=0.5") == "en"
    assert i18n.negotiate("fr;q=0.4, en;q=0.9") == "en"
    assert i18n.negotiate("de-DE") == i18n.DEFAULT
    assert i18n.negotiate(None) == i18n.DEFAULT
    assert i18n.negotiate("") == i18n.DEFAULT
    assert i18n.negotiate("*") == i18n.DEFAULT
    assert i18n.negotiate("en_US,fr;q=0.5") == "en"          # underscore accepté
    assert i18n.negotiate("en;q=nan,fr;q=0.5") == "fr"       # qualité invalide ignorée


def test_catalogs_have_the_same_keys_and_placeholders():
    assert i18n.FR.keys() == i18n.EN.keys()
    for key in i18n.FR:
        assert i18n.FR[key].strip() and i18n.EN[key].strip(), key
        assert set(re.findall(r"{(\w+)}", i18n.FR[key])) == set(re.findall(r"{(\w+)}", i18n.EN[key])), key


def test_plurals_follow_each_language():
    assert i18n.plural_form("fr", 0) == "one" and i18n.plural_form("fr", 1) == "one"
    assert i18n.plural_form("fr", 2) == "other"
    assert i18n.plural_form("en", 0) == "other" and i18n.plural_form("en", 1) == "one"
    assert i18n.plural_form("en", 2) == "other"


def test_tr_follows_the_current_language_and_resets():
    with i18n.use_lang("en"):
        assert i18n.tr("folders.title") == "Choose a folder"
        assert i18n.trn("series.count", 2) == "2 series"
        assert i18n.trn("series.count", 1) == "1 series"
    assert i18n.tr("folders.title") == "Choisir un dossier"
    assert i18n.trn("series.count", 0) == "0 série"
    assert i18n.trn("series.count", 2) == "2 séries"


def test_every_key_used_by_the_code_exists_in_both_catalogs():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "comic_import"
    call = re.compile(r'\b(tr|translate|t|tn)\(\s*f?"([^"]+)"')
    keys, plural_keys = set(), set()
    files = list(root.rglob("*.py")) + list((root / "web" / "templates").glob("*.html"))
    for path in files:
        text = path.read_text()
        for match in call.finditer(text):
            name, key = match.groups()
            if "{" in key:
                continue
            (plural_keys if name == "tn" else keys).add(key)
        for a, b in re.findall(r'\bt\("([^"]+)" if [^)]* else "([^"]+)"', text):
            keys.update((a, b))
    missing = sorted(k for k in keys if k not in i18n.FR and not k.startswith("status."))
    assert not missing, missing
    for key in plural_keys:
        assert key + ".one" in i18n.FR and key + ".other" in i18n.FR, key
    for status in ("imported", "skipped", "error"):
        assert f"status.{status}" in i18n.FR and f"status.{status}" in i18n.EN


def test_translate_falls_back_to_french_then_raises():
    assert i18n.translate("en", "folders.title") == "Choose a folder"
    try:
        i18n.translate("en", "does.not.exist")
    except KeyError:
        pass
    else:
        raise AssertionError("clé inconnue acceptée")
