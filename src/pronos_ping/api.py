"""Client HTTP de l'API Django (bibliothèque standard uniquement).

Le contrat attendu côté serveur est décrit dans docs/API.md.
"""

import json
import urllib.error
import urllib.parse
import urllib.request

from src.pronos_ping import config


class ErreurAPI(Exception):
    """Réponse d'erreur de l'API (statut HTTP disponible dans .statut)."""

    def __init__(self, message: str, statut: int | None = None) -> None:
        super().__init__(message)
        self.statut = statut


class ErreurReseau(ErreurAPI):
    """Serveur injoignable, délai dépassé ou réponse illisible (mode hors ligne)."""


def _requete(methode: str, url: str, donnees=None, token: str | None = None):
    en_tetes = {"Accept": "application/json"}
    corps = None
    if donnees is not None:
        corps = json.dumps(donnees).encode("utf-8")
        en_tetes["Content-Type"] = "application/json"
    if token:
        en_tetes["Authorization"] = f"Token {token}"
    requete = urllib.request.Request(url, data=corps, headers=en_tetes, method=methode)
    try:
        with urllib.request.urlopen(requete, timeout=config.API_TIMEOUT) as reponse:
            brut = reponse.read()
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode("utf-8"))
            message = detail.get("detail") if isinstance(detail, dict) else None
        except (ValueError, UnicodeDecodeError):
            message = None
        raise ErreurAPI(message or f"Erreur HTTP {e.code}", statut=e.code) from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErreurReseau(f"Serveur injoignable : {e}") from e
    if not brut:
        return None
    try:
        return json.loads(brut.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise ErreurReseau("Réponse du serveur illisible") from e


def _appeler(methode: str, chemin: str, donnees=None, token: str | None = None):
    if token:
        _verifier_transport()  # le token donne accès au compte : jamais en clair sur le réseau
    return _requete(methode, f"{config.API_URL}/{chemin.lstrip('/')}", donnees, token)


_HOTES_LOCAUX = {"localhost", "127.0.0.1", "::1", "10.0.2.2"}  # 10.0.2.2 : machine hôte vue de l'émulateur Android


def _verifier_transport() -> None:
    """Refuse d'envoyer un mot de passe en clair sur le réseau (HTTP hors développement local)."""
    url = urllib.parse.urlparse(config.API_URL)
    if url.scheme != "https" and url.hostname not in _HOTES_LOCAUX:
        raise ErreurAPI("Connexion non sécurisée : l'API doit utiliser HTTPS.")


def _lister(chemin: str, token: str | None = None) -> list[dict]:
    """GET d'une liste ; suit la pagination DRF ({"results": [...], "next": url}) si elle est activée."""
    reponse = _appeler("GET", chemin, token=token)
    if not isinstance(reponse, dict):
        return reponse or []
    resultats = list(reponse.get("results", []))
    suivant = reponse.get("next")
    while suivant:
        # On ne suit que des liens restant sur le serveur configuré.
        if urllib.parse.urlparse(suivant).netloc != urllib.parse.urlparse(config.API_URL).netloc:
            raise ErreurAPI("Lien de pagination hors du serveur configuré")
        page = _requete("GET", suivant, token=token)
        resultats.extend(page.get("results", []))
        suivant = page.get("next")
    return resultats


# --- authentification ---------------------------------------------------------------

def connexion(identifiant: str, mdp: str) -> dict:
    """-> {"token": str, "utilisateur": {...}}"""
    _verifier_transport()
    return _appeler("POST", "auth/connexion/", {"identifiant": identifiant, "mdp": mdp})


def inscription(pseudo: str, mail: str, mdp: str, pays: str) -> dict:
    """-> {"token": str, "utilisateur": {...}}"""
    _verifier_transport()
    return _appeler("POST", "auth/inscription/", {"pseudo": pseudo, "mail": mail, "mdp": mdp, "pays": pays})


# --- lecture ------------------------------------------------------------------------

def get_joueurs() -> list[dict]:
    return _lister("joueurs/")


def get_matchs() -> list[dict]:
    return _lister("matchs/")


def get_utilisateurs() -> list[dict]:
    """Champs publics uniquement : id_utilisateur, pseudo, pays, points_victoire, points_score."""
    return _lister("utilisateurs/")


def get_ligues(token: str) -> list[dict]:
    return _lister("ligues/", token=token)


def get_pronos(token: str) -> list[dict]:
    return _lister("pronos/", token=token)


# --- écriture -----------------------------------------------------------------------

def envoyer_pronos(token: str, pronos: list[dict]) -> list[dict]:
    """Crée ou met à jour les pronos de l'utilisateur connecté. -> pronos complets (id_prono, reussi_*)."""
    return _appeler("POST", "pronos/", pronos, token=token)
