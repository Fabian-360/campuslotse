# app.py
# CampusLotse – Hauptanwendung (Bauschritt 7: Chat mit Verlauf und autom. Hinweisen)

from flask import Flask, render_template, request, abort, jsonify, session, redirect, url_for
import time
import config
import uuid
from wissensbasis import alle_fragen, quellen_katalog, suche, lade_json_datei
from bewertung import pruefe_eingabe, speichere_bewertung
import ki  # Import für KI-Funktionen
import projekt  # Import für Projekt-Blueprint

app = Flask(__name__)
app.config['SECRET_KEY'] = config.FLASK_SECRET_KEY
app.config['DEBUG'] = config.FLASK_DEBUG

# Session-Cookie Einstellungen (Bauschritt 9–11)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True

# Spamschutz: Speichert Zeitstempel für Bewertungen pro IP-Adresse (nur im Arbeitsspeicher)
BEWERTUNG_ZEITEN = {}

# ZENTRALE THEMEN-LISTE – nur HIER definieren!
THEMEN = [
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

# Blueprint registrieren
app.register_blueprint(projekt.projekt_bp)

# Route für die Startseite
@app.route('/')
def index():
    """Zeigt die Startseite an."""
    return render_template('index.html', themen=THEMEN)

# Route für Themenübersicht
@app.route('/themen')
def themen():
    """Zeigt die Themenübersicht an."""
    return redirect(url_for('index') + '#themen')

# Route für einzelnes Thema (dynamisch)
@app.route('/themen/<kurzname>')
def thema(kurzname):
    """Zeigt das Thema mit Fragen/Antworten aus JSON."""
    # Finde den vollständigen Namen
    name = None
    for n, kn in THEMEN:
        if kn == kurzname:
            name = n
            break
    
    if not name:
        abort(404)
    
    # Lade JSON-Datei über wissensbasis.py
    dateiname = f"{kurzname}.json"
    daten = lade_json_datei(dateiname)
    
    if not daten:
        # Datei fehlt oder ist kaputt → zeige Platzhalter
        fragen = []
        hinweis = ''
    else:
        fragen = daten.get('fragen', [])
        hinweis = daten.get('hinweis', '')
    
    return render_template(
        'thema.html',
        name=name,
        kurzname=kurzname,
        fragen=fragen,
        hinweis=hinweis,
        inhalt_verfuegbar=daten is not None
    )

# Route für KI-Assistent (GET)
@app.route('/ki-assistent')
def ki_assistent():
    """Zeigt den KI-Assistenten an."""
    return render_template('ki-assistent.html')

# Route für KI-Assistent (POST) – neue Frage stellen
@app.route('/ki-assistent/frage', methods=['POST'])
def ki_frage():
    """
    POST /ki-assistent/frage
    Nimmt JSON {"frage": "...", "verlauf": [...]} an.
    Gibt JSON {"ok": true/false, "antwort": "...", "krise": true/false, ...} zurück.
    """
    # JSON-Daten auslesen
    daten = request.get_json()

    if not daten or 'frage' not in daten:
        return jsonify({"ok": False, "fehler": "Keine Frage empfangen"}), 400

    frage = daten['frage']
    
    # Prüfung: leer oder zu lang
    if not frage or not isinstance(frage, str):
        return jsonify({"ok": False, "fehler": "Frage ist leer"}), 400
    if len(frage) > 500:
        return jsonify({"ok": False, "fehler": "Frage ist zu lang (max. 500 Zeichen)"}), 400

    # 1. Verlauf prüfen (Bauschritt 7, A2)
    # Muss Liste sein, höchstens 3 Einträge, frage je höchstens 500 Zeichen, antwort je höchstens 2000 Zeichen
    verlauf = daten.get('verlauf', [])
    if not isinstance(verlauf, list):
        verlauf = []
    else:
        # Max 3 Einträge
        verlauf = verlauf[:3]
        # Jeden Eintrag prüfen
        verlauf_geprueft = []
        for eintrag in verlauf:
            if isinstance(eintrag, dict):
                frage_eintrag = eintrag.get('frage', '')
                antwort_eintrag = eintrag.get('antwort', '')
                if isinstance(frage_eintrag, str) and len(frage_eintrag) <= 500 and \
                   isinstance(antwort_eintrag, str) and len(antwort_eintrag) <= 2000:
                    verlauf_geprueft.append({
                        'frage': frage_eintrag,
                        'antwort': antwort_eintrag
                    })
        verlauf = verlauf_geprueft

    # 2. Krise prüfen (vor der KI-Anfrage)
    ist_krise = ki.krise_erkannt(frage)

    # 3. Kontext finden (mit letzter Frage für Nachfragen)
    letzte_frage = verlauf[-1]['frage'] if verlauf else None
    kontext = ki.finde_kontext(frage, letzte_frage)

    # 4. KI fragen (mit Verlauf)
    ergebnis = ki.frage_ki(frage, kontext, verlauf)

    # 5. Ergebnis prüfen
    if ergebnis:
        ergebnis = ki.pruefe_ki_ergebnis(ergebnis, kontext)
    else:
        # KI nicht erreichbar
        if ist_krise:
            # Bei Krise trotzdem "krise": true mitschicken
            return jsonify({
                "ok": False,
                "fehler": "KI ist gerade nicht erreichbar.",
                "krise": True
            }), 503
        else:
            return jsonify({
                "ok": False,
                "fehler": "KI ist gerade nicht erreichbar."
            }), 503

    # 6. Speichern (nur wenn keine Krise erkannt wurde)
    antwort_id = None
    if not ist_krise and ergebnis:
        # UUID für antwort_id erzeugen
        antwort_id = str(uuid.uuid4())
        
        # Datensatz vorbereiten
        datensatz = {
            'antwort_id': antwort_id,
            'datum': ki.datetime.datetime.utcnow().strftime('%Y-%m-%d'),
            'modus': 'ki',
            'herkunft': 'real',
            'modell': ki.os.getenv('SAIA_MODELL', ki.SAIA_MODELL_DEFAULT),
            'themen': ergebnis['themen'],
            'stichworte': ergebnis['stichworte'],
            'kernfrage': ergebnis['kernfrage'],
            'verwendete_ids': ergebnis['verwendete_ids'],
            'version': 1
        }
        
        # Speichern
        ki.speichere_anfrage(datensatz)

    # 7. Links für verwendete_ids erstellen
    links = []
    for id in ergebnis['verwendete_ids']:
        # Finde die Frage in kontext
        for f in kontext:
            if f['id'] == id:
                links.append({
                    'id': id,
                    'frage': f['frage'],
                    'url': f"/themen/{f['kurzname']}#{id}"
                })
                break

    # 8. Automatische Hinweise bestimmen (Bauschritt 7, C7)
    ohne_quelle = False
    if not ergebnis['rueckfrage'] and len(ergebnis['verwendete_ids']) == 0:
        ohne_quelle = True

    gesundheit = ki.hat_gesundheitsbegriffe(frage)

    ort = ki.hat_ortsbegriffe(frage, ergebnis['themen'])

    # 9. Transparenz-Daten vorbereiten
    # Alle Einträge aus kontext sammeln
    gefundene_eintraege = []
    for f in kontext:
        verwendet = f['id'] in ergebnis['verwendete_ids']
        gefundene_eintraege.append({
            'id': f['id'],
            'frage': f['frage'],
            'url': f"/themen/{f['kurzname']}#{f['id']}",
            'verwendet': verwendet
        })

    # Gespeichert: nur anonyme Zusammenfassung (true nur, wenn keine Krise und speichere_anfrage aufgerufen wurde)
    gespeichert = not ist_krise and antwort_id is not None

    # Antwort zurückgeben
    return jsonify({
        "ok": True,
        "antwort": ergebnis['antwort'],
        "krise": ist_krise,
        "antwort_id": antwort_id,
        "links": links,
        "rueckfrage": ergebnis['rueckfrage'],
        "ohne_quelle": ohne_quelle,
        "gesundheit": gesundheit,
        "ort": ort,
        "transparenz": {
            "modell": ergebnis.get('modell', ki.os.getenv('SAIA_MODELL', ki.SAIA_MODELL_DEFAULT)),
            "gefunden": gefundene_eintraege,
            "gespeichert": gespeichert
        }
    })

# Route für Impressum
@app.route('/impressum')
def impressum():
    """Zeigt das Impressum an."""
    return render_template('impressum.html')

# Route für Datenschutz
@app.route('/datenschutz')
def datenschutz():
    """Zeigt die Datenschutzerklärung an."""
    return render_template('datenschutz.html')

# Route für Quellen-Katalog (GET)
@app.route('/quellen')
def quellen_route():
    """Zeigt den Quellen-Katalog an."""
    quellen = quellen_katalog()
    return render_template('quellen.html', quellen=quellen)

# Route für Suche (GET)
@app.route('/suche')
def suche_route():
    """Zeigt die Suchergebnisse an."""
    suchbegriff = request.args.get('q', '').strip()
    treffer = suche(suchbegriff)
    return render_template('suche.html', suchbegriff=suchbegriff, treffer=treffer)

# Route für Bewertung (POST) – mit Spamschutz
@app.route('/bewertung', methods=['POST'])
def bewertung():
    """Speichert eine Bewertung."""
    # JSON-Daten auslesen
    daten = request.get_json()

    if not daten:
        return jsonify({"ok": False, "fehler": "Keine JSON-Daten empfangen"}), 400

    # Spamschutz: IP-Adresse ermitteln (unterstützt X-Forwarded-For für Proxy-Umgebungen)
    x_forwarded_for = request.headers.get('X-Forwarded-For', '')
    if x_forwarded_for:
        # Erste IP in der Liste ist die Original-Adresse
        ip_adresse = x_forwarded_for.split(',')[0].strip()
    else:
        ip_adresse = request.remote_addr

    # Aktuellen Zeitstempel holen
    aktuelle_zeit = time.time()

    # Bereits gespeicherte Zeitstempel für diese IP laden (oder leere Liste)
    if ip_adresse not in BEWERTUNG_ZEITEN:
        BEWERTUNG_ZEITEN[ip_adresse] = []

    # Zeitstempel älter als 60 Sekunden entfernen
    BEWERTUNG_ZEITEN[ip_adresse] = [
        ts for ts in BEWERTUNG_ZEITEN[ip_adresse] if aktuelle_zeit - ts < 60
    ]

    # Prüfen, ob bereits 10 oder mehr Bewertungen in den letzten 60 Sekunden
    if len(BEWERTUNG_ZEITEN[ip_adresse]) >= 10:
        return jsonify({"ok": False, "fehler": "Zu viele Bewertungen in kurzer Zeit. Bitte warte einen Moment."}), 429

    # Eingabe prüfen
    ok, ergebnis = pruefe_eingabe(daten)
    if not ok:
        return jsonify({"ok": False, "fehler": ergebnis}), 400

    # Prüfen, ob diese Antwort bereits bewertet wurde (Session-basiert)
    # Schlüssel ist entweder frage_id oder antwort_id
    schluessel = ergebnis.get('frage_id') or ergebnis.get('antwort_id')
    bewertet = session.get('bewertet', [])
    if schluessel in bewertet:
        return jsonify({"ok": False, "fehler": "Diese Antwort hast du schon bewertet."}), 409

    # Bewertung speichern
    if not speichere_bewertung(ergebnis):
        return jsonify({"ok": False, "fehler": "Speichern ist fehlgeschlagen"}), 503

    # Zeitstempel für Spamschutz hinzufügen
    BEWERTUNG_ZEITEN[ip_adresse].append(aktuelle_zeit)

    # Session aktualisieren: Schlüssel zur Liste der bereits bewerteten Antworten hinzufügen
    # Höchstens die letzten 200 Einträge behalten
    bewertet.append(schluessel)
    session['bewertet'] = bewertet[-200:]

    return jsonify({"ok": True})

# Route für Transparenzansicht (Bauschritt 8)
@app.route('/transparenz')
def transparenz():
    """Zeigt die Transparenzansicht an."""
    return render_template('transparenz.html')

# 404-Fehlerbehandlung
@app.errorhandler(404)
def page_not_found(e):
    """Zeigt eine verständliche 404-Seite an."""
    return render_template('404.html'), 404

# Starte nur, wenn diese Datei direkt ausgeführt wird
if __name__ == '__main__':
    app.run()
