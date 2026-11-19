import httpx
from comic_import.servers import default_scanners, scan_kavita, trigger_scans


def client(handler, base="http://srv"):
    return httpx.Client(transport=httpx.MockTransport(handler), base_url=base)


def test_scan_kavita_authenticates_then_scans_with_token():
    seen = []
    def h(req):
        seen.append(req)
        if req.url.path == "/api/plugin/authenticate":
            return httpx.Response(200, json={"token": "JWT"})
        return httpx.Response(200)
    scan_kavita(client(h), "KEY", 2)
    auth, scan = seen
    assert auth.method == "POST" and auth.url.params["apiKey"] == "KEY" and auth.url.params["pluginName"] == "comic-import"
    assert scan.url.path == "/api/library/scan" and scan.url.params["libraryId"] == "2"
    assert scan.headers["Authorization"] == "Bearer JWT"


def test_trigger_scans_reports_each_server_without_leaking_key():
    def ok(): pass
    def unauthorized():
        scan_kavita(client(lambda req: httpx.Response(401)), "SECRETKEY", 2)
    def down():
        raise httpx.ConnectError("refused")
    msgs = trigger_scans({"Premier": ok, "Kavita": unauthorized, "Autre": down})
    assert msgs == ["Premier : scan lancé", "Kavita : scan impossible (HTTP 401)", "Autre : scan impossible (ConnectError)"]
    assert not any("SECRETKEY" in m for m in msgs)


def test_default_scanners_only_configured_servers():
    assert list(default_scanners({"KAVITA_URL": "http://kavita:5000/", "KAVITA_API_KEY": "k$y", "KAVITA_LIBRARY_ID": "2"})) == ["Kavita"]
    assert default_scanners({"KAVITA_URL": "http://kavita:5000", "KAVITA_API_KEY": "k$y"}) == {}   # bibliothèque inconnue
    assert default_scanners({"FOO": "1"}) == {}
