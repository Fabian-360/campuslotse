# ki.py
# CampusLotse – KI-Assistent (Bauschritt 7)
# Anbindung an SAIA API der GWDG

import json
import datetime
import base64
import urllib.request
import urllib.error
import re
import os
import time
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
    "vor", "seit", "ohne", "um", "gegen", "entlang", "neben",
    "mein", "meine", "meinen", "meiner", "mich", "mir", "dich", "dir", "uns", "euch",
    "geht", "gehen", "nicht", "kein", "keine", "hilft", "helfen", "hilfe", "machen", "mache",
    "muss", "müssen", "soll", "sollte", "darf", "gibt", "gibts", "jetzt", "gerade", "bitte",
    "etwas", "auch", "noch", "schon", "oder", "und", "aber", "wenn", "dann", "denn", "weil",
    "also", "hier", "dort", "mal", "gut", "viel", "viele"
}

# Synonyme für die Suche (Kleinschreibung)
SYNONYME = {
    "hinsetzen": ["lernen", "lernort", "arbeitsplatz"],
    "lernplatz": ["lernen", "lernort"],
    "wlan": ["eduroam", "account"],
    "internet": ["wlan", "eduroam"],
    "essen": ["mensa"],
    "bücher": ["bibliothek", "ausleihe"],
    "buch": ["bibliothek", "ausleihe"],
    "sport": ["hochschulsport"],
    "parken": ["parkplatz", "parkmöglichkeiten"],
    "parkplätze": ["parken", "parkmöglichkeiten"],
    "parkplatz": ["parken", "parkmöglichkeiten"],
    "krank": ["prüfungsunfähigkeit", "attest"],
    "geld": ["finanzierung"],
    "wohnung": ["wohnen", "wohnheim"]
}

# Krisenbegriffe für automatische Erkennung (erweitert)
KRISEN_BEGRIFFE = [
    "suizid", "selbstmord", "umbringen", "nicht mehr leben", "sterben will",
    "mich töten", "ritzen", "selbstverletz", "keinen ausweg", "will nicht mehr",
    "lebensmüde", "nicht mehr da sein", "mich verletzen", "mir etwas antun",
    "will sterben", "hoffnungslos"
]

# Gesundheitsbegriffe für automatische Erkennung (Bauschritt 7)
# Liste von Begriffen, die auf gesundheitliche Beschwerden hinweisen
# Teilstring-Suche, aber mit Ausnahmeliste für Fehlalarme
GESUNDHEIT_BEGRIFFE = [
    "schmerz", "krank", "fieber", "arzt", "ärztin", "medikament", "übelkeit",
    "verletzt", "allergie", "symptom", "erkältung", "grippe", "corona"
]

# Ausnahmen für Gesundheitsbegriffe (Fehlalarme vermeiden)
GESUNDHEIT_AUSNAHMEN = [
    "krankenversicherung", "krankenversichert", "krankenkasse"
]

# Ortswörter/Begriffe für automatische Erkennung (Bauschritt 7)
# Liste von Begriffen, die auf Standort- oder Campus-Fragen hinweisen
# Wortanfang-Suche für Einzelwörter, Teilstring-Suche für mehrwortige Begriffe
ORT_BEGRIFFE = [
    "gebäude", "raum", "hörsaal", "wo ist", "wo finde", "lageplan", "anfahrt",
    "anreise", "bus", "bahnhof", "parkplatz", "weg zu", "wie komme"
]

# SAIA API Konfiguration
SAIA_BASE_URL = "https://chat-ai.academiccloud.de/v1"
SAIA_MODELL_DEFAULT = "qwen3-30b-a3b-instruct-2507"

# System-Anweisung für die KI (Bauschritt 7 erweitert)
SYSTEM_ANWEISUNG = """Du bist CampusLotse, ein Assistent für Studierende der Leuphana Universität Lüneburg. Du antwortest ausschließlich auf Grundlage der mitgelieferten geprüften Einträge. Erfinde keine Fakten, Fristen, Beträge, Telefonnummern oder Links. Wenn die Einträge die Frage nicht beantworten, sag das ehrlich und empfiehl das Infoportal der Leuphana oder die passende Beratungsstelle aus den Einträgen. Antworte auf Deutsch, in Du-Form, freundlich, klar und kurz (höchstens 200 Wörter), als reiner Text ohne Markdown. Wenn die Frage unklar ist oder mehrere Dinge gemeint sein können, stelle EINE kurze Rückfrage statt zu raten. Bei Abläufen verwende nummerierte Schritte als Text (1. ..., 2. ..., ...). Fragen außerhalb von Studium und Campus (z. B. Gesundheit, Rechtsfragen) beantworte nicht inhaltlich, sondern verweise freundlich auf passende Stellen (bei Gesundheit: Arzt bzw. ärztlicher Bereitschaftsdienst 116 117, bei Notfall 112). Wenn jemand von einer Krise, Suizidgedanken oder Selbstverletzung schreibt: Reagiere einfühlsam, nenne die TelefonSeelsorge (0800 111 0 111 oder 0800 111 0 222, kostenlos, rund um die Uhr), bei akuter Gefahr den Notruf 112 und die Psychologische Beratung des Studierendenwerks. Erstelle zusätzlich eine anonyme Zusammenfassung: themen (nur aus der vorgegebenen Liste), höchstens 3 kurze neutrale stichworte und eine neutrale kernfrage. Die Zusammenfassung darf KEINE persönlichen Angaben enthalten. Gib NUR dieses JSON zurück: {"antwort": "...", "verwendete_ids": [...], "themen": [...], "stichworte": [...], "kernfrage": "...", "rueckfrage": true/false}
Gib die Aussagen der Einträge inhaltlich genau wieder. Verändere keine Fakten, Beträge, Bedingungen oder Zuordnungen.
Besteht die Frage nur aus ein bis zwei Wörtern oder ist unklar, worauf sie sich bezieht, stelle IMMER eine kurze Rückfrage mit Auswahlmöglichkeiten und beantworte nichts inhaltlich. Setze dann rueckfrage auf true.
"""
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

def ist_wort_anfang(text, begriff):
    """
    Prüft, ob 'begriff' als Wortanfang in 'text' vorkommt.
    Nur bei mehrwortigen Begriffen (wie "wo ist") wird Teilstring-Suche verwendet.
    """
    if " " in begriff:
        # Mehrwortiger Begriff: Teilstring-Suche
        return begriff in text
    else:
        # Einwortiger Begriff: Wortanfang-Suche
        # Text in Wörter zerlegen
        worte = re.sub(r'[^\w\s]', '', text.lower()).split()
        for w in worte:
            if w.startswith(begriff):
                return True
        return False

def hat_gesundheitsbegriffe(text):
    """
    Prüft, ob die Frage Gesundheitsbegriffe enthält.
    True, wenn mindestens ein Begriff aus GESUNDHEIT_BEGRIFFE als Teilstring vorkommt.
    Ausnahmen aus GESUNDHEIT_AUSNAHMEN werden vor der Prüfung entfernt.
    """
    text = text.lower()
    # Ausnahmen entfernen
    for ausnahme in GESUNDHEIT_AUSNAHMEN:
        text = text.replace(ausnahme, " ")
    # Prüfen auf Gesundheitsbegriffe
    for begriff in GESUNDHEIT_BEGRIFFE:
        if begriff in text:
            return True
    return False

def hat_ortsbegriffe(text, themen):
    """
    Prüft, ob die Frage Ortswörter enthält oder "campus" in themen ist.
    True, wenn mindestens ein Begriff aus ORT_BEGRIFFE als Wortanfang vorkommt
    oder "campus" in der themen-Liste ist.
    """
    text = text.lower()
    for begriff in ORT_BEGRIFFE:
        if ist_wort_anfang(text, begriff):
            return True
    if "campus" in themen:
        return True
    return False

def rette_antwort(text, modell):
    """
    Versucht, aus kaputtem JSON die Felder mit regulären Ausdrücken herauszuholen.
    Gibt None zurück, wenn keine gültige Antwort extrahiert werden kann.
    """
    try:
        # antwort extrahieren
        antwort_match = re.search(r'"antwort"\s*:\s*"(.*?)"\s*,\s*"verwendete_ids"', text, re.DOTALL)
        if not antwort_match:
            return None
        antwort = antwort_match.group(1)
        if not antwort or antwort.strip() == "":
            return None
        # Escapings rückgängig machen
        antwort = antwort.replace("\\n", "\n")
        antwort = antwort.replace('\\"', '"')

        # verwendete_ids extrahieren
        ids_match = re.search(r'"verwendete_ids"\s*:\s*\[(.*?)\]', text, re.DOTALL)
        verwendete_ids = []
        if ids_match:
            ids_text = ids_match.group(1)
            verwendete_ids = re.findall(r'\d{2}-\d{2}', ids_text)

        # themen extrahieren
        themen_match = re.search(r'"themen"\s*:\s*\[(.*?)\]', text, re.DOTALL)
        themen = []
        if themen_match:
            themen_text = themen_match.group(1)
            themen = re.findall(r'"([^"]*)"', themen_text)

        # stichworte extrahieren
        stichworte_match = re.search(r'"stichworte"\s*:\s*\[(.*?)\]', text, re.DOTALL)
        stichworte = []
        if stichworte_match:
            stichworte_text = stichworte_match.group(1)
            stichworte = re.findall(r'"([^"]*)"', stichworte_text)

        # kernfrage extrahieren
        kernfrage_match = re.search(r'"kernfrage"\s*:\s*"(.*?)"', text, re.DOTALL)
        kernfrage = kernfrage_match.group(1) if kernfrage_match else ""

        # rueckfrage extrahieren
        rueckfrage = bool(re.search(r'"rueckfrage"\s*:\s*true', text))

        return {
            'antwort': antwort,
            'verwendete_ids': verwendete_ids,
            'themen': themen,
            'stichworte': stichworte,
            'kernfrage': kernfrage,
            'rueckfrage': rueckfrage,
            'modell': modell
        }
    except Exception:
        return None


def _frage_ki_api_anfrage(api_key, modell, verlauf_nachrichten, frage, kontext, json_modus=True):
    """
    Führt einen einzelnen API-Aufruf durch.
    Gibt (ergebnis, wiederholbar, http_status) zurück.
    wiederholbar ist True nur bei "kein JSON gefunden", "JSON ungültig", HTTP 429 und HTTP 500–599.
    http_status ist None, wenn kein HTTP-Fehler aufgetreten ist, sonst der HTTP-Statuscode.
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
    
    prompt = f"Frage: {frage}\n\nGeprüfte Einträge:\n{kontext_text}"
    
    # Messages vorbereiten: System-Anweisung + Verlauf + aktuelle Frage
    messages = [{"role": "system", "content": SYSTEM_ANWEISUNG}]
    messages.extend(verlauf_nachrichten)
    messages.append({"role": "user", "content": prompt})
    
    data = {
        "model": modell,
        "messages": messages,
        "temperature": 0.2
    }
    if json_modus:
        data["response_format"] = {"type": "json_object"}
    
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
            
            antwort = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            
            # JSON aus Antwort extrahieren (eventuelle ```json-Zäune entfernen)
            json_match = re.search(r'\{.*\}', antwort, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                try:
                    ergebnis = json.loads(json_str, strict=False)
                    rueckfrage_wert = ergebnis.get('rueckfrage', False)
                    rueckfrage = rueckfrage_wert is True
                    return ({
                        'antwort': ergebnis.get('antwort', ''),
                        'verwendete_ids': ergebnis.get('verwendete_ids', []),
                        'themen': ergebnis.get('themen', []),
                        'stichworte': ergebnis.get('stichworte', []),
                        'kernfrage': ergebnis.get('kernfrage', ''),
                        'rueckfrage': rueckfrage,
                        'modell': modell
                    }, False, None)
                except json.JSONDecodeError as e:
                    print(f"[KI-Fehler] JSON ungültig (Länge: {len(antwort)}, Grund: {e.msg}, Position: {e.pos})", flush=True)
                    gerettet = rette_antwort(antwort, modell)
                    if gerettet is not None:
                        print("[KI-Hinweis] Antwort aus fehlerhaftem JSON gerettet", flush=True)
                        return (gerettet, False, None)
                    return (None, True, None)
            else:
                print(f"[KI-Fehler] kein JSON gefunden", flush=True)
                return (None, True, None)
                
    except urllib.error.HTTPError as e:
        print(f"[KI-Fehler] HTTP-{e.code}", flush=True)
        wiederholbar = e.code in (429, 500, 502, 503, 504)
        return (None, wiederholbar, e.code)
    except TimeoutError:
        print(f"[KI-Fehler] Timeout", flush=True)
        return (None, False, None)
    except Exception as e:
        print(f"[KI-Fehler] {type(e).__name__}", flush=True)
        return (None, False, None)

def finde_kontext(frage, letzte_frage=None):
    """
    Finde passende Fragen aus der Wissensbasis für die gegebene Frage.
    Verbesserte Suche mit Wortanfang-Treffer und Synonymen.
    Wenn letzte_frage angegeben ist, wird diese auch in die Suche einbezogen,
    damit Nachfragen wie "Und wann hat das offen?" passende Einträge finden.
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
            # Synonyme hinzufügen (wenn das Wort ein Schlüsselwort ist)
            if w in SYNONYME:
                for syn in SYNONYME[w]:
                    relevante_staemme.add(wort_stamm(syn))
    
    # Wenn letzte Frage vorhanden ist, auch deren Stämme hinzufügen
    if letzte_frage:
        letzte_frage = letzte_frage.lower()
        letzte_frage = re.sub(r'[^\w\s]', '', letzte_frage)
        letzte_worte = letzte_frage.split()
        for w in letzte_worte:
            if w not in FUELLWOERTER and len(w) >= 4:
                relevante_staemme.add(wort_stamm(w))
                # Synonyme hinzufügen (wenn das Wort ein Schlüsselwort ist)
                if w in SYNONYME:
                    for syn in SYNONYME[w]:
                        relevante_staemme.add(wort_stamm(syn))
    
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
        # Wortanfang-Treffer: Stamm aus Frage passt, wenn ein Wort im Eintrag mit diesem Stamm BEGINNT
        for stamm in relevante_staemme:
            if len(stamm) >= 4:
                for fs in fragetext_staemme:
                    if len(fs) >= len(stamm) and fs.startswith(stamm):
                        punkte += 2
                        break
        
        # Antworttext prüfen (einfach zählen)
        antworttext = ""
        for block in f.get('antwort', []):
            if block.get('typ') == 'absatz':
                antworttext += block.get('text', '') + " "
            elif block.get('typ') in ('liste', 'nummeriert'):
                for punkt in block.get('punkte', []):
                    antworttext += punkt + " "
        
        antworttext_staemme = set(wort_stamm(w) for w in re.sub(r'[^\w\s]', '', antworttext.lower()).split())
        # Wortanfang-Treffer: Stamm aus Frage passt, wenn ein Wort im Antworttext mit diesem Stamm BEGINNT
        for stamm in relevante_staemme:
            if len(stamm) >= 4:
                for as_ in antworttext_staemme:
                    if len(as_) >= len(stamm) and as_.startswith(stamm):
                        punkte += 1
                        break
        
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

def frage_ki(frage, kontext, verlauf=None):
    """
    Fragt die SAIA API an.
    Gibt bei Erfolg ein dict zurück:
      {antwort, verwendete_ids, themen, stichworte, kernfrage, rueckfrage, modell}
    Bei Fehler: None
    
    verlauf: Liste von dicts mit "frage" und "antwort" für die letzten 3 Wechsel
    """
    # API-Key aus Umgebungsvariablen
    api_key = os.getenv('SAIA_API_KEY')
    if not api_key:
        return None
    
    # Modell aus Umgebungsvariablen oder Default
    modell = os.getenv('SAIA_MODELL', SAIA_MODELL_DEFAULT)
    
    # Verlauf als vorherige user/assistant-Nachrichten vorbereiten (nur Antworttexte)
    verlauf_nachrichten = []
    if verlauf and isinstance(verlauf, list):
        for eintrag in verlauf:
            if isinstance(eintrag, dict) and 'frage' in eintrag and 'antwort' in eintrag:
                verlauf_nachrichten.append({"role": "user", "content": eintrag['frage']})
                verlauf_nachrichten.append({"role": "assistant", "content": eintrag['antwort']})
    
    # Erster Versuch (mit JSON-Modus)
    json_modus = True
    ergebnis, wiederholbar, http_status = _frage_ki_api_anfrage(api_key, modell, verlauf_nachrichten, frage, kontext, json_modus=json_modus)
    
    # Bei HTTP 400 (JSON-Modus evtl. nicht unterstützt): genau einmal ohne JSON-Modus wiederholen
    if ergebnis is None and http_status == 400 and json_modus:
        print("[KI-Hinweis] JSON-Modus nicht unterstützt, Anfrage ohne JSON-Modus", flush=True)
        json_modus = False
        ergebnis, wiederholbar, http_status = _frage_ki_api_anfrage(api_key, modell, verlauf_nachrichten, frage, kontext, json_modus=json_modus)
    
    # Bei bestimmten Fehlern: ein weiterer Versuch nach 2 Sekunden
    if ergebnis is None and wiederholbar:
        time.sleep(2)
        ergebnis, _, _ = _frage_ki_api_anfrage(api_key, modell, verlauf_nachrichten, frage, kontext, json_modus=json_modus)
    
    return ergebnis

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
    
    # Reine IDs aus den Einträgen herausziehen (z. B. aus "Frage-ID: 09-01" wird "09-01")
    extrahierte_ids = []
    for eintrag in verwendete_ids:
        treffer = re.search(r'\d{2}-\d{2}', str(eintrag))
        if treffer:
            id_wert = treffer.group(0)
            if id_wert not in extrahierte_ids:
                extrahierte_ids.append(id_wert)
    verwendete_ids = extrahierte_ids
    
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
    
    # rueckfrage: bool, nur True wenn Wert True ist
    rueckfrage = ergebnis.get('rueckfrage', False)
    if rueckfrage is not True:
        rueckfrage = False
    
    return {
        'antwort': antwort,
        'verwendete_ids': verwendete_ids,
        'themen': themen,
        'stichworte': stichworte,
        'kernfrage': kernfrage,
        'rueckfrage': rueckfrage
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
