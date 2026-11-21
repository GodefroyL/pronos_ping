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



def classement(id_ligue: int = 0, type_classement: str = "general"):
    """
    ### Paramètrse d'entrée:
        id_ligue: id de la ligue | 0 (ligue générale)
        type_classement: 'general', 'victoire' ou 'score' pour le type qu'on veut | 'general'
    """
    with open('donnee_test/utilisateurs.json') as f:
        utilisateurs = json.load(f)
    classement = []
    for u in utilisateurs:
        utilisateur = Utilisateur(u)
        if id_ligue in utilisateur.ligues:
            match type_classement:
                case 'general': points = utilisateur.points_general
                case 'victoire': points = utilisateur.points_victoire
                case 'score': points = utilisateur.points_score
                case _: points = 0
            classement.append((
                utilisateur.pseudo,
                utilisateur.pays,
                points))
            
    classement = sorted(classement, key=lambda x:x[1])
    return classement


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
