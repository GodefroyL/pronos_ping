"""Pronos d'un joueur, ouverts depuis le classement (lecture seule).

L'API ne renvoie que les pronos des matchs fermés.
"""

from kivy.app import App
from kivy.properties import ObjectProperty
from kivymd.uix.label import MDLabel

from sources.base import Base
from sources.matchs import Matchs
from sources.pages.accueil import SETS_GAGNANTS
from sources.synchro import charger

DUREE = 60  # secondes avant de redemander les pronos à l'API


class PronosJoueur(Base):
    contenu_pronos = ObjectProperty(None)

    def __init__(self, **kwargs):
        self.id_joueur = None
        self.pseudo = ""
        super().__init__(**kwargs)

    def choisir(self, id_joueur: int, pseudo: str) -> None:
        self.id_joueur, self.pseudo = id_joueur, pseudo

    def on_enter(self, *args) -> None:
        ids = self.contenu_pronos.ids
        ids.titre.text = f"Pronos de {self.pseudo}"
        ids.matchs.clear_widgets()
        if not App.get_running_app().session.connecte:  # type: ignore
            self.message("Connecte-toi pour voir les pronos.")
            return
        self.message("Chargement ...")
        id_joueur = self.id_joueur

        def recus(lignes):
            if id_joueur == self.id_joueur:  # ignore la réponse d'un joueur précédent
                self.afficher(lignes)

        def echec(message, statut):
            if id_joueur != self.id_joueur:
                return
            if statut is None:
                message = ("Hors connexion : dernières données enregistrées sur l'appareil."
                           if self.contenu_pronos.ids.matchs.children else "Hors connexion.")
            self.message(message)

        charger(f"utilisateurs/{id_joueur}/pronos", DUREE, recus, echec, prive=True)

    def message(self, texte: str) -> None:
        self.contenu_pronos.ids.message.text = texte

    def afficher(self, lignes: list) -> None:
        self.message("")
        conteneur = self.contenu_pronos.ids.matchs
        conteneur.clear_widgets()
        if not lignes:
            self.message("Aucun prono visible pour l'instant.")
        evenement = None
        for ligne in lignes:
            match, prono = ligne["match"], ligne["prono"]
            if match["championnat"] != evenement:  # un titre par évènement
                evenement = match["championnat"]
                conteneur.add_widget(MDLabel(
                    text=evenement, halign="center", adaptive_height=True,
                    theme_text_color="Custom", text_color=App.get_running_app().texte_base))  # type: ignore
            widget = Matchs(
                joueur_1=match["joueur_1"].get("nom") or "?",
                joueur_2=match["joueur_2"].get("nom") or "?",
                pays_1=match["joueur_1"].get("pays"),
                pays_2=match["joueur_2"].get("pays"),
                nombre_de_sets=SETS_GAGNANTS,
                resultat=match["resultat"],
                prono=(prono["score_joueur_1"], prono["score_joueur_2"]),
                lecture_seule=True)
            if prono.get("points") is not None:
                widget.statut(f"+{prono['points']} pt")
            elif match["resultat"].get("etat") == "prevu":
                widget.statut("fermé")
            conteneur.add_widget(widget)
