# config.py
# CampusLotse – Konfiguration (Bauschritt 1)
# Alle Werte aus Umgebungsvariablen – nichts hardcoden!

import os
from dotenv import load_dotenv

# Lädt .env-Datei (nur lokal nötig, harmlos für Render)
load_dotenv()

# Konfigurationswerte aus Umgebungsvariablen
FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY')
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() in ('true', '1', 't')
