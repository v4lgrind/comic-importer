import pytest

from comic_import.config import read_cv_key


def test_read_cv_key(monkeypatch):
    monkeypatch.setenv("COMICVINE_API_KEY", "abc123")
    assert read_cv_key() == "abc123"


def test_read_cv_key_missing(monkeypatch):
    monkeypatch.delenv("COMICVINE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="COMICVINE_API_KEY"):
        read_cv_key()
