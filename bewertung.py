# bewertung.py
# CampusLotse – Bewertungssystem (Bauschritt 5)
# Speichert Bewertungen in GitHub, prüft Eingaben

import json
import uuid
import datetime
import base64
import urllib.request
import urllib.error
import os
from flask import current_app
from wissensbasis import alle_fragen

# Hilfsfunktion: Prüft die Eingabe vom Browser
def pruefe_eingabe(daten):
    """
    Prüft die Eingabe vom Browser.
    hilfreich, anliegen, vertrauen: jeweils ganze Zahl 1–5 oder leer.
    mindestens einer muss gesetzt sein.
    frage_id muss in der Wissensbasis existieren.
    Gibt (True, datensatz) oder (False, fehlermeldung) zurück.
    """
    # Prüfen, ob frage_id vorhanden ist
    frage_id = daten.get('frage_id', '').strip()
    if not frage_id:
        return False, "frage_id fehlt"

    # Prüfen, ob frage_id in der Wissensbasis existiert
    alle_fragen_liste = alle_fragen()
    frage_ids = [f['id'] for f in alle_fragen_liste]
    if frage_id not in frage_ids:
        return False, "frage_id existiert nicht"

    # Prüfen, ob mindestens eine Bewertung angegeben wurde
    hilfreich = daten.get('hilfreich', '').strip()
    anliegen = daten.get('anliegen', '').strip()
    vertrauen = daten.get('vertrauen', '').strip()

    if not hilfreich and not anliegen and not vertrauen:
        return False, "mindestens eine Bewertung (hilfreich, anliegen, vertrauen) muss angegeben werden"

    # Prüfen, ob Bewertungen im gültigen Bereich sind (1–5 oder leer)
    for wert, name in [(hilfreich, 'hilfreich'), (anliegen, 'anliegen'), (vertrauen, 'vertrauen')]:
        if wert:
            try:
                wert_int = int(wert)
                if wert_int < 1 or wert_int > 5:
                    return False, f"{name} muss zwischen 1 und 5 liegen"
            except ValueError:
                return False, f"{name} muss eine ganze Zahl sein"

    # Datensatz erstellen
    datensatz = {
        'id': str(uuid.uuid4()),
        'datum': datetime.datetime.utcnow().strftime('%Y-%m-%d'),
        'modus': 'themen',
        'herkunft': 'real',
        'frage_id': frage_id,
        'kurzname': daten.get('kurzname', '').strip(),  # Wird überschrieben!
        'hilfreich': int(hilfreich) if hilfreich else None,
        'anliegen': int(anliegen) if anliegen else None,
        'vertrauen': int(vertrauen) if vertrauen else None,
        'richtigkeit': None,  # WICHTIG: null (nicht 0), da es keine echte Note ist
        'version': 1
    }

    # kurzname aus Wissensbasis holen (nicht aus Browser!)
    for f in alle_fragen_liste:
        if f['id'] == frage_id:
            datensatz['kurzname'] = f['kurzname']
            break

    return True, datensatz

# Hilfsfunktion: Speichert die Bewertung in GitHub
def speichere_bewertung(datensatz):
    """
    Speichert die Bewertung in GitHub.
    Gibt True/False zurück.
    """
    # Umgebungsvariablen aus Render
    token = os.getenv('GITHUB_DATEN_TOKEN')
    repo = os.getenv('GITHUB_DATEN_REPO')

    if not token or not repo:
        return False

    # Dateiname: bewertungen/JJJJ-MM-TT/<uuid>.json
    datum = datensatz['datum']
    dateiname = f"bewertungen/{datum}/{datensatz['id']}.json"

    # JSON als String
    json_string = json.dumps(datensatz, ensure_ascii=False)

    # Base64-Encodierung
    content_base64 = base64.b64encode(json_string.encode('utf-8')).decode('utf-8')

    # GitHub API URL
    api_url = f"https://api.github.com/repos/{repo}/contents/{dateiname}"

    # Request vorbereiten
    data = {
        "message": f"Bewertung {datensatz['id']} gespeichert",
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
            return response.status == 201

    except urllib.error.HTTPError as e:
        # GitHub hat einen Fehler zurückgegeben
        return False
    except Exception:
        # Andere Fehler (z. B. Timeout, Netzwerk)
        return False
