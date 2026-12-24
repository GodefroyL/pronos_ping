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

Le backend urllib de Kivy ne suit pas les redirections HTTP (3xx) et n'appellerait
aucun callback dans ce cas : elles sont donc suivies ici, dans la limite de MAX_REDIRECTIONS.
"""

import base64
import time
import json
import os
from urllib.parse import urljoin

from kivy.network.urlrequest import UrlRequest
from kivy.utils import platform

URL_PAR_DEFAUT = "http://10.0.2.2:8000" if platform == "android" else "http://127.0.0.1:8000"
URL_API = os.environ.get("PRONOS_PING_API_URL", URL_PAR_DEFAUT).rstrip("/")
DELAI = 10  # secondes avant d'abandonner un appel
MAX_REDIRECTIONS = 5  # redirections 3xx suivies avant d'abandonner (protection contre les boucles)

MESSAGE_RESEAU = "Impossible de joindre le serveur. Vérifier la connexion et réessayer."
MESSAGE_SERVEUR = "Erreur du serveur, réessayer plus tard."
MESSAGE_INCONNU = "Une erreur est survenue, réessayer."


def message_erreur(resultat, statut) -> str:
    """Message à afficher pour une réponse d'erreur de l'API (les erreurs 4xx portent {"detail": ...})."""
    if statut is not None and statut >= 500:
        return MESSAGE_SERVEUR
    if isinstance(resultat, dict) and resultat.get("detail"):
        return str(resultat["detail"])
    return MESSAGE_INCONNU


def _executer(url: str, corps: dict | None, en_tetes: dict, on_succes, on_echec,
              redirections_restantes: int = MAX_REDIRECTIONS) -> UrlRequest: # type: ignore
    """Envoie la requête en suivant les redirections 3xx.

    `corps` None -> GET sans corps ; dict -> POST JSON.
    Les en-têtes (dont Authorization) sont conservés d'une redirection à l'autre.
    """
    def succes(requete, resultat):
        on_succes(resultat)

    def echec(requete, resultat):  # réponse HTTP >= 400
        statut = requete.resp_status
        on_echec(message_erreur(resultat, statut), statut)

    def erreur(requete, exception):  # pas de réponse : serveur éteint, réseau coupé, délai dépassé
        on_echec(MESSAGE_RESEAU, None)

    def redirection(requete, resultat):  # réponse HTTP 3xx
        statut = requete.resp_status
        entetes = {cle.lower(): valeur for cle, valeur in (requete.resp_headers or {}).items()}
        destination = entetes.get("location")
        if not destination:
            on_echec(MESSAGE_INCONNU, statut)
        elif redirections_restantes <= 0:
            on_echec(MESSAGE_SERVEUR, statut)  # boucle de redirections
        else:
            # 301/302/303 : on refait un GET sans corps (comportement des navigateurs) ;
            # 307/308 : on rejoue la requête à l'identique (méthode et corps conservés).
            nouveau_corps = None if statut in (301, 302, 303) else corps
            _executer(urljoin(requete.url, destination), nouveau_corps, en_tetes,
                      on_succes, on_echec, redirections_restantes - 1)

    return UrlRequest(
        url,
        req_body=json.dumps(corps) if corps is not None else None,
        req_headers=en_tetes,
        on_success=succes,
        on_failure=echec,
        on_error=erreur,
        on_redirect=redirection,
        timeout=DELAI,
    ) # type: ignore


def appeler(chemin: str, corps: dict, on_succes, on_echec, token: str | None = None) -> UrlRequest: # type: ignore
    """
    POST JSON sur `chemin` (ex. 'auth/connexion/'), avec le token JWT s'il est fourni.
    Résultat : le JSON de l'API.
    ### Paramètres:
        chemin: URL appelée
        corps: données JSON envoyées à l'API
        on_succes: fonction à exécuter en cas de réussite
        on_echec: fonction à exécuter en cas d'échec
        token: token d'authentification
    """
    en_tetes = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        en_tetes["Authorization"] = f"Bearer {token}"
    return _executer(f"{URL_API}/{chemin}", corps, en_tetes, on_succes, on_echec)


def lire(chemin: str, on_succes, on_echec, token: str | None = None, refresh_token: str | None = None) -> UrlRequest: # type: ignore
    """
    GET sur `chemin` (ex. 'utilisateurs'), avec le token JWT s'il est fourni. Résultat : le JSON de l'API.
    ### Paramètres:
        chemin: url recherché
        on_succes: fonction à exécuter en cas de réussite
        on_echec: fonction à exécuter en cas d'échec
        token: token d'authentification
    """
    en_tetes = {"Accept": "application/json"}
    if token:
        en_tetes["Authorization"] = f"Bearer {token}"
    return _executer(f"{URL_API}/{chemin}", None, en_tetes, on_succes, on_echec)


def inscription(pseudo: str, mail: str, mdp: str, pays: str, on_succes, on_echec) -> UrlRequest: # type: ignore
    """Crée le compte. Résultat : {token, refresh, utilisateur}, l'utilisateur est connecté d'office."""
    corps = {"pseudo": pseudo, "mail": mail, "mdp": mdp, "pays": pays}
    return appeler("auth/inscription/", corps, on_succes, on_echec)


def connexion(identifiant: str, mdp: str, on_succes, on_echec) -> UrlRequest: # type: ignore
    """Connecte avec le pseudo ou le mail. Résultat : {token, refresh, utilisateur}."""
    corps = {"identifiant": identifiant, "mdp": mdp}
    return appeler("auth/connexion/", corps, on_succes, on_echec)


def rafraichir(refresh: str, on_succes, on_echec) -> UrlRequest: # type: ignore
    """Nouveau token d'accès (valable 30 min) à partir du refresh token. Résultat : {token}."""
    return appeler("auth/refresh/", {"refresh": refresh}, on_succes, on_echec)

def token_expire(token: str, marge: int=10) -> bool:
    """Vrai si le token expire dans moins de 'marge' secondes (ou est illisible)."""
    try:
        charge = token.split(".")[1]
        charge += '=' * (-len(charge) % 4)
        exp = json.loads(base64.urlsafe_b64decode(charge))["exp"]
    except (IndexError, KeyError, ValueError):
        return True
    return time.time() >= exp-marge

def avec_token(session, suite, echec):
    """Appelle suite(token) avec un token valide, après rafraîchissement si besoin.

    maj_token() rend la main avant la réponse du serveur : l'appel qui la suit
    part encore avec l'ancien token. Ici, on attend la réponse.
    """
    if not token_expire(session.token):
        suite(session.token)
        return

    def succes(resultat):
        session.maj_token(resultat["token"])
        suite(session.token)

    def refus(message, statut):
        if statut == 401:
            session.fermer()
        echec(message, statut)

    rafraichir(session.refresh, succes, refus)

def maj_token(session):
    def echec_refresh(message, statut):
        if statut == 401: session.fermer()
        return message, statut

    def on_succes(resultat):
        session.maj_token(resultat["token"])

    token = session.token
    if token_expire(token):
        refresh_token = session.refresh
        rafraichir(refresh=refresh_token, on_succes=on_succes, on_echec=echec_refresh)
    return session


