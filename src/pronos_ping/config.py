"""Configuration de l'accès aux données."""

import os

# URL de base de l'API Django (sans slash final).
# Surchargeable avec la variable d'environnement PRONOS_PING_API_URL.
API_URL = os.environ.get("PRONOS_PING_API_URL", "http://127.0.0.1:8000/api").rstrip("/")

# Délai maximal (en secondes) d'une requête vers l'API.
API_TIMEOUT = 10

# Nom du fichier SQLite local. Dans l'app, il est placé dans app.user_data_dir
# (voir App.build dans main.py).
NOM_BDD = "pronos_ping.sqlite3"

# Id de la ligue « générale » (tous les utilisateurs).
ID_LIGUE_GENERALE = 0
