# app.py
# CampusLotse – Hauptanwendung (Bauschritt 1)

from flask import Flask, render_template
import config

# Flask-App mit Konfiguration aus config.py
app = Flask(__name__)
app.config['SECRET_KEY'] = config.FLASK_SECRET_KEY
app.config['DEBUG'] = config.FLASK_DEBUG

# Route für die Startseite
@app.route('/')
def index():
    """Zeigt die Startseite an."""
    return render_template('index.html')

# Starte nur, wenn diese Datei direkt ausgeführt wird
if __name__ == '__main__':
    app.run()
