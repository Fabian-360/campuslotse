# app.py
# CampusLotse – Hauptanwendung (Bauschritt 2: Korrekturen)

from flask import Flask, render_template, abort
import config

app = Flask(__name__)
app.config['SECRET_KEY'] = config.FLASK_SECRET_KEY
app.config['DEBUG'] = config.FLASK_DEBUG

# ZENTRALE THEMEN-LISTE – nur HIER definieren!
# Jedes Thema: (Name, Kurzname für URL)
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
    """Zeigt das Platzhalter-Thema an."""
    # Suche das Thema in der Liste
    for name, kn in THEMEN:
        if kn == kurzname:
            return render_template('thema.html', name=name, kurzname=kurzname)
    # Wenn nicht gefunden: 404
    abort(404)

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

# 404-Fehlerbehandlung
@app.errorhandler(404)
def page_not_found(e):
    """Zeigt eine verständliche 404-Seite an."""
    return render_template('404.html'), 404

# Starte nur, wenn diese Datei direkt ausgeführt wird
if __name__ == '__main__':
    app.run()
