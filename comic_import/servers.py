"""Après un import : demande à Kavita de rescanner la bibliothèque Comics,
pour que les nouveaux tomes apparaissent tout de suite (sinon : scan périodique)."""
import os
from collections.abc import Callable, Mapping

import httpx

Scanner = Callable[[], None]


def scan_kavita(client: httpx.Client, api_key: str, library_id: int) -> None:
    r = client.post("/api/plugin/authenticate", params={"apiKey": api_key, "pluginName": "comic-import"})
    r.raise_for_status()
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    client.post("/api/library/scan", params={"libraryId": library_id}, headers=headers).raise_for_status()


def trigger_scans(scanners: dict[str, Scanner]) -> list[str]:
    messages = []
    for name, scan in scanners.items():
        try:
            scan()
            messages.append(f"{name} : scan lancé")
        except httpx.HTTPStatusError as e:  # le message httpx contient l'URL (et donc la clé Kavita)
            messages.append(f"{name} : scan impossible (HTTP {e.response.status_code})")
        except Exception as e:
            messages.append(f"{name} : scan impossible ({type(e).__name__})")
    return messages


def default_scanners(env: Mapping[str, str] = os.environ) -> dict[str, Scanner]:
    """Kavita est rescanné si KAVITA_URL, KAVITA_API_KEY et KAVITA_LIBRARY_ID sont définis ; sinon rien."""
    scanners: dict[str, Scanner] = {}
    url, key, library = env.get("KAVITA_URL"), env.get("KAVITA_API_KEY"), env.get("KAVITA_LIBRARY_ID")
    if url and key and library and library.isdigit():
        kavita = httpx.Client(base_url=url.rstrip("/"), timeout=10)
        scanners["Kavita"] = lambda: scan_kavita(kavita, key, int(library))
    return scanners
