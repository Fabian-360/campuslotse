# wissensbasis.py
# CampusLotse – Wissensbasis-Logik (Bauschritt 4)
# Lädt JSON-Dateien, sammelt Quellen, durchsucht Fragen

import json
import os
from flask import current_app
from urllib.parse import unquote

def lesbare_url(url):
    decoded = unquote(url)
    for prefix in ['https://', 'http://', 'www.']:
        while decoded.startswith(prefix):
            decoded = decoded[len(prefix):]
    if decoded.endswith('/'):
        decoded = decoded[:-1]
    if decoded.endswith('.html'):
        decoded = decoded[:-5]
    return decoded


# Hilfsfunktion: Lädt eine einzelne JSON-Datei
def lade_json_datei(dateiname):
    """Lädt eine JSON-Datei aus dem knowledge-Verzeichnis."""
    try:
        dateipfad = os.path.join(current_app.root_path, 'knowledge', dateiname)
        with open(dateipfad, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

# Hilfsfunktion: Extrahiert alle Fragetexte (für Suche)
def extrahiere_text_fuer_suche(frage):
    """Extrahiert alle Texte aus einer Frage für die Suche."""
    text = []
    text.append(frage.get('frage', ''))
    for block in frage.get('antwort', []):
        if block.get('typ') == 'absatz':
            text.append(block.get('text', ''))
        elif block.get('typ') in ('liste', 'nummeriert'):
            for punkt in block.get('punkte', []):
                text.append(punkt)
    return ' '.join(text)

# 1. alle_fragen(): Lädt alle JSON-Dateien, gibt Liste aller Fragen zurück
def alle_fragen():
    """Lädt alle JSON-Dateien und gibt eine Liste aller Fragen zurück."""
    fragen_liste = []
    themen = [
        ("Studienorganisation", "studienorganisation"),
        ("Prüfungen", "pruefungen"),
        ("Studienfinanzierung", "studienfinanzierung"),
        ("BAföG", "bafoeg"),
        ("Stipendien", "stipendien"),
        ("Wohnen", "wohnen"),
        ("Beratungsangebote", "beratung"),
        ("Beruf und Karriere", "beruf"),
        ("Campusleben", "campusleben"),
        ("Persönliche und soziale Herausforderungen", "soziales"),
        ("Campus und Orientierung", "campus"),
    ]
    
    for name, kurzname in themen:
        dateiname = f"{kurzname}.json"
        daten = lade_json_datei(dateiname)
        if daten and 'fragen' in daten:
            for frage in daten['fragen']:
                frage['kurzname'] = kurzname
                frage['thema'] = name
                fragen_liste.append(frage)
    return fragen_liste

# 2. quellen_katalog(): Sammelt alle Quellen ohne Dopplungen
def quellen_katalog():
    """Sammelt alle Quellen ohne Dopplungen."""
    quellen_dict = {}
    themen = [
        ("Studienorganisation", "studienorganisation"),
        ("Prüfungen", "pruefungen"),
        ("Studienfinanzierung", "studienfinanzierung"),
        ("BAföG", "bafoeg"),
        ("Stipendien", "stipendien"),
        ("Wohnen", "wohnen"),
        ("Beratungsangebote", "beratung"),
        ("Beruf und Karriere", "beruf"),
        ("Campusleben", "campusleben"),
        ("Persönliche und soziale Herausforderungen", "soziales"),
        ("Campus und Orientierung", "campus"),
    ]
    
    for name, kurzname in themen:
        dateiname = f"{kurzname}.json"
        daten = lade_json_datei(dateiname)
        if not daten or 'fragen' not in daten:
            continue
        for frage in daten['fragen']:
            for quelle in frage.get('quellen', []):
                url = quelle.get('url', '')
                if not url:
                    continue
                if url not in quellen_dict:
                    quellen_dict[url] = {
                        'titel': quelle.get('titel', ''),
                        'url': url,
                        'anzeige': lesbare_url(url),
                        'themen': [],
                        'frage_anzahl': 0
                    }
                if name not in quellen_dict[url]['themen']:
                    quellen_dict[url]['themen'].append(name)
                quellen_dict[url]['frage_anzahl'] += 1
    
    # In Liste umwandeln und sortieren
    quellen_liste = list(quellen_dict.values())
    for quelle in quellen_liste:
        quelle['themen'].sort()
    quellen_liste.sort(key=lambda x: x['anzeige'].lower())
    return quellen_liste

# 3. suche(suchbegriff): Durchsucht Fragetext und Antworttext
def suche(suchbegriff):
    """Durchsucht Fragetext und Antworttext. Maximal 20 Ergebnisse."""
    if not suchbegriff or not suchbegriff.strip():
        return []
    
    suchbegriff = suchbegriff.strip().lower()
    alle_fragen_liste = alle_fragen()
    treffer = []
    
    for frage in alle_fragen_liste:
        fragetext = frage.get('frage', '').lower()
        antworttext = extrahiere_text_fuer_suche(frage).lower()
        
        if suchbegriff in fragetext or suchbegriff in antworttext:
            # Treffer in Frage = höher priorisiert
            if suchbegriff in fragetext:
                prioritaet = 0
            else:
                prioritaet = 1
            
            # Kurzer Ausschnitt aus der Antwort
            antwort_ausschnitt = ""
            if suchbegriff in antworttext:
                pos = antworttext.find(suchbegriff)
                originaltext = extrahiere_text_fuer_suche(frage)
                start = max(0, pos - 50)
                end = min(len(originaltext), pos + 100)
                antwort_ausschnitt = originaltext[start:end]
                if start > 0:
                    antwort_ausschnitt = "..." + antwort_ausschnitt
                if end < len(antworttext):
                    antwort_ausschnitt = antwort_ausschnitt + "..."
            
            treffer.append({
                'frage': frage.get('frage', ''),
                'kurzname': frage.get('kurzname', ''),
                'thema': frage.get('thema', ''),
                'id': frage.get('id', ''),
                'ausschnitt': antwort_ausschnitt,
                'prioritaet': prioritaet
            })
    
    # Sortieren: Frage-Treffer zuerst, dann max. 20 Ergebnisse
    treffer.sort(key=lambda x: (x['prioritaet'], x['frage'].lower()))
    return treffer[:20]
