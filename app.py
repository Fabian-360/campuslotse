# app.py
# CampusLotse – Hauptanwendung (Bauschritt 3: Wissensbasis)

import json
import os
from flask import Flask, render_template, abort
import config

app = Flask(__name__)
app.config['SECRET_KEY'] = config.FLASK_SECRET_KEY
app.config['DEBUG'] = config.FLASK_DEBUG

# ZENTRALE THEMEN-LISTE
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

def lade_wissensbasis(kurzname):
    """Lädt JSON-Datei aus knowledge/ Ordner relativ zu app.py."""
    try:
        # Pfad relativ zu dieser Datei (app.py)
        base_dir = os.path.dirname(os.path.abspath(__file__))
        json_path = os.path.join(base_dir, 'knowledge', f'{kurzname}.json')
        
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return {
            'erfolg': True,
            'daten': data
        }
    except FileNotFoundError:
        return {'erfolg': False, 'fehler': 'nicht_gefunden'}
    except json.JSONDecodeError:
        return {'erfolg': False, 'fehler': 'ungueltiges_json'}
    except Exception as e:
        return {'erfolg': False, 'fehler': str(e)}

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
    
    # Lade Wissensbasis
    ergebnis = lade_wissensbasis(kurzname)
    
    if ergebnis['erfolg']:
        themen_inhalt = ergebnis['daten']
        hinweis = themen_inhalt.get('hinweis', '')
        fragen = themen_inhalt.get('fragen', [])
    else:
        themen_inhalt = None
        hinweis = ''
        fragen = []
    
    return render_template(
        'thema.html',
        name=name,
        kurzname=kurzname,
        fragen=fragen,
        hinweis=hinweis,
        inhalt_verfuegbar=ergebnis['erfolg']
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

# 404-Fehlerbehandlung
@app.errorhandler(404)
def page_not_found(e):
    """Zeigt eine verständliche 404-Seite an."""
    return render_template('404.html'), 404

# Starte nur, wenn diese Datei direkt ausgeführt wird
if __name__ == '__main__':
    app.run()
