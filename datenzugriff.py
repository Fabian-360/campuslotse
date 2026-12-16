# datenzugriff.py
# CampusLotse – Zugriff auf GitHub-Daten-Repo (Bauschritt 9–11)
# Lese- und Schreibfunktionen für private Daten über GitHub REST API (urllib)

import json
import base64
import urllib.request
import urllib.error
import os
import time
import concurrent.futures


# Globale Konstanten
GITHUB_API_BASE = "https://api.github.com"
CACHE = {}  # Zwischenspeicher: {pfad: (daten, timestamp)}
CACHE_DAUER = 300  # 5 Minuten in Sekunden
DATEI_CACHE = {}  # Dauerhafter Cache für JSON-Dateien (Pfad -> Inhalt)


def _get_repo_info():
    """
    Liefert Token und Repo-Name aus Umgebungsvariablen.
    Gibt (token, repo) oder (None, None) zurück.
    """
    token = os.getenv('GITHUB_DATEN_TOKEN')
    repo = os.getenv('GITHUB_DATEN_REPO')
    if not token or not repo:
        return None, None
    return token, repo


def _github_request(url, method="GET", data=None, timeout=10):
    """
    Führt einen GitHub API-Request aus.
    Gibt den JSON-Response als dict zurück oder None bei Fehler.
    """
    token, repo = _get_repo_info()
    if not token:
        return None

    try:
        headers = {
            "Authorization": f"token {token}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github.v3+json"
        }

        if data is not None:
            data_bytes = json.dumps(data).encode('utf-8')
        else:
            data_bytes = None

        req = urllib.request.Request(
            url,
            data=data_bytes,
            headers=headers,
            method=method
        )

        with urllib.request.urlopen(req, timeout=timeout) as response:
            if response.status == 200:
                return json.loads(response.read().decode('utf-8'))
            return None

    except urllib.error.HTTPError:
        return None
    except Exception:
        return None


def speichere_json(pfad, daten):
    """
    Speichert JSON-Daten unter dem angegebenen Pfad im GitHub-Repo.
    Gibt True bei Erfolg, False bei Fehler zurück.
    """
    token, repo = _get_repo_info()
    if not token:
        return False

    # URL vorbereiten
    api_url = f"{GITHUB_API_BASE}/repos/{repo}/contents/{pfad}"

    # JSON als String und base64 encodieren
    json_string = json.dumps(daten, ensure_ascii=False)
    content_base64 = base64.b64encode(json_string.encode('utf-8')).decode('utf-8')

    # Request vorbereiten (PUT für Erstellen/Überschreiben)
    data = {
        "message": f"Daten für {pfad} gespeichert",
        "content": content_base64,
        "branch": "main"
    }

    try:
        req = urllib.request.Request(
            api_url,
            data=json.dumps(data).encode('utf-8'),
            headers={
                "Authorization": f"token {token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github.v3+json"
            },
            method="PUT"
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            # Cache leeren, damit neue Daten sofort sichtbar sind
            cache_leeren()
            return response.status == 201

    except urllib.error.HTTPError:
        return False
    except Exception:
        return False


def liste_dateien(praefix):
    """
    Liefert alle Dateipfade unter dem angegebenen Präfix, die .json sind.
    Gibt eine Liste von Strings zurück (z. B. ["anfragen/2026-12-15/abc.json"]).
    Bei Fehler: leere Liste.
    """
    token, repo = _get_repo_info()
    if not token:
        return []

    # URL für Tree-Abfrage (nur "blobs", rekursiv)
    url = f"{GITHUB_API_BASE}/repos/{repo}/git/trees/main?recursive=1"

    try:
        result = _github_request(url, timeout=10)
        if not result or 'tree' not in result:
            return []

        dateien = []
        for eintrag in result['tree']:
            if eintrag.get('type') == 'blob' and eintrag.get('path', '').endswith('.json'):
                path = eintrag['path']
                if path.startswith(praefix):
                    dateien.append(path)

        return dateien

    except Exception:
        return []


def lade_json(pfad):
    """
    Lädt eine JSON-Datei aus dem GitHub-Repo.
    Gibt den Inhalt als dict zurück oder None bei Fehler.
    """
    token, repo = _get_repo_info()
    if not token:
        return None

    # URL für Content-Abfrage
    url = f"{GITHUB_API_BASE}/repos/{repo}/contents/{pfad}"

    try:
        result = _github_request(url, timeout=10)
        if not result or 'content' not in result:
            return None

        # Base64 dekodieren
        content_base64 = result['content']
        content_bytes = base64.b64decode(content_base64)
        content_str = content_bytes.decode('utf-8')

        return json.loads(content_str)

    except Exception:
        return None


def lade_alle(praefix):
    """
    Liefert alle JSON-Dateien unter dem Präfix als Liste von dicts.
    Nutzt einen einfachen In-Memory-Cache für 5 Minuten.
    Gibt eine Liste von dicts zurück.
    """
    # Cache-Prüfung
    if praefix in CACHE:
        daten, timestamp = CACHE[praefix]
        if time.time() - timestamp < CACHE_DAUER:
            return daten

    # Dateiliste holen
    dateien = liste_dateien(praefix)
    if not dateien:
        CACHE[praefix] = ([], time.time())
        return []

    # Alle Dateien laden (nur neue Dateien parallel)
    neue_pfade = [pfad for pfad in dateien if pfad not in DATEI_CACHE]
    if neue_pfade:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            ergebnisse = list(executor.map(lade_json, neue_pfade))
        for pfad, daten in zip(neue_pfade, ergebnisse):
            if daten is not None:
                DATEI_CACHE[pfad] = daten
    alle_daten = [DATEI_CACHE[pfad] for pfad in dateien if pfad in DATEI_CACHE]

    # In Cache speichern
    CACHE[praefix] = (alle_daten, time.time())

    return alle_daten


def cache_leeren():
    """
    Leert den internen Cache.
    """
    global CACHE
    CACHE = {}
