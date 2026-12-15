# projekt.py
# CampusLotse – Projektbereich mit Login, Testlauf und Evaluations-Dashboard (Bauschritt 9–11)
# Flask-Blueprint für den geschützten Projektbereich

import json
import uuid
import datetime
import time
import csv
import io
import hmac
import os
import re
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from zoneinfo import ZoneInfo
import ki
import datenzugriff
from wissensbasis import lade_json_datei


# Blueprint erstellen
projekt_bp = Blueprint('projekt', __name__, url_prefix='/projekt')


# Hilfsfunktion: Login-Decorator
def login_erforderlich(f):
    """Decorator, der den Login für die Route erzwingt."""
    def decorated_function(*args, **kwargs):
        if not session.get('projekt'):
            # Bei JSON-Anfragen 401, sonst Redirect
            if request.path.startswith('/projekt/') and request.path != '/projekt/login':
                if request.is_json or request.path.endswith('.csv'):
                    return jsonify({"ok": False, "fehler": "Nicht authentifiziert"}), 401
                return redirect(url_for('projekt.login'))
            return redirect(url_for('projekt.login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function


# Hilfsfunktion: Testfragen laden
def lade_testfragen():
    """
    Lädt die Testfragen aus knowledge/testfragen.json.
    Gibt {"version": ..., "fragen": [...]} zurück oder None bei Fehler.
    """
    try:
        daten = lade_json_datei('testfragen.json')
        if daten and 'fragen' in daten and isinstance(daten['fragen'], list):
            return daten
        return None
    except Exception:
        return None


# Hilfsfunktion: lauf_id prüfen
def ist_gueltige_lauf_id(lauf_id):
    """
    Prüft, ob lauf_id das Format YYYY-MM-DD-8hex hat.
    """
    if not lauf_id or not isinstance(lauf_id, str):
        return False
    pattern = r'^\d{4}-\d{2}-\d{2}-[0-9a-f]{8}$'
    return bool(re.match(pattern, lauf_id))


# Route: Login-Seite (GET/POST)
@projekt_bp.route('/login', methods=['GET', 'POST'])
def login():
    """
    GET /projekt/login: Zeigt das Login-Formular an.
    POST /projekt/login: Prüft das Passwort und setzt session['projekt'] = True.
    """
    # Prüfen, ob Passwort gesetzt ist
    passwort_env = os.getenv('PROJEKT_PASSWORT')
    if not passwort_env:
        return render_template('projekt_login.html', passwort_gesetzt=False)

    if request.method == 'POST':
        # Passwort aus Formular
        passwort_eingabe = request.form.get('passwort', '')

        # Sicheren Vergleich mit hmac.compare_digest
        if hmac.compare_digest(passwort_eingabe, passwort_env):
            session['projekt'] = True
            return redirect(url_for('projekt.dashboard'))
        else:
            # Bei falschem Passwort 1 Sekunde warten
            time.sleep(1)
            return render_template('projekt_login.html', fehler="Falsches Passwort.", passwort_gesetzt=True)

    return render_template('projekt_login.html', passwort_gesetzt=True)


# Route: Logout
@projekt_bp.route('/logout')
def logout():
    """Löscht die Session und leitet auf Login um."""
    session.pop('projekt', None)
    return redirect(url_for('projekt.login'))


# Route: Cache leeren (POST)
@projekt_bp.route('/cache-leeren', methods=['POST'])
@login_erforderlich
def cache_leeren():
    """Leert den Cache und leitet zurück aufs Dashboard."""
    datenzugriff.cache_leeren()
    return redirect(url_for('projekt.dashboard'))


# Route: Dashboard (Hauptseite des Projektbereichs)
@projekt_bp.route('/')
@login_erforderlich
def dashboard():
    """
    GET /projekt: Zeigt das Evaluations-Dashboard an.
    - Echte Nutzerdaten (bewertungen/ mit herkunft "real")
    - Anonyme KI-Anfragen (anfragen/)
    - Testdaten (bewertungen/ mit herkunft "test")
    - Testläufe (testlaeufe/)
    """
    # 1. Echte Nutzerdaten laden
    bewertungen = datenzugriff.lade_alle('bewertungen/')
    real_bewertungen = [b for b in bewertungen if b.get('herkunft') == 'real']

    # Nach modus trennen
    real_themen = [b for b in real_bewertungen if b.get('modus') == 'themen']
    real_ki = [b for b in real_bewertungen if b.get('modus') == 'ki']

    # Durchschnitte berechnen (leere Werte nicht mitzählen)
    def durchschnitt_werte(liste, key):
        werte = [b.get(key) for b in liste if b.get(key) is not None]
        if not werte:
            return None
        return round(sum(werte) / len(werte), 1)

    real_themen_anzahl = len(real_themen)
    real_themen_hilfreich = durchschnitt_werte(real_themen, 'hilfreich')
    real_themen_anliegen = durchschnitt_werte(real_themen, 'anliegen')
    real_themen_vertrauen = durchschnitt_werte(real_themen, 'vertrauen')

    real_ki_anzahl = len(real_ki)
    real_ki_hilfreich = durchschnitt_werte(real_ki, 'hilfreich')
    real_ki_anliegen = durchschnitt_werte(real_ki, 'anliegen')
    real_ki_vertrauen = durchschnitt_werte(real_ki, 'vertrauen')

    # 2. Anonyme KI-Anfragen laden
    anfragen = datenzugriff.lade_alle('anfragen/')
    anfragen_anzahl = len(anfragen)

    # Themen zählen
    themen_dict = {}
    for a in anfragen:
        for t in a.get('themen', []):
            themen_dict[t] = themen_dict.get(t, 0) + 1
    themen_sortiert = sorted(themen_dict.items(), key=lambda x: x[1], reverse=True)

    # Stichworte zählen (Top 15)
    stichworte_dict = {}
    for a in anfragen:
        for s in a.get('stichworte', []):
            stichworte_dict[s] = stichworte_dict.get(s, 0) + 1
    stichworte_top15 = sorted(stichworte_dict.items(), key=lambda x: x[1], reverse=True)[:15]

    # 3. Testdaten laden
    test_bewertungen = [b for b in bewertungen if b.get('herkunft') == 'test']
    test_anzahl = len(test_bewertungen)
    test_hilfreich = durchschnitt_werte(test_bewertungen, 'hilfreich')
    test_anliegen = durchschnitt_werte(test_bewertungen, 'anliegen')
    test_vertrauen = durchschnitt_werte(test_bewertungen, 'vertrauen')
    test_richtigkeit = durchschnitt_werte(test_bewertungen, 'richtigkeit')

    # 4. Testläufe laden und nach lauf_id gruppieren
    testlaeufe = datenzugriff.lade_alle('testlaeufe/')
    testlaeufe_gruppiert = {}
    for lauf in testlaeufe:
        if isinstance(lauf, dict) and 'lauf_id' in lauf:
            lauf_id = lauf['lauf_id']
            if lauf_id not in testlaeufe_gruppiert:
                testlaeufe_gruppiert[lauf_id] = []
            testlaeufe_gruppiert[lauf_id].append(lauf)

    testlauf_liste = []
    for lauf_id, fragen in testlaeufe_gruppiert.items():
        if fragen:
            # startzeit = kleinster Wert von 'datum' aller Datensätze dieses Laufs
            startzeiten = [f.get('datum') for f in fragen if f.get('datum')]
            if startzeiten:
                startzeit = min(startzeiten)
            else:
                startzeit = ""

            # zeit in deutsche Zeit umrechnen
            try:
                if startzeit:
                    dt = datetime.datetime.strptime(startzeit, '%Y-%m-%d %H:%M:%S')
                    dt_utc = dt.replace(tzinfo=datetime.timezone.utc)
                    dt_berlin = dt_utc.astimezone(ZoneInfo("Europe/Berlin"))
                    zeit = dt_berlin.strftime('%d.%m.%Y %H:%M')
                else:
                    zeit = "–"
            except Exception:
                if startzeit:
                    zeit = startzeit[:16] + " UTC"
                else:
                    zeit = "–"

            # Anzahl Fragen
            anzahl_fragen = len(fragen)

            # Trefferquote berechnen (nur Kategorie wissensbasis OHNE ki_fehler)
            wissensbasis_fragen = [f for f in fragen if f.get('kategorie') == 'wissensbasis' and not f.get('ki_fehler', False)]
            if wissensbasis_fragen:
                treffer_count = 0
                for f in wissensbasis_fragen:
                    erwartete_ids = set(f.get('erwartete_ids', []))
                    verwendete_ids = set(f.get('gefundene_ids', []))
                    if erwartete_ids & verwendete_ids:
                        treffer_count += 1
                treffer_quote = round(treffer_count / len(wissensbasis_fragen) * 100, 1)
            else:
                treffer_quote = None

            # Anzahl der KI-Fehler zählen
            fehler_anzahl = sum(1 for f in fragen if f.get('ki_fehler', False))

            # Bereits bewertete Antworten zählen (aus test_bewertungen, eindeutige nr)
            bewertete_nrs = set()
            for b in test_bewertungen:
                if b.get('herkunft') == 'test' and b.get('lauf_id') == lauf_id:
                    nr = b.get('nr')
                    if nr:
                        bewertete_nrs.add(nr)
            bewertete_anzahl = len(bewertete_nrs)

            testlauf_liste.append({
                'lauf_id': lauf_id,
                'datum': startzeit,
                'modell': fragen[0].get('modell', ''),
                'anzahl_fragen': anzahl_fragen,
                'treffer_quote': treffer_quote,
                'fehler_anzahl': fehler_anzahl,
                'bewertete_anzahl': bewertete_anzahl,
                'startzeit': startzeit,
                'zeit': zeit
            })

    # Sortieren nach startzeit absteigend (neuester zuerst)
    testlauf_liste.sort(key=lambda x: x['startzeit'] or '', reverse=True)

    return render_template('projekt.html',
                           real_themen_anzahl=real_themen_anzahl,
                           real_themen_hilfreich=real_themen_hilfreich,
                           real_themen_anliegen=real_themen_anliegen,
                           real_themen_vertrauen=real_themen_vertrauen,
                           real_ki_anzahl=real_ki_anzahl,
                           real_ki_hilfreich=real_ki_hilfreich,
                           real_ki_anliegen=real_ki_anliegen,
                           real_ki_vertrauen=real_ki_vertrauen,
                           anfragen_anzahl=anfragen_anzahl,
                           themen_sortiert=themen_sortiert,
                           stichworte_top15=stichworte_top15,
                           test_anzahl=test_anzahl,
                           test_hilfreich=test_hilfreich,
                           test_anliegen=test_anliegen,
                           test_vertrauen=test_vertrauen,
                           test_richtigkeit=test_richtigkeit,
                           testlauf_liste=testlauf_liste)


# Route: Testlauf starten
@projekt_bp.route('/testlauf/start', methods=['POST'])
@login_erforderlich
def testlauf_start():
    """
    POST /projekt/testlauf/start
    Erzeugt lauf_id und gibt Liste der Testfragen-Nummern als JSON zurück.
    """
    # Testfragen laden
    testfragen = lade_testfragen()
    if not testfragen:
        return jsonify({"ok": False, "fehler": "Testfragen nicht verfügbar"}), 503

    # lauf_id erzeugen (Datum + 8 Zeichen uuid)
    datum = datetime.datetime.utcnow().strftime('%Y-%m-%d')
    lauf_id = f"{datum}-{uuid.uuid4().hex[:8]}"

    # Nummern extrahieren
    fragen_nummern = [f['nr'] for f in testfragen.get('fragen', [])]

    return jsonify({"ok": True, "lauf_id": lauf_id, "fragen_nummern": fragen_nummern})


# Route: Einzelne Frage beantworten (im Testlauf)
@projekt_bp.route('/testlauf/frage', methods=['POST'])
@login_erforderlich
def testlauf_frage():
    """
    POST /projekt/testlauf/frage
    Nimmt JSON {"lauf_id": "...", "nr": "..."} an.
    Fragt KI, speichert Ergebnis unter testlaeufe/<lauf_id>/<nr>.json.
    Gibt JSON mit Ergebnis zurück.
    """
    daten = request.get_json()
    if not daten or 'lauf_id' not in daten or 'nr' not in daten:
        return jsonify({"ok": False, "fehler": "lauf_id und nr erforderlich"}), 400

    lauf_id = daten['lauf_id']
    nr = daten['nr']

    # lauf_id prüfen
    if not ist_gueltige_lauf_id(lauf_id):
        return jsonify({"ok": False, "fehler": "Ungültige lauf_id"}), 400

    # Testfragen laden
    testfragen = lade_testfragen()
    if not testfragen:
        return jsonify({"ok": False, "fehler": "Testfragen nicht verfügbar"}), 503

    # Frage suchen
    frage_obj = None
    for f in testfragen.get('fragen', []):
        if f.get('nr') == nr:
            frage_obj = f
            break

    if not frage_obj:
        return jsonify({"ok": False, "fehler": "Frage nicht gefunden"}), 404

    frage = frage_obj.get('frage', '')
    erwartete_antwort = frage_obj.get('erwartete_antwort', '')
    erwartete_ids = frage_obj.get('erwartete_ids', [])
    kategorie = frage_obj.get('kategorie', 'wissensbasis')

    # Dauer messen
    startzeit = time.time()

    # Kontext finden (ohne Verlauf)
    kontext = ki.finde_kontext(frage)

    # KI fragen (ohne Verlauf)
    ergebnis = ki.frage_ki(frage, kontext, verlauf=None)

    # Dauer berechnen
    dauer_sekunden = round(time.time() - startzeit, 1)

    # Ergebnis prüfen
    if ergebnis:
        ergebnis = ki.pruefe_ki_ergebnis(ergebnis, kontext)
        ki_fehler = False
    else:
        # KI nicht erreichbar
        ergebnis = {
            'antwort': '',
            'verwendete_ids': [],
            'themen': [],
            'stichworte': [],
            'kernfrage': '',
            'rueckfrage': False
        }
        ki_fehler = True

    # Treffer berechnen (nur bei Kategorie wissensbasis OHNE ki_fehler)
    if ki_fehler:
        treffer = None
    elif kategorie == 'wissensbasis':
        erwartete_set = set(erwartete_ids)
        verwendete_set = set(f['id'] for f in kontext)
        treffer = bool(erwartete_set & verwendete_set)
    else:
        treffer = None

    # Datensatz vorbereiten
    datensatz = {
        'lauf_id': lauf_id,
        'nr': nr,
        'kategorie': kategorie,
        'frage': frage,
        'erwartete_antwort': erwartete_antwort,
        'erwartete_ids': erwartete_ids,
        'ki_antwort': ergebnis.get('antwort', ''),
        'verwendete_ids': ergebnis.get('verwendete_ids', []),
        'gefundene_ids': [f['id'] for f in kontext],
        'treffer': treffer,
        'ki_fehler': ki_fehler,
        'rueckfrage': ergebnis.get('rueckfrage', False),
        'modell': ergebnis.get('modell', ki.os.getenv('SAIA_MODELL', ki.SAIA_MODELL_DEFAULT)),
        'datum': datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'),
        'dauer_sekunden': dauer_sekunden,
        'version': 1
    }

    # Speichern unter testlaeufe/<lauf_id>/<nr>.json
    dateiname = f"testlaeufe/{lauf_id}/{nr}.json"
    if not datenzugriff.speichere_json(dateiname, datensatz):
        return jsonify({"ok": False, "fehler": "Speichern fehlgeschlagen"}), 503

    return jsonify({"ok": True, "datensatz": datensatz})


# Route: Testlauf anzeigen
@projekt_bp.route('/testlauf/<lauf_id>')
@login_erforderlich
def testlauf_anzeigen(lauf_id):
    """
    GET /projekt/testlauf/<lauf_id>
    Zeigt alle Antworten dieses Laufs mit Bewertungsmöglichkeiten an.
    """
    # lauf_id prüfen
    if not ist_gueltige_lauf_id(lauf_id):
        return render_template('projekt_testlauf.html', lauf_id=lauf_id, fragen=[], fehler="Ungültige lauf_id.")

    # Alle Fragen dieses Laufs laden
    fragen = datenzugriff.lade_alle(f'testlaeufe/{lauf_id}/')
    if not fragen:
        return render_template('projekt_testlauf.html', lauf_id=lauf_id, fragen=[], fehler="Keine Daten für diesen Lauf gefunden.")

    # Fragen nach nr sortieren
    fragen.sort(key=lambda x: x.get('nr', ''))

    # Bereits bewertete Antworten ermitteln (aus test_bewertungen)
    bewertungen = datenzugriff.lade_alle('bewertungen/')
    bewertete_nrs = set()
    for b in bewertungen:
        if b.get('herkunft') == 'test' and b.get('lauf_id') == lauf_id:
            nr = b.get('nr')
            if nr:
                bewertete_nrs.add(nr)

    return render_template('projekt_testlauf.html',
                           lauf_id=lauf_id,
                           fragen=fragen,
                           bewertete_nrs=bewertete_nrs)


# Route: Bewertung speichern (Test-Bewertung)
@projekt_bp.route('/bewertung', methods=['POST'])
@login_erforderlich
def test_bewertung_speichern():
    """
    POST /projekt/bewertung
    Speichert eine Test-Bewertung unter bewertungen/JJJJ-MM-TT/<uuid>.json.
    Nimmt JSON mit lauf_id, nr, hilfreich, anliegen, vertrauen, richtigkeit, kuerzel.
    """
    daten = request.get_json()
    if not daten:
        return jsonify({"ok": False, "fehler": "Keine JSON-Daten empfangen"}), 400

    # Prüfen: lauf_id-Format
    lauf_id = daten.get('lauf_id', '')
    if not ist_gueltige_lauf_id(lauf_id):
        return jsonify({"ok": False, "fehler": "Ungültiges lauf_id-Format"}), 400

    nr = daten.get('nr', '')
    if not nr:
        return jsonify({"ok": False, "fehler": "nr fehlt"}), 400

    # Prüfen: nr existiert in testfragen.json
    testfragen = lade_testfragen()
    if not testfragen:
        return jsonify({"ok": False, "fehler": "Testfragen nicht verfügbar"}), 503

    nr_existiert = any(f.get('nr') == nr for f in testfragen.get('fragen', []))
    if not nr_existiert:
        return jsonify({"ok": False, "fehler": "nr existiert nicht"}), 400

    # Werte prüfen (1–5 oder null oder leerer String "")
    hilfreich = daten.get('hilfreich')
    anliegen = daten.get('anliegen')
    vertrauen = daten.get('vertrauen')
    richtigkeit = daten.get('richtigkeit')
    kuerzel = str(daten.get('kuerzel', '') or '')[:10]

    # Leere Strings wie None behandeln
    if hilfreich == "":
        hilfreich = None
    if anliegen == "":
        anliegen = None
    if vertrauen == "":
        vertrauen = None
    if richtigkeit == "":
        richtigkeit = None

    # Mindestens einer muss gesetzt sein
    if hilfreich is None and anliegen is None and vertrauen is None and richtigkeit is None:
        return jsonify({"ok": False, "fehler": "Mindestens eine Bewertung muss angegeben werden"}), 400

    # Werte auf Gültigkeit prüfen
    for wert, name in [(hilfreich, 'hilfreich'), (anliegen, 'anliegen'), (vertrauen, 'vertrauen'), (richtigkeit, 'richtigkeit')]:
        if wert is not None:
            try:
                wert_int = int(wert)
                if wert_int < 1 or wert_int > 5:
                    return jsonify({"ok": False, "fehler": f"{name} muss zwischen 1 und 5 liegen"}), 400
            except (ValueError, TypeError):
                return jsonify({"ok": False, "fehler": f"{name} muss eine ganze Zahl sein"}), 400

    # Datensatz vorbereiten
    datensatz = {
        'id': str(uuid.uuid4()),
        'datum': datetime.datetime.utcnow().strftime('%Y-%m-%d'),
        'modus': 'ki',
        'herkunft': 'test',
        'lauf_id': lauf_id,
        'nr': nr,
        'hilfreich': int(hilfreich) if hilfreich is not None else None,
        'anliegen': int(anliegen) if anliegen is not None else None,
        'vertrauen': int(vertrauen) if vertrauen is not None else None,
        'richtigkeit': int(richtigkeit) if richtigkeit is not None else None,
        'kuerzel': kuerzel,
        'version': 1
    }

    # Speichern
    if not datenzugriff.speichere_json(f"bewertungen/{datensatz['datum']}/{datensatz['id']}.json", datensatz):
        return jsonify({"ok": False, "fehler": "Speichern fehlgeschlagen"}), 503

    return jsonify({"ok": True})


# CSV-Exporte
@projekt_bp.route('/export/bewertungen.csv')
@login_erforderlich
def export_bewertungen():
    """Exportiert alle Bewertungen als CSV."""
    bewertungen = datenzugriff.lade_alle('bewertungen/')

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';', lineterminator='\n')

    # Header
    writer.writerow(['id', 'datum', 'modus', 'herkunft', 'frage_id', 'antwort_id', 'kurzname',
                     'hilfreich', 'anliegen', 'vertrauen', 'richtigkeit', 'kuerzel', 'lauf_id', 'nr', 'version'])

    for b in bewertungen:
        writer.writerow([
            b.get('id', ''),
            b.get('datum', ''),
            b.get('modus', ''),
            b.get('herkunft', ''),
            b.get('frage_id', ''),
            b.get('antwort_id', ''),
            b.get('kurzname', ''),
            b.get('hilfreich', ''),
            b.get('anliegen', ''),
            b.get('vertrauen', ''),
            b.get('richtigkeit', ''),
            b.get('kuerzel', ''),
            b.get('lauf_id', ''),
            b.get('nr', ''),
            b.get('version', '')
        ])

    output.seek(0)
    response = output.getvalue()
    response = '\ufeff' + response
    return response, 200, {'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="bewertungen.csv"'}


@projekt_bp.route('/export/anfragen.csv')
@login_erforderlich
def export_anfragen():
    """Exportiert Anfragen mit Themen und Stichworten als CSV."""
    anfragen = datenzugriff.lade_alle('anfragen/')

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';', lineterminator='\n')

    # Header
    writer.writerow(['datum', 'modell', 'themen', 'stichworte', 'anzahl'])

    # Themen und Stichworte aggregieren
    themen_dict = {}
    stichworte_dict = {}
    for a in anfragen:
        datum = a.get('datum', '')
        modell = a.get('modell', '')
        for t in a.get('themen', []):
            themen_dict[(datum, modell, t)] = themen_dict.get((datum, modell, t), 0) + 1
        for s in a.get('stichworte', []):
            stichworte_dict[(datum, modell, s)] = stichworte_dict.get((datum, modell, s), 0) + 1

    # Themen schreiben
    for (datum, modell, thema), anzahl in sorted(themen_dict.items()):
        writer.writerow([datum, modell, thema, '', anzahl])

    # Stichworte schreiben
    for (datum, modell, stichwort), anzahl in sorted(stichworte_dict.items()):
        writer.writerow([datum, modell, '', stichwort, anzahl])

    output.seek(0)
    response = output.getvalue()
    response = '\ufeff' + response
    return response, 200, {'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="anfragen.csv"'}


@projekt_bp.route('/export/testlauf/<lauf_id>.csv')
@login_erforderlich
def export_testlauf(lauf_id):
    """Exportiert alle Antworten eines Testlaufs inkl. Bewertungen als CSV."""
    # lauf_id prüfen
    if not ist_gueltige_lauf_id(lauf_id):
        return "Ungültige lauf_id", 400

    # Antworten laden
    fragen = datenzugriff.lade_alle(f'testlaeufe/{lauf_id}/')
    if not fragen:
        return "Keine Daten für diesen Lauf", 404

    # Fragen nach nr sortieren
    fragen.sort(key=lambda x: x.get('nr', ''))

    # Bewertungen laden
    bewertungen = datenzugriff.lade_alle('bewertungen/')
    bewertungen_dict = {}
    for b in bewertungen:
        if b.get('herkunft') == 'test' and b.get('lauf_id') == lauf_id:
            bewertungen_dict[b.get('nr')] = b

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';', lineterminator='\n')

    # Header mit ki_fehler-Spalte hinter treffer
    writer.writerow(['nr', 'kategorie', 'frage', 'erwartete_antwort', 'ki_antwort', 'treffer', 'ki_fehler',
                     'verwendete_ids', 'gefundene_ids', 'rueckfrage', 'modell', 'datum', 'dauer_sekunden',
                     'hilfreich', 'anliegen', 'vertrauen', 'richtigkeit', 'kuerzel'])

    for f in fragen:
        nr = f.get('nr', '')
        bewertung = bewertungen_dict.get(nr, {})
        writer.writerow([
            nr,
            f.get('kategorie', ''),
            f.get('frage', ''),
            f.get('erwartete_antwort', ''),
            f.get('ki_antwort', ''),
            f.get('treffer'),
            f.get('ki_fehler', False),
            '|'.join(str(x) for x in f.get('verwendete_ids', [])),
            '|'.join(str(x) for x in f.get('gefundene_ids', [])),
            f.get('rueckfrage'),
            f.get('modell', ''),
            f.get('datum', ''),
            f.get('dauer_sekunden', ''),
            bewertung.get('hilfreich', ''),
            bewertung.get('anliegen', ''),
            bewertung.get('vertrauen', ''),
            bewertung.get('richtigkeit', ''),
            bewertung.get('kuerzel', '')
        ])

    output.seek(0)
    response = output.getvalue()
    response = '\ufeff' + response
    return response, 200, {'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': f'attachment; filename="testlauf_{lauf_id}.csv"'}
