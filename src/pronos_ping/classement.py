"""Classement"""
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.screen import MDScreen
import json

from src.pronos_ping.donnee import classement, Utilisateur

class LigneClassement(MDBoxLayout):
    def __init__(self, rang: int, pseudo: str, pays: str, score: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self.ids.rang.text = str(rang)
        self.ids.pseudo.text = str(pseudo)
        with open(f'images/drapeaux.json', 'r') as f:
            dico_drapeaux = json.load(f)
        self.ids.drapeau.source = f'images/drapeaux/{dico_drapeaux[pays]}'
        self.ids.score.text = str(score)

class Classements(MDScreen):
    def __init__(self, id_utilisateur) -> None:
        super().__init__()
        self.utilisateur = Utilisateur(id_utilisateur)
        self.ligue.value

    def afficher_classement(self, type_classement):
        ligue = self.ids.id_ligue
        classement_affiche = classement(id_ligue=ligue, type_classement=type_classement)

        conteneur_classement = self.ids.conteneur_classement
        
        for rang, utilisateur in enumerate(classement_affiche):
            conteneur_classement.add_widget(LigneClassement(rang+1,utilisateur[0], utilisateur[1], utilisateur[2]))

