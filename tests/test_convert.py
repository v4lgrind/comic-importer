import zipfile, pytest
from comic_import.convert import to_cbz, ConversionError

def images(p): return [n for n in zipfile.ZipFile(p).namelist() if n.lower().endswith(".jpg")]

def test_cbz_copied_untouched_source(make_cbz, tmp_path):
    src = make_cbz(tmp_path, 3); before = src.read_bytes()
    out = to_cbz(src, tmp_path / "w")
    assert out.parent == tmp_path / "w" and len(images(out)) == 3 and src.read_bytes() == before

def test_cb7_converted(make_cb7, tmp_path):
    out = to_cbz(make_cb7(tmp_path, 4), tmp_path / "w")
    assert out.suffix == ".cbz" and len(images(out)) == 4
    assert all(i.compress_type == zipfile.ZIP_STORED for i in zipfile.ZipFile(out).infolist())

def test_pdf_converted_page_count(make_pdf, tmp_path):
    assert len(images(to_cbz(make_pdf(tmp_path, 5), tmp_path / "w"))) == 5

def test_corrupt_archive_raises(tmp_path):
    bad = tmp_path / "bad.cbr"; bad.write_bytes(b"Rar!\x1a\x07\x00garbage")
    with pytest.raises(ConversionError):
        to_cbz(bad, tmp_path / "w")

def test_cbz_that_is_really_another_archive(make_cb7, tmp_path):
    from comic_import.convert import to_cbz
    import zipfile
    src = make_cb7(tmp_path, 3)
    fake = src.with_suffix(".cbz"); src.rename(fake)          # archive 7z/RAR renommée en .cbz
    out = to_cbz(fake, tmp_path / "work")
    assert len([n for n in zipfile.ZipFile(out).namelist() if n.endswith(".jpg")]) == 3
