import io
import httpx
from PIL import Image

from comic_import.covers import CoverStore


def _jpeg(color=(200, 10, 10)) -> bytes:
    buf = io.BytesIO(); Image.new("RGB", (60, 90), color).save(buf, "JPEG"); return buf.getvalue()


def store(tmp_path, handler=lambda req: httpx.Response(404)):
    return CoverStore(tmp_path / "covers", httpx.Client(transport=httpx.MockTransport(handler)))


def test_file_cover_from_cbz_cb7_disguised_as_cbz_and_pdf(make_cbz, make_cb7, make_pdf, tmp_path):
    s = store(tmp_path)
    fake = make_cb7(tmp_path, 2); fake = fake.rename(fake.with_suffix(".cbz"))       # 7z renommé en .cbz
    for path in (make_cbz(tmp_path, 3), fake, make_pdf(tmp_path, 2)):
        img = s.file(path)
        assert img is not None and img.width > 0, path


def test_unreadable_file_gives_no_cover(tmp_path):
    bad = tmp_path / "bad.cbz"; bad.write_bytes(b"nope")
    assert store(tmp_path).file(bad) is None


def test_comicvine_cover_downloaded_once_then_cached_on_disk(tmp_path):
    calls = []
    def h(req):
        calls.append(str(req.url)); return httpx.Response(200, content=_jpeg())
    url = "https://comicvine.gamespot.com/a/uploads/scale_small/6/66303/4599889-biz%2001.jpg"
    assert store(tmp_path, h).comicvine(url).size == (60, 90)
    assert store(tmp_path, h).comicvine(url).size == (60, 90)                         # autre lancement
    assert len(calls) == 1




def test_comicvine_cover_errors_give_none(tmp_path):
    assert store(tmp_path).comicvine("https://comicvine.gamespot.com/a/uploads/x.jpg") is None
    assert store(tmp_path).comicvine(None) is None
