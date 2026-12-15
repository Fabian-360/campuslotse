# ki.py
# CampusLotse – KI-Assistent (Bauschritt 6)
# Anbindung an SAIA API der GWDG

import json
import datetime
import base64
import urllib.request
import urllib.error
import re
import os
from wissensbasis import alle_fragen

# Füllwörter zum Filtern
FUELLWOERTER = {
    "ich", "du", "er", "sie", "es", "wir", "ihr", "der", "die", "das",
    "dem", "den", "des", "ein", "eine", "einem", "einen", "eines",
    "wie", "was", "wer", "wo", "wann", "warum", "welche", "welcher",
    "welches", "welchen", "welchem", "kann", "ist", "sind", "bin", "bist",
    "seid", "waren", "war", "werden", "wird", "wurde", "wurden", "habe",
    "hat", "haben", "hatte", "hatten", "mit", "für", "bei", "über", "unter",
    "zwischen", "durch", "an", "auf", "in", "aus", "von", "zu", "nach",
    "vor", "seit", "ohne", "um", "gegen", "entlang", "neben"
}

# Krisenbegriffe für automatische Erkennung (erweitert)
KRISEN_BEGRIFFE = [
    "suizid", "selbstmord", "umbringen", "nicht mehr leben", "sterben will",
    "mich töten", "ritzen", "selbstverletz", "keinen ausweg", "will nicht mehr",
    "lebensmüde", "nicht mehr da sein", "mich verletzen", "mir etwas antun",
    "will sterben", "hoffnungslos"
]

# SAIA API Konfiguration
SAIA_BASE_URL = "https://chat-ai.academiccloud.de/v1"
SAIA_MODELL_DEFAULT = "qwen3-30b-a3b-instruct-2507"

# System-Anweisung für die KI
SYSTEM_ANWEISUNG = """Du bist CampusLotse, ein Assistent für Studierende der Leuphana Universität Lüneburg. Du antwortest ausschließlich auf Grundlage der mitgelieferten geprüften Einträge. Erfinde keine Fakten, Fristen, Beträge, Telefonnummern oder Links. Wenn die Einträge die Frage nicht beantworten, sag das ehrlich und empfiehl das Infoportal der Leuphana oder die passende Beratungsstelle aus den Einträgen. Antworte auf Deutsch, in Du-Form, freundlich, klar und kurz (höchstens 150 Wörter), als reiner Text ohne Markdown. Wenn jemand von einer Krise, Suizidgedanken oder Selbstverletzung schreibt: Reagiere einfühlsam, nenne die TelefonSeelsorge (0800 111 0 111 oder 0800 111 0 222, kostenlos, rund um die Uhr), bei akuter Gefahr den Notruf 112 und die Psychologische Beratung des Studierendenwerks. Erstelle zusätzlich eine anonyme Zusammenfassung: themen (nur aus der vorgegebenen Liste), höchstens 3 kurze neutrale stichworte und eine neutral formulierte kernfrage. Die Zusammenfassung darf KEINE persönlichen Angaben enthalten. Gib NUR dieses JSON zurück: {"antwort": "...", "verwendete_ids": [...], "themen": [...], "stichworte": [...], "kernfrage": "..."}"""

# Gültige Themen-Kurznamen
GUELTIGE_THEMEN = [
    "studienorganisation", "pruefungen", "studienfinanzierung", "bafoeg",
    "stipendien", "wohnen", "beratung", "beruf", "campusleben", "soziales", "campus"
]

def wort_stamm(wort, laenge=6):
    """
    Gibt den Wortstamm zurück (erste N Buchstaben).
    Bei kürzeren Wörtern das ganze Wort.
    """
    return wort[:laenge] if len(wort) >= laenge else wort

def finde_kontext(frage):
    """
    Finde passende Fragen aus der Wissensbasis für die gegebene Frage.
    Verwendet Wortstamm-Vergleich (erste 6 Buchstaben) für bessere Treffer.
    """
    # Frage bereinigen
    frage = frage.lower()
    frage = re.sub(r'[^\w\s]', '', frage)  # Satzzeichen entfernen
    worte = frage.split()
    
    # Füllwörter und kurze Wörter entfernen, Wortstämme extrahieren
    relevante_staemme = set()
    for w in worte:
        if w not in FUELLWOERTER and len(w) >= 4:
            relevante_staemme.add(wort_stamm(w))
    
    if not relevante_staemme:
        return []
    
    # Alle Fragen laden
    alle_fragen_liste = alle_fragen()
    
    # Punkte für jede Frage berechnen
    punkte_liste = []
    for f in alle_fragen_liste:
        punkte = 0
        
        # Fragetext prüfen (doppelt zählen)
        fragetext = f.get('frage', '').lower()
        fragetext_staemme = set(wort_stamm(w) for w in re.sub(r'[^\w\s]', '', fragetext).split())
        punkte += len(relevante_staemme & fragetext_staemme) * 2
        
        # Antworttext prüfen (einfach zählen)
        antworttext = ""
        for block in f.get('antwort', []):
            if block.get('typ') == 'absatz':
                antworttext += block.get('text', '') + " "
            elif block.get('typ') in ('liste', 'nummeriert'):
                for punkt in block.get('punkte', []):
                    antworttext += punkt + " "
        
        antworttext_staemme = set(wort_stamm(w) for w in re.sub(r'[^\w\s]', '', antworttext).split())
        punkte += len(relevante_staemme & antworttext_staemme)
        
        if punkte > 0:
            punkte_liste.append((punkte, f))
    
    # Sortieren nach Punkten (absteigend), max. 5 Ergebnisse
    punkte_liste.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in punkte_liste[:5]]

def krise_erkannt(text):
    """
    Prüft, ob eine Krise erkannt wurde.
    True, wenn eines der Begriffe im Text vorkommt (kleingeschrieben).
    """
    text = text.lower()
    for begriff in KRISEN_BEGRIFFE:
        if begriff in text:
            return True
    return False

def frage_ki(frage, kontext):
    """
    Fragt die SAIA API an.
    Gibt bei Erfolg ein dict zurück:
      {antwort, verwendete_ids, themen, stichworte, kernfrage}
    Bei Fehler: None
    """
    # Kontext als Text vorbereiten
    kontext_text = ""
    for f in kontext:
        kontext_text += f"Frage-ID: {f['id']}\n"
        kontext_text += f"Frage: {f['frage']}\n"
        antwort_text = ""
        for block in f.get('antwort', []):
            if block.get('typ') == 'absatz':
                antwort_text += block.get('text', '') + " "
            elif block.get('typ') in ('liste', 'nummeriert'):
                for punkt in block.get('punkte', []):
                    antwort_text += punkt + " "
        kontext_text += f"Antwort: {antwort_text}\n"
        kontext_text += f"Quellen: {[q.get('titel', '') for q in f.get('quellen', [])]}\n\n"
    
    # API-Key aus Umgebungsvariablen
    api_key = os.getenv('SAIA_API_KEY')
    if not api_key:
        return None
    
    # Modell aus Umgebungsvariablen oder Default
    modell = os.getenv('SAIA_MODELL', SAIA_MODELL_DEFAULT)
    
    # Prompt vorbereiten
    prompt = f"Frage: {frage}\n\nGeprüfte Einträge:\n{kontext_text}"
    
    # Request vorbereiten
    data = {
        "model": modell,
        "messages": [
            {"role": "system", "content": SYSTEM_ANWEISUNG},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2
    }
    
    try:
        req = urllib.request.Request(
            f"{SAIA_BASE_URL}/chat/completions",
            data=json.dumps(data).encode('utf-8'),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            method="POST"
        )
        
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            
            # Antwort extrahieren
            antwort = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            
            # JSON aus Antwort extrahieren (eventuelle ```json-Zäune entfernen)
            json_match = re.search(r'\{.*\}', antwort, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                try:
                    ergebnis = json.loads(json_str)
                    return {
                        'antwort': ergebnis.get('antwort', ''),
                        'verwendete_ids': ergebnis.get('verwendete_ids', []),
                        'themen': ergebnis.get('themen', []),
                        'stichworte': ergebnis.get('stichworte', []),
                        'kernfrage': ergebnis.get('kernfrage', '')
                    }
                except json.JSONDecodeError:
                    return None
            else:
                return None
                
    except urllib.error.HTTPError:
        return None
    except Exception:
        return None

def pruefe_ki_ergebnis(ergebnis, kontext):
    """
    Prüft das Ergebnis der KI und macht es robust.
    Erwartet ein dict von frage_ki().
    Gibt bereinigtes dict zurück oder None bei Fehler.
    """
    if not ergebnis or not isinstance(ergebnis, dict):
        return None
    
    # Antwort: str, None wird ""
    antwort = ergebnis.get('antwort', '')
    antwort = str(antwort) if antwort else ''
    
    # verwendete_ids: nur Liste, Einträge als str
    verwendete_ids = ergebnis.get('verwendete_ids', [])
    if not isinstance(verwendete_ids, list):
        verwendete_ids = []
    else:
        verwendete_ids = [str(id) for id in verwendete_ids]
    
    # Nur IDs behalten die im Kontext waren
    kontext_ids = [f['id'] for f in kontext]
    verwendete_ids = [id for id in verwendete_ids if id in kontext_ids]
    
    # themen: nur Liste, Einträge als str, nur gültige
    themen = ergebnis.get('themen', [])
    if not isinstance(themen, list):
        themen = []
    else:
        themen = [str(t) for t in themen if str(t) in GUELTIGE_THEMEN]
    
    # stichworte: nur Liste, max 3, je max 30 Zeichen
    stichworte = ergebnis.get('stichworte', [])
    if not isinstance(stichworte, list):
        stichworte = []
    else:
        stichworte = [str(s)[:30] for s in stichworte[:3]]
    
    # kernfrage: str, None wird "", max 200 Zeichen
    kernfrage = ergebnis.get('kernfrage', '')
    kernfrage = str(kernfrage) if kernfrage else ''
    if len(kernfrage) > 200:
        kernfrage = kernfrage[:200]
    
    return {
        'antwort': antwort,
        'verwendete_ids': verwendete_ids,
        'themen': themen,
        'stichworte': stichworte,
        'kernfrage': kernfrage
    }

def speichere_anfrage(datensatz):
    """
    Speichert die Anfrage in GitHub.
    Gibt True/False zurück.
    """
    # Umgebungsvariablen aus Render
    token = os.getenv('GITHUB_DATEN_TOKEN')
    repo = os.getenv('GITHUB_DATEN_REPO')
    
    if not token or not repo:
        return False
    
    # Dateiname: anfragen/JJJJ-MM-TT/<antwort_id>.json
    datum = datensatz['datum']
    dateiname = f"anfragen/{datum}/{datensatz['antwort_id']}.json"
    
    # JSON als String
    json_string = json.dumps(datensatz, ensure_ascii=False)
    
    # Base64-Encodierung
    content_base64 = base64.b64encode(json_string.encode('utf-8')).decode('utf-8')
    
    # GitHub API URL
    api_url = f"https://api.github.com/repos/{repo}/contents/{dateiname}"
    
    # Request vorbereiten
    data = {
        "message": f"KI-Anfrage {datensatz['antwort_id']} gespeichert",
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
            
    except urllib.error.HTTPError:
        return False
    except Exception:
        return False
