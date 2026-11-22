"""Classement"""
from kivy.clock import Clock
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.screen import MDScreen
import json

from src.pronos_ping import config
from src.pronos_ping.donnee import classement, mes_ligues

LIGUE_GENERALE = 'Générale'


class LigneClassement(MDBoxLayout):
    def __init__(self, rang: int, pseudo: str, pays: str, score: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self.ids.rang.text = str(rang)
        self.ids.pseudo.text = str(pseudo)
        with open(f'images/drapeaux.json', 'r') as f:
            dico_drapeaux = json.load(f)
        self.ids.drapeau.source = f'images/drapeaux/{dico_drapeaux.get(pays, "inconnu.jpg")}'
        self.ids.score.text = str(score)

class Classements(MDScreen):
    def __init__(self, **kwargs) -> None:
        self.type_classement = 'general'
        self.ligues = {LIGUE_GENERALE: config.ID_LIGUE_GENERALE}
        super().__init__(**kwargs)

    def on_enter(self):
        Clock.schedule_once(lambda dt: self.rafraichir(), 0.1)

    def rafraichir(self):
        """Recharge la liste des ligues puis le classement (appelé aussi après une synchronisation)."""
        self.ligues = {LIGUE_GENERALE: config.ID_LIGUE_GENERALE}
        self.ligues.update({l['nom']: l['id_ligue'] for l in mes_ligues()})
        spinner = self.ids.ligue
        spinner.values = list(self.ligues)
        if spinner.text not in self.ligues:
            spinner.text = LIGUE_GENERALE
        self.afficher_classement(self.type_classement)

    def afficher_classement(self, type_classement):
        self.type_classement = type_classement
        id_ligue = self.ligues.get(self.ids.ligue.text, config.ID_LIGUE_GENERALE)
        classement_affiche = classement(id_ligue=id_ligue, type_classement=type_classement)

        conteneur_classement = self.ids.conteneur_classement
        conteneur_classement.clear_widgets()

        for rang, utilisateur in enumerate(classement_affiche):
            conteneur_classement.add_widget(LigneClassement(rang+1,utilisateur[0], utilisateur[1], utilisateur[2]))
