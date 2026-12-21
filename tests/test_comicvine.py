import httpx, pytest
from comic_import.comicvine import ComicVine, ComicVineError

def cv(handler): return ComicVine("KEY", httpx.Client(transport=httpx.MockTransport(handler), base_url="https://comicvine.gamespot.com/api"))

def test_search_volumes_parses():
    def h(req):
        assert req.url.params["resources"] == "volume" and req.headers["User-Agent"].startswith("comic-import/")
        return httpx.Response(200, json={"status_code": 1, "results": [
            {"id": 137011, "name": "Hellboy", "start_year": "1999", "publisher": {"name": "Delcourt"}, "count_of_issues": 18}]})
    v = cv(h).search_volumes("Hellboy")[0]
    assert (v.id, v.name, v.start_year, v.publisher, v.count) == (137011, "Hellboy", "1999", "Delcourt", 18)

def test_issues_paginates():
    def h(req):
        off = int(req.url.params.get("offset", 0))
        res = [{"id": i, "issue_number": str(i), "name": None} for i in range(off, min(off + 100, 150))]
        return httpx.Response(200, json={"status_code": 1, "number_of_total_results": 150, "results": res})
    assert len(cv(h).issues(1)) == 150

@pytest.mark.parametrize("resp", [httpx.Response(503), httpx.Response(420),
                                  httpx.Response(200, json={"status_code": 100, "error": "Invalid API Key"})])
def test_errors_raise_readable(resp):
    with pytest.raises(ComicVineError):
        cv(lambda req: resp).search_volumes("x")

def test_timeout_raises():
    def h(req): raise httpx.ReadTimeout("t")
    with pytest.raises(ComicVineError):
        cv(h).search_volumes("x")

def test_names_are_stripped():
    def h(req):
        return httpx.Response(200, json={"status_code": 1, "results": [
            {"id": 1, "name": "Hellboy ", "start_year": None, "publisher": None, "count_of_issues": 1}]})
    assert cv(h).search_volumes("x")[0].name == "Hellboy"

def test_search_falls_back_to_volumes_filter_when_search_is_rate_limited():
    seen = []
    def h(req):
        seen.append(req.url.path)
        if req.url.path.endswith("/search/"):
            return httpx.Response(420, json={"status_code": 107, "error": "Rate limit exceeded."})
        assert req.url.params["filter"] == "name:Forever Evil  A.R.G.U.S." and req.url.params["sort"] == "count_of_issues:desc"
        return httpx.Response(200, json={"status_code": 1, "results": [
            {"id": 9, "name": "Forever Evil: A.R.G.U.S.", "start_year": "2013", "publisher": {"name": "DC"}, "count_of_issues": 6}]})
    v = cv(h).search_volumes("Forever Evil, A.R.G.U.S.")
    assert [x.id for x in v] == [9] and seen[-1].endswith("/volumes/")

def test_volume_of_issue():
    def h(req):
        assert req.url.path.endswith("/issue/4000-366380/") and req.url.params["field_list"] == "volume"
        return httpx.Response(200, json={"status_code": 1, "results": {"volume": {"id": 42, "name": "Team 7"}}})
    v = cv(h).volume_of_issue(366380)
    assert (v.id, v.name) == (42, "Team 7")

def _volumes_handler(calls):
    def h(req):
        calls.append(req.url.path)
        return httpx.Response(200, json={"status_code": 1, "results": [
            {"id": 1, "name": "Bizarro", "start_year": "2015", "publisher": {"name": "DC"}, "count_of_issues": 6}]})
    return h

def test_results_are_cached_on_disk_between_runs(tmp_path):
    calls, cache = [], tmp_path / "cv.json"
    client = lambda: httpx.Client(transport=httpx.MockTransport(_volumes_handler(calls)), base_url="https://comicvine.gamespot.com/api")
    first = ComicVine("KEY", client(), cache_file=cache)
    first.search_volumes("Bizarro"); first.search_volumes("Bizarro")
    second = ComicVine("KEY", client(), cache_file=cache)               # nouveau lancement de l'outil
    assert second.search_volumes("Bizarro")[0].name == "Bizarro"
    assert len(calls) == 1 and first.requests["search"] == 1 and sum(second.requests.values()) == 0
    assert "KEY" not in cache.read_text()

def test_expired_cache_entry_is_refetched(tmp_path):
    calls, cache, now = [], tmp_path / "cv.json", [1000.0]
    client = lambda: httpx.Client(transport=httpx.MockTransport(_volumes_handler(calls)), base_url="https://comicvine.gamespot.com/api")
    ComicVine("KEY", client(), cache_file=cache, now=lambda: now[0]).search_volumes("Bizarro")
    now[0] += 15 * 24 * 3600
    ComicVine("KEY", client(), cache_file=cache, now=lambda: now[0]).search_volumes("Bizarro")
    assert len(calls) == 2

def test_rate_limit_inside_a_200_response():
    with pytest.raises(ComicVineError, match="Limite"):
        cv(lambda req: httpx.Response(200, json={"status_code": 107, "error": "Rate limit exceeded."})).issues(1)

def test_issues_include_cover_url():
    def h(req):
        assert "image" in req.url.params["field_list"]
        return httpx.Response(200, json={"status_code": 1, "number_of_total_results": 1, "results": [
            {"id": 1, "issue_number": "1", "name": None, "image": {"small_url": "https://cv/a/uploads/scale_small/x.jpg"}}]})
    assert cv(h).issues(1)[0].cover_url == "https://cv/a/uploads/scale_small/x.jpg"

def test_search_and_volume_by_id_include_cover():
    def h(req):
        assert "image" in req.url.params["field_list"]
        v = {"id": 52729, "name": "Penguin: Pain and Prejudice", "start_year": "2011", "publisher": {"name": "DC Comics"},
             "count_of_issues": 5, "image": {"small_url": "https://cv/a/uploads/scale_small/p.jpg"}}
        if req.url.path.endswith("/volume/4050-52729/"):
            return httpx.Response(200, json={"status_code": 1, "results": v})
        return httpx.Response(200, json={"status_code": 1, "results": [v]})
    c = cv(h)
    assert c.search_volumes("Penguin")[0].cover_url == "https://cv/a/uploads/scale_small/p.jpg"
    v = c.volume(52729)
    assert (v.id, v.name, v.start_year, v.count, v.cover_url) == (52729, "Penguin: Pain and Prejudice", "2011", 5,
                                                                 "https://cv/a/uploads/scale_small/p.jpg")

def test_check_key_never_answered_by_the_cache(tmp_path):
    calls = []
    def h(req):
        calls.append(req.url.params["api_key"])
        ok = req.url.params["api_key"] == "GOOD"
        return httpx.Response(200, json={"status_code": 1 if ok else 100, "error": "Invalid API Key", "results": []})
    client = httpx.Client(transport=httpx.MockTransport(h), base_url="https://comicvine.gamespot.com/api")
    ComicVine("GOOD", client, cache_file=tmp_path / "c.json").check_key()
    with pytest.raises(ComicVineError, match="refusée"):
        ComicVine("BAD", client, cache_file=tmp_path / "c.json").check_key()
    assert calls == ["GOOD", "BAD"]
