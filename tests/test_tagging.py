import zipfile, xml.etree.ElementTree as ET, pytest
from comic_import.tagging import write_minimal_comicinfo, tag_with_comictagger
from comic_import.config import read_cv_key

def info(p): return ET.fromstring(zipfile.ZipFile(p).read("ComicInfo.xml"))

def test_minimal_comicinfo(make_cbz, tmp_path):
    p = make_cbz(tmp_path, 2)
    write_minimal_comicinfo(p, "L'appel & co", 3, "Titre <spécial>")
    x = info(p)
    assert (x.findtext("Series"), x.findtext("Number"), x.findtext("Title")) == ("L'appel & co", "3", "Titre <spécial>")
    assert len([n for n in zipfile.ZipFile(p).namelist() if n.endswith(".jpg")]) == 2

def test_minimal_comicinfo_one_shot(make_cbz, tmp_path):
    p = make_cbz(tmp_path, 1); write_minimal_comicinfo(p, "Silent Jenny", None, None)
    assert info(p).find("Number") is None

def test_minimal_comicinfo_replaces_existing(make_cbz, tmp_path):
    p = make_cbz(tmp_path, 1)
    write_minimal_comicinfo(p, "A", 1, None); write_minimal_comicinfo(p, "B", 2, None)
    assert zipfile.ZipFile(p).namelist().count("ComicInfo.xml") == 1 and info(p).findtext("Series") == "B"

@pytest.mark.network
def test_comictagger_real(make_cbz, tmp_path):
    p = make_cbz(tmp_path, 2)
    key = read_cv_key()
    assert key, "COMICVINE_API_KEY non défini"
    tag_with_comictagger(p, 862816, key)
    assert info(p).findtext("Title") == "Les Germes de la Destruction"

def test_comictagger_rate_limit_is_detected(make_cbz, tmp_path, monkeypatch):
    import shutil, subprocess
    from comic_import.tagging import RateLimited
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/local/bin/comictagger")
    seen = {}
    def fake_run(cmd, **k):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 1, "", "Comic Vine query failed with error #107:  [Rate limit exceeded]. KEY123")
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(RateLimited) as e:
        tag_with_comictagger(make_cbz(tmp_path, 1), 1, "KEY123")
    assert "--wait-on-cv-rate-limit" in seen["cmd"] and "KEY123" not in str(e.value)

def test_comictagger_command(make_cbz, tmp_path, monkeypatch):
    import shutil, subprocess
    seen = {}
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/local/bin/comictagger" if name == "comictagger" else None)
    def fake_run(cmd, **k):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 1, "", "boom")
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(Exception):
        tag_with_comictagger(make_cbz(tmp_path, 1), 7, "KEY")
    assert seen["cmd"][0] == "/usr/local/bin/comictagger"
    assert seen["cmd"][-1].endswith("test.cbz") and "--id" in seen["cmd"]


def test_rewriting_comicinfo_keeps_file_permissions(tmp_path, make_cbz):
    import os
    from comic_import.tagging import write_minimal_comicinfo
    cbz = make_cbz(tmp_path, 1); os.chmod(cbz, 0o664)
    write_minimal_comicinfo(cbz, "S", 1, None)
    assert cbz.stat().st_mode & 0o777 == 0o664


def test_missing_comictagger_is_a_clear_error(make_cbz, tmp_path, monkeypatch):
    import shutil
    from comic_import.tagging import TaggingError
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(TaggingError, match="introuvable"):
        tag_with_comictagger(make_cbz(tmp_path, 1), 7, "KEY")
