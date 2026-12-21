"""Après un import : demande à Kavita de rescanner la bibliothèque Comics,
pour que les nouveaux tomes apparaissent tout de suite (sinon : scan périodique)."""
import os
from collections.abc import Callable, Mapping
from typing import NamedTuple

import httpx

from .i18n import translate

Scanner = Callable[[], None]


class ScanResult(NamedTuple):
    name: str
    outcome: str                 # "started", "http" ou "failed"
    detail: str | None = None


def scan_text(lang: str, result: ScanResult) -> str:
    if result.outcome == "started":
        return translate(lang, "scan.started", name=result.name)
    if result.outcome == "http":
        return translate(lang, "scan.failed_http", name=result.name, status=result.detail)
    return translate(lang, "scan.failed", name=result.name, error=result.detail)


def scan_kavita(client: httpx.Client, api_key: str, library_id: int) -> None:
    r = client.post("/api/plugin/authenticate", params={"apiKey": api_key, "pluginName": "comic-import"})
    r.raise_for_status()
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    client.post("/api/library/scan", params={"libraryId": library_id}, headers=headers).raise_for_status()


def trigger_scans(scanners: dict[str, Scanner]) -> list[ScanResult]:
    results = []
    for name, scan in scanners.items():
        try:
            scan()
            results.append(ScanResult(name, "started"))
        except httpx.HTTPStatusError as e:  # le message httpx contient l'URL (et donc la clé Kavita)
            results.append(ScanResult(name, "http", str(e.response.status_code)))
        except Exception as e:
            results.append(ScanResult(name, "failed", type(e).__name__))
    return results


def default_scanners(env: Mapping[str, str] = os.environ) -> dict[str, Scanner]:
    """Kavita est rescanné si KAVITA_URL, KAVITA_API_KEY et KAVITA_LIBRARY_ID sont définis ; sinon rien."""
    scanners: dict[str, Scanner] = {}
    url, key, library = env.get("KAVITA_URL"), env.get("KAVITA_API_KEY"), env.get("KAVITA_LIBRARY_ID")
    if url and key and library and library.isdigit():
        kavita = httpx.Client(base_url=url.rstrip("/"), timeout=10)
        scanners["Kavita"] = lambda: scan_kavita(kavita, key, int(library))
    return scanners
