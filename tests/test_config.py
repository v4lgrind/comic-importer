import stat

from comic_import.config import read_cv_key, save_cv_key


def test_read_cv_key_env_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("COMICVINE_API_KEY", "abc123")
    (tmp_path / "key").write_text("fromfile")
    assert read_cv_key(tmp_path / "key") == "abc123"


def test_read_cv_key_from_file_saved_by_the_app(monkeypatch, tmp_path):
    monkeypatch.delenv("COMICVINE_API_KEY", raising=False)
    key_file = tmp_path / "conf" / "key"
    save_cv_key(key_file, "  saved  ")
    assert read_cv_key(key_file) == "saved"
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600      # la clé n'est lisible que par l'app


def test_read_cv_key_missing(monkeypatch, tmp_path):
    monkeypatch.delenv("COMICVINE_API_KEY", raising=False)
    assert read_cv_key(tmp_path / "absent") == ""
