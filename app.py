# app.py
# CampusLotse – Hauptanwendung (Bauschritt 5: Bewertungssystem)

from flask import Flask, render_template, request, abort, jsonify
import config
from wissensbasis import alle_fragen, quellen_katalog, suche, lade_json_datei
from bewertung import pruefe_eingabe, speichere_bewertung

app = Flask(__name__)
app.config['SECRET_KEY'] = config.FLASK_SECRET_KEY
app.config['DEBUG'] = config.FLASK_DEBUG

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

# Route für die Startseite
@app.route('/')
def index():
    """Zeigt die Startseite an."""
    return render_template('index.html', themen=THEMEN)

# Route für Themenübersicht
@app.route('/themen')
def themen():
    """Zeigt die Themenübersicht an."""
    return render_template('themen.html', themen=THEMEN)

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

# Route für KI-Assistent
@app.route('/ki-assistent')
def ki_assistent():
    """Zeigt den Platzhalter für den KI-Assistenten an."""
    return render_template('ki-assistent.html')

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

# Route für Bewertung (POST)
@app.route('/bewertung', methods=['POST'])
def bewertung():
    """Speichert eine Bewertung."""
    # JSON-Daten auslesen
    daten = request.get_json()

    if not daten:
        return jsonify({"ok": False, "fehler": "Keine JSON-Daten empfangen"}), 400

    # Eingabe prüfen
    ok, ergebnis = pruefe_eingabe(daten)
    if not ok:
        return jsonify({"ok": False, "fehler": ergebnis}), 400

    # Bewertung speichern
    if not speichere_bewertung(ergebnis):
        return jsonify({"ok": False, "fehler": "Speichern ist fehlgeschlagen"}), 503

    return jsonify({"ok": True})

# 404-Fehlerbehandlung
@app.errorhandler(404)
def page_not_found(e):
    """Zeigt eine verständliche 404-Seite an."""
    return render_template('404.html'), 404

# Starte nur, wenn diese Datei direkt ausgeführt wird
if __name__ == '__main__':
    app.run()
