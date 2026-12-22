"""Appels à l'API Pronos Ping (dépôt api_pronos_ping).

Pour l'instant l'API tourne en local : `python manage.py runserver` dans api_pronos_ping.
Adresse par défaut :
    - ordinateur : http://127.0.0.1:8000
    - émulateur Android : http://10.0.2.2:8000 (127.0.0.1 y désigne l'émulateur lui-même ;
      il faut alors ajouter '10.0.2.2' à ALLOWED_HOSTS dans config/settings.py de l'API)
Elle peut être changée avec la variable d'environnement PRONOS_PING_API_URL.

Les appels sont asynchrones (UrlRequest de Kivy) pour ne pas figer l'interface :
chaque fonction reçoit deux fonctions de retour,
    on_succes(resultat)         -> résultat de l'API (dictionnaire)
    on_echec(message, statut)   -> message lisible ; statut HTTP (401, 400 ...) ou None si le serveur est injoignable
"""

import json
import os

from kivy.network.urlrequest import UrlRequest
from kivy.utils import platform

URL_PAR_DEFAUT = "http://10.0.2.2:8000" if platform == "android" else "http://127.0.0.1:8000"
URL_API = os.environ.get("PRONOS_PING_API_URL", URL_PAR_DEFAUT).rstrip("/")
DELAI = 10  # secondes avant d'abandonner un appel

MESSAGE_RESEAU = "Impossible de joindre le serveur. Vérifie ta connexion et réessaie."
MESSAGE_SERVEUR = "Erreur du serveur, réessaie plus tard."
MESSAGE_INCONNU = "Une erreur est survenue, réessaie."


def message_erreur(resultat, statut) -> str:
    """Message à afficher pour une réponse d'erreur de l'API (les erreurs 4xx portent {"detail": ...})."""
    if statut is not None and statut >= 500:
        return MESSAGE_SERVEUR
    if isinstance(resultat, dict) and resultat.get("detail"):
        return str(resultat["detail"])
    return MESSAGE_INCONNU


def appeler(chemin: str, corps: dict, on_succes, on_echec, token: str | None = None) -> UrlRequest:
    """POST JSON sur `chemin` (ex. 'auth/connexion/'), avec le token JWT s'il est fourni."""
    en_tetes = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        en_tetes["Authorization"] = f"Bearer {token}"

    def succes(requete, resultat):
        on_succes(resultat)

    def echec(requete, resultat):  # réponse HTTP >= 400
        statut = requete.resp_status
        on_echec(message_erreur(resultat, statut), statut)

    def erreur(requete, exception):  # pas de réponse : serveur éteint, réseau coupé, délai dépassé
        on_echec(MESSAGE_RESEAU, None)

    return UrlRequest(
        f"{URL_API}/{chemin}",
        req_body=json.dumps(corps),
        req_headers=en_tetes,
        on_success=succes,
        on_failure=echec,
        on_error=erreur,
        timeout=DELAI,
    )


def lire(chemin: str, on_succes, on_echec, token: str | None = None) -> UrlRequest:
    """GET sur `chemin` (ex. 'utilisateurs'), avec le token JWT s'il est fourni. Résultat : le JSON de l'API."""
    en_tetes = {"Accept": "application/json"}
    if token:
        en_tetes["Authorization"] = f"Bearer {token}"

    def succes(requete, resultat):
        on_succes(resultat)

    def echec(requete, resultat):  # réponse HTTP >= 400
        statut = requete.resp_status
        on_echec(message_erreur(resultat, statut), statut)

    def erreur(requete, exception):  # serveur éteint, réseau coupé, délai dépassé
        on_echec(MESSAGE_RESEAU, None)

    return UrlRequest(
        f"{URL_API}/{chemin}",
        req_headers=en_tetes,
        on_success=succes,
        on_failure=echec,
        on_error=erreur,
        timeout=DELAI,
    )


def inscription(pseudo: str, mail: str, mdp: str, pays: str, on_succes, on_echec) -> UrlRequest:
    """Crée le compte. Résultat : {token, refresh, utilisateur}, l'utilisateur est connecté d'office."""
    corps = {"pseudo": pseudo, "mail": mail, "mdp": mdp, "pays": pays}
    return appeler("auth/inscription/", corps, on_succes, on_echec)


def connexion(identifiant: str, mdp: str, on_succes, on_echec) -> UrlRequest:
    """Connecte avec le pseudo ou le mail. Résultat : {token, refresh, utilisateur}."""
    corps = {"identifiant": identifiant, "mdp": mdp}
    return appeler("auth/connexion/", corps, on_succes, on_echec)


def rafraichir(refresh: str, on_succes, on_echec) -> UrlRequest:
    """Nouveau token d'accès (valable 30 min) à partir du refresh token. Résultat : {token}."""
    return appeler("auth/refresh/", {"refresh": refresh}, on_succes, on_echec)
