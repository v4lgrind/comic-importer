from comic_import.sources import find_sources, record_import

def test_find_sources_filters_and_recurses(tmp_path):
    (tmp_path / "a").mkdir(); (tmp_path / "a" / "x.CBR").write_bytes(b"1")
    (tmp_path / "y.pdf").write_bytes(b"22"); (tmp_path / "film.mkv").write_bytes(b"3")
    found = find_sources([tmp_path, tmp_path / "absent"], tmp_path / "j.jsonl")
    assert [f.path.name for f in found] == ["x.CBR", "y.pdf"]
    assert all(not f.imported for f in found)

def test_imported_flag_uses_path_and_size(tmp_path):
    f = tmp_path / "x.cbz"; f.write_bytes(b"abc"); j = tmp_path / "s" / "j.jsonl"
    record_import(j, f, tmp_path / "lib" / "x.cbz")
    assert find_sources([tmp_path], j)[0].imported is True
    f.write_bytes(b"abcd")
    assert find_sources([tmp_path], j)[0].imported is False
