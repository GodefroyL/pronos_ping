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

# Dossier des données de test (fichiers JSON), exprimé depuis la racine du projet
# pour ne pas dépendre du répertoire courant au lancement.
RACINE_PROJET = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOSSIER_DONNEES_TEST = os.path.join(RACINE_PROJET, "donnee_test")


def mode_test() -> bool:
    """True si l'app doit fonctionner avec les données de donnee_test/ (développement sans API).

    Priorité : variable d'environnement PRONOS_PING_TEST (1/0, true/false, oui/non).
    Sinon : test sur PC, mode production (API) sur mobile.
    """
    valeur = os.environ.get("PRONOS_PING_TEST")
    if valeur is not None:
        return valeur.strip().lower() in ("1", "true", "oui", "yes", "y")
    from kivy.utils import platform
    return platform not in ("android", "ios")
