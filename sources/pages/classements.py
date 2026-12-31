"""Page des classements : récupère les utilisateurs auprès de l'API et les trie selon le type choisi."""

import json
from functools import lru_cache

from kivy.app import App
from kivy.properties import ListProperty, ObjectProperty, StringProperty, ColorProperty
from kivy.uix.behaviors import ButtonBehavior
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel

from sources import api
from sources.base import Base
from sources.donnees import appliquer_points_ligue, construire_classement
from sources.synchro import charger

DUREE = 5 * 60  # secondes avant de redemander les données à l'API
DOSSIER_DRAPEAUX = 'images/drapeaux'
DRAPEAU_INCONNU = f'{DOSSIER_DRAPEAUX}/inconnu.jpg'


@lru_cache(maxsize=1)
def charger_drapeaux() -> dict:
    """Charge une seule fois images/drapeaux.json (pays -> nom du fichier)."""
    with open('images/drapeaux.json', 'r') as f:
        return json.load(f)


class LigneClassement(ButtonBehavior, MDBoxLayout):
    couleur_or = ColorProperty("#D4AF37")
    couleur_argent = ColorProperty("#C0C0C0")
    couleur_bronze = ColorProperty('#CD7F32')

    def __init__(self, rang: int, pseudo: str, pays: str, score: int, id_utilisateur: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self.id_utilisateur = id_utilisateur
        self.pseudo = str(pseudo)
        app = App.get_running_app()
        if app is None:
            raise RuntimeError("Aucune application Kivy n'est en cours.")
        self.ids.rang.text = str(rang)
        if rang == 1:
            self.ids.rang.md_bg_color = self.couleur_or
        elif rang == 2:
            self.ids.rang.md_bg_color = self.couleur_argent
        elif rang == 3:
            self.ids.rang.md_bg_color = self.couleur_bronze
        if rang in [1,2,3]:
            self.ids.rang.text_color = app.texte_sombre

        self.ids.pseudo.text = str(pseudo)
        fichier = charger_drapeaux().get(pays)
        self.ids.drapeau.source = f'{DOSSIER_DRAPEAUX}/{fichier}' if fichier else DRAPEAU_INCONNU
        self.ids.score.text = str(score)


class ClassementsContenu(MDBoxLayout):
    """Contenu de la page classements (règle KV <ClassementsContenu>).

    La propriété type_classement pilote la couleur des boutons de tri
    directement dans le KV (liaison root.type_classement).
    """

    type_classement = StringProperty('general')


class Classements(Base):
    contenu_classements = ObjectProperty(None)
    type_classement = StringProperty('general')
    utilisateurs = ListProperty([])
    ligues = ListProperty([])
    ligue_choisie = StringProperty('Générale')

    def on_enter(self) -> None:
        """Affiche la copie locale, actualisée par l'API si elle a plus de 5 minutes."""
        session = App.get_running_app().session  # type: ignore
        if not session.connecte:
            self.reception_ligues([])
        charger('utilisateurs', DUREE, self.reception, self.echec)
        if session.connecte:
            charger('ligues', DUREE, self.reception_ligues, self.echec, prive=True)

    def reception_ligues(self, resultat) -> None:
        self.ligues = resultat
        noms = ['Générale'] + [l['nom'] for l in resultat if l['nom'] != 'Générale']
        if self.ligue_choisie not in noms:
            self.ligue_choisie = 'Générale'
        spinner = self.contenu_classements.ids.ligue
        spinner.values = noms
        spinner.text = self.ligue_choisie
        self.afficher_classement()

    def choisir_ligue(self, nom: str) -> None:
        self.ligue_choisie = nom
        self.afficher_classement()

    def reception(self, resultat) -> None:
        self.utilisateurs = resultat
        self.afficher_classement()

    def echec(self, message: str, statut: int | None) -> None:
        if self.utilisateurs:  # la copie locale reste affichée
            return
        conteneur = self.contenu_classements.ids.conteneur_classement
        conteneur.clear_widgets()
        conteneur.add_widget(MDLabel(text=message, halign='center', adaptive_height=True))

    def afficher_classement(self, type_classement: str | None = None) -> None:
        """Affiche le classement ; sans argument, conserve le type déjà choisi."""
        type_classement = type_classement or self.type_classement
        self.type_classement = type_classement
        self.contenu_classements.type_classement = type_classement

        conteneur = self.contenu_classements.ids.conteneur_classement
        conteneur.clear_widgets()

        utilisateurs = self.utilisateurs
        ids_ligue = None  # ligue générale : tous les utilisateurs
        if self.ligue_choisie != 'Générale':
            ligue = next((l for l in self.ligues if l['nom'] == self.ligue_choisie), {})
            ids_ligue = ligue.get('utilisateurs', [])
            utilisateurs = appliquer_points_ligue(utilisateurs, ligue.get('points'))
        classement = construire_classement(utilisateurs, self.type_classement, ids_ligue)
        for rang, (pseudo, pays, points, id_utilisateur) in enumerate(classement, start=1):
            ligne = LigneClassement(rang, pseudo, pays, points, id_utilisateur)
            ligne.bind(on_release=self.ouvrir_pronos)
            conteneur.add_widget(ligne)

    def ouvrir_pronos(self, ligne: LigneClassement) -> None:
        app = App.get_running_app()
        app.root.get_screen('pronos_joueur').choisir(ligne.id_utilisateur, ligne.pseudo)  # type: ignore
        app.aller(page='pronos_joueur')  # type: ignore
