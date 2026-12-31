"""Fichier pour gérer les appels à l'API"""

# Tant que l'api n'est pas faite, les données de test sont dans le dossier donnee_test/ avec les fichiers suivants:
# - joueurs.josn
# - ligues.json
# - matchs.json
# - pari.json
# - utilisateurs.json

import json

def liste_matchs(championnat: str, tour: str, sexe: str = 'tous'):
    with open('donnee_test/matchs.json') as f:
        matchs = json.load(f)
    matchs_filtres = []
    for match in matchs:
        if match.get('championnat') == championnat and \
                (tour == 'Tous' or match.get('tour') == tour) and \
                (sexe == 'tous' or match.get('sexe') == sexe):
            matchs_filtres.append(match)
    return matchs_filtres


def points_utilisateur(utilisateur: dict, type_classement: str = "general") -> int:
    """Points d'un utilisateur (dictionnaire de l'API /utilisateurs) pour le type demandé."""
    victoire = utilisateur.get('points_victoire') or 0
    score = utilisateur.get('points_score') or 0
    match type_classement:
        case 'general':
            return victoire + score
        case 'victoire':
            return victoire
        case 'score':
            return score
        case _:
            return 0


def appliquer_points_ligue(utilisateurs: list, points: list | None) -> list:
    """Remplace les points de la saison par ceux de la ligue (champ « points » de /ligues).

    points: None (ancienne copie locale) laisse les utilisateurs inchangés.
    """
    if points is None:
        return utilisateurs
    par_id = {p['id_utilisateur']: p for p in points}
    return [{**u, **par_id.get(u.get('id_utilisateur'), {})} for u in utilisateurs]


def construire_classement(utilisateurs: list, type_classement: str = "general", ids_ligue=None) -> list:
    """
    Construit le classement trié du meilleur au moins bon : liste de (pseudo, pays, points, id_utilisateur).

    utilisateurs: réponse de l'API contenant id_utilisateur, pseudo, pays et les points.
    type_classement: 'general', 'victoire' ou 'score'.
    ids_ligue: identifiants des membres d'une ligue, ou None pour tous les utilisateurs.
    """
    classement = [
        (u.get('pseudo'), u.get('pays'), points_utilisateur(u, type_classement), u.get('id_utilisateur'))
        for u in utilisateurs
        if ids_ligue is None or u.get('id_utilisateur') in ids_ligue
    ]
    return sorted(classement, key=lambda ligne: (-ligne[2], str(ligne[0]).lower()))



def classement(id_ligue: int = 0, type_classement: str = "general"):
    """
    Classement à partir des données de test (donnee_test/, hors dépôt) ; l'application utilise l'API.

    ### Paramètres d'entrée:
        id_ligue: id de la ligue | 0 (ligue générale)
        type_classement: 'general', 'victoire' ou 'score' pour le type voulu | 'general'
    """
    with open('donnee_test/utilisateurs.json') as f:
        utilisateurs = json.load(f)
    if id_ligue != 0:
        utilisateurs = [
            u for u in utilisateurs
            if id_ligue in (u.get('ligues_rejointes') or [])
        ]
    return construire_classement(utilisateurs, type_classement)


def get_joueur(id_joueur: int) -> dict:
    with open('donnee_test/joueurs.json') as f:
        joueurs = json.load(f)
    for joueur in joueurs:
        if joueur.get('id_joueur') == id_joueur:
            return joueur
    return {}



class Utilisateur:
    def __init__(self, id_utilisateur) -> None:
        with open('donnee_test/utilisateurs.json') as f:
            utilisateurs = json.load(f)
        for u in utilisateurs:
            if u.get('id_utilisateur') == id_utilisateur:
                utilisateur = u
                self.pseudo = utilisateur.get('pseudo')
                self.pays = utilisateur.get('pays')
                self.ligues = utilisateur.get('ligues_rejointes')
                self.points_victoire = utilisateur.get('points_victoire')
                self.points_score = utilisateur.get('points_score')
                self.points_general = self.points_score + self.points_victoire
                self.paris = utilisateur.get('paris')



if __name__=='__main__':
    print(liste_matchs(championnat='WTT Finals', tour='1/4 finale'))
