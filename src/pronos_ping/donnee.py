"""Accès aux données pour l'interface.

L'interface lit et écrit uniquement dans la base SQLite locale (bdd.py), ce qui permet
de fonctionner hors ligne. synchroniser() échange ensuite avec la base distante via
l'API Django (api.py) : envoi des pronos saisis, puis récupération des joueurs, matchs,
classements, ligues et pronos.
"""

import json
import os
from datetime import datetime, timezone

from src.pronos_ping import api, bdd, config


# --- session ------------------------------------------------------------------------

def id_utilisateur_courant() -> int | None:
    id_utilisateur = bdd.get_meta("id_utilisateur")
    return int(id_utilisateur) if id_utilisateur else None


def utilisateur_courant() -> dict:
    id_utilisateur = id_utilisateur_courant()
    return bdd.get_utilisateur(id_utilisateur) if id_utilisateur else {}


def _ouvrir_session(reponse: dict) -> dict:
    utilisateur = reponse["utilisateur"]
    bdd.upsert_utilisateurs([utilisateur])
    bdd.set_meta("token", reponse["token"])
    bdd.set_meta("id_utilisateur", utilisateur["id_utilisateur"])
    return utilisateur


def connexion(identifiant: str, mdp: str) -> dict:
    """Connecte l'utilisateur (pseudo ou mail). Lève api.ErreurAPI si refusé ou hors ligne."""
    return _ouvrir_session(api.connexion(identifiant, mdp))


def inscription(pseudo: str, mail: str, mdp: str, pays: str) -> dict:
    return _ouvrir_session(api.inscription(pseudo, mail, mdp, pays))


def deconnexion() -> None:
    bdd.supprimer_meta("token", "id_utilisateur")


# --- lecture (base locale) ----------------------------------------------------------

def liste_matchs(championnat: str, tour: str = "Tous", sexe: str = "tous") -> list[dict]:
    return bdd.liste_matchs(championnat, tour, sexe)


def get_joueur(id_joueur: int) -> dict:
    return bdd.get_joueur(id_joueur)


def classement(id_ligue: int = config.ID_LIGUE_GENERALE, type_classement: str = "general") -> list[tuple]:
    """
    ### Paramètres d'entrée:
        id_ligue: id de la ligue | 0 (ligue générale)
        type_classement: 'general', 'victoire' ou 'score' pour le type qu'on veut | 'general'
    ### Sortie:
        liste de (pseudo, pays, points), du meilleur au moins bon
    """
    return bdd.classement(id_ligue, type_classement)


def mes_ligues() -> list[dict]:
    id_utilisateur = id_utilisateur_courant()
    return bdd.ligues_utilisateur(id_utilisateur) if id_utilisateur else []


def get_prono(id_match: int) -> dict:
    id_utilisateur = id_utilisateur_courant()
    return bdd.get_prono(id_utilisateur, id_match) if id_utilisateur else {}


class Utilisateur:
    def __init__(self, id_utilisateur: int) -> None:
        utilisateur = bdd.get_utilisateur(id_utilisateur)
        self.id_utilisateur = id_utilisateur
        self.pseudo = utilisateur.get("pseudo")
        self.pays = utilisateur.get("pays")
        self.ligues = [config.ID_LIGUE_GENERALE] + [l["id_ligue"] for l in bdd.ligues_utilisateur(id_utilisateur)]
        self.points_victoire = utilisateur.get("points_victoire", 0)
        self.points_score = utilisateur.get("points_score", 0)
        self.points_general = self.points_score + self.points_victoire


# --- écriture (base locale) ---------------------------------------------------------

def enregistrer_prono(id_match: int, score_1: int, score_2: int) -> bool:
    """Enregistre le prono de l'utilisateur connecté (envoyé à la prochaine synchro).

    Retourne False si personne n'est connecté (le prono n'est alors pas enregistré).
    """
    id_utilisateur = id_utilisateur_courant()
    if id_utilisateur is None:
        return False
    bdd.enregistrer_prono(id_utilisateur, id_match, score_1, score_2)
    return True


# --- synchronisation ----------------------------------------------------------------

def synchroniser() -> dict:
    """Synchronise la base locale avec la base distante. Bloquant : à lancer hors du thread de l'interface.

    Lève api.ErreurReseau si le serveur est injoignable (l'app continue alors avec les données locales).
    Retourne un petit résumé, par ex. {"pronos_envoyes": 2, "session_expiree": False}.
    """
    resume = {"pronos_envoyes": 0, "session_expiree": False}
    token = bdd.get_meta("token")
    id_utilisateur = id_utilisateur_courant()
    connecte = bool(token and id_utilisateur)

    # 1. Envoi des pronos saisis localement (avant de récupérer, pour ne pas les écraser).
    if connecte:
        a_envoyer = bdd.pronos_a_envoyer(id_utilisateur)
        if a_envoyer:
            try:
                bdd.marquer_pronos_envoyes(id_utilisateur, api.envoyer_pronos(token, a_envoyer))
                resume["pronos_envoyes"] = len(a_envoyer)
            except api.ErreurAPI as e:
                if e.statut != 401:
                    raise
                connecte = False

    # 2. Données publiques.
    bdd.upsert_joueurs(api.get_joueurs())
    bdd.upsert_matchs(api.get_matchs())
    bdd.upsert_utilisateurs(api.get_utilisateurs())

    # 3. Données de l'utilisateur connecté.
    if connecte:
        try:
            bdd.remplacer_ligues(api.get_ligues(token))
            bdd.upsert_pronos_serveur(api.get_pronos(token))
        except api.ErreurAPI as e:
            if e.statut != 401:
                raise
            connecte = False
    if token and not connecte:
        deconnexion()
        resume["session_expiree"] = True

    bdd.set_meta("derniere_synchro", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return resume


# --- données de test (développement, sans API) --------------------------------------

def charger_donnees_test(dossier: str | None = None) -> None:
    """Charge dans SQLite les fichiers JSON de test (joueurs.json, matchs.json, utilisateurs.json, ligues.json).

    Appelé au démarrage en mode test (config.mode_test()), au lieu de synchroniser() avec l'API.
    """

    def lire(nom: str) -> list[dict]:
        chemin = os.path.join(dossier or config.DOSSIER_DONNEES_TEST, nom)
        if not os.path.exists(chemin):
            return []
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)

    bdd.upsert_joueurs(lire("joueurs.json"))
    bdd.upsert_matchs([
        {
            "id_match": m.get("id_match", m.get("id", i) + 1),  # les ids de matchs.json partent de 0, la BDD de 1
            "championnat": m["championnat"],
            "tour": m["tour"],
            "sexe": m.get("sexe"),
            "id_joueur_1": m["joueur_1"],
            "id_joueur_2": m["joueur_2"],
            "resultat": m.get("resultat"),
        }
        for i, m in enumerate(lire("matchs.json"))
    ])
    bdd.upsert_utilisateurs(lire("utilisateurs.json"))
    bdd.remplacer_ligues(lire("ligues.json"))
