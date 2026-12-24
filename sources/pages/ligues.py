from kivy.uix.actionbar import Label
from kivy.uix.accordion import ObjectProperty
"""Classe pour la page des ligues"""

from sources.base import Base
from sources.api import lire, maj_token
from kivy.app import App

class Ligues(Base):
    contenu_ligues = ObjectProperty(None)

    def on_enter(self):
    # Récipération de la liste des ligues
        session = App.get_running_app().session # type: ignore
        session = maj_token(session)
        self.token = session.token
        self.liste_ligue = []
        self.afficher_ligues_utilisateur()
        self.afficher_liste_ligues()

    def afficher_ligues_utilisateur(self):
        def _afficher_ligues(resultat):
            print(resultat)
            for ligue in resultat:
                self.contenu_ligues.add_widget(Label(text=ligue["nom"]))

        def _erreur(resultat, statut):
            print(resultat, statut)
        # Récupération de la liste des ligues de l'utilisateur
        self.liste_ligue_utilisateur = lire(chemin='ligues',on_succes=_afficher_ligues,on_echec=_erreur,token=self.token)
        # Affichage des ligues avec un bouton par ligue, qui envoie sur la page classement avec cette ligue


    def afficher_liste_ligues(self, liste: list|None = None):
        # affichage de la liste des ligues
        pass

    def rechercher_ligue(self, texte: str):
        """Fonction pour rechercher la ligue voulue"""
        resultat = []
        for ligue in self.liste_ligue:
            if texte in ligue.nom: resultat.append(ligue)
        self.afficher_liste_ligues(resultat)

    def creer_ligue(self):
        pass
